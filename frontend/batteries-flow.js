// Native and panel read the same private HA battery workflow.
import { PrivateRestFlow, record, exact } from './private-rest-flow.js';

const failures=new Set(['batteries_expired','batteries_unavailable','batteries_paused','batteries_official_app_required']);
const code=step=>['batteries_verify','batteries_nested_verify'].includes(step);
const shipment=kind=>['delivery','history'].includes(kind);
const stateCodes={PRE_DIY:-1,PROCESSING:0,SENT:1,TIMEOUT:2,RECEIVED:3,MAINTENANCE_ENDED:4,REMOTE_ASSISTANCE_REQUIRED:5,ASSISTANCE_SCHEDULED:6,PENDING_VALIDATION:8};
const scalar=value=>value===null || typeof value==='boolean' || typeof value==='string' && value.length<=256 || typeof value==='number' && Number.isFinite(value) && Math.abs(value)<2**53;
const escaped=text=>[...text].map(ch=>'\\`*_{}[]()#+-.!<>|~:/'.includes(ch)?'\\'+ch:ch).join('');
function literal(value){
 if(typeof value!=='string' || value.length>1048576)throw Error('batteries_literal');
 const raw=value.replace(/\\([\\`*_{}\[\]()#+\-.!<>|~:/])/g,'$1');
 if(escaped(raw)!==value)throw Error('batteries_literal');
 return JSON.parse(raw);
}
function details(value,keys){
 if(!record(value) || !Object.keys(value).every(key=>keys.includes(key) && scalar(value[key])))throw Error('batteries_details');
 return value;
}
function choices(field,limit){
 const options=field?.selector?.select?.options;
 if(!Array.isArray(options) || !options.length || options.length>limit)throw Error('batteries_choices');
 const labels=new Set();
 return options.map((option,i)=>{
  if(!exact(option,['value','label']) || option.value!==String(i) || typeof option.label!=='string' || option.label.length>4096 || /\p{C}/u.test(option.label) || labels.has(option.label))throw Error('batteries_choice');
  labels.add(option.label);return [option.value,option.label];
 });
}
const allowed={open:['batteries_overview','batteries_phone'],batteries_overview:['batteries_select','batteries_overview','batteries_phone'],batteries_select:['batteries_view'],batteries_view:['batteries_overview','batteries_delivery','batteries_history','batteries_phone'],batteries_delivery:['batteries_overview'],batteries_history:['batteries_overview'],batteries_phone:['batteries_verify','batteries_nested_verify'],batteries_verify:['batteries_overview','batteries_delivery','batteries_history','batteries_phone'],batteries_nested_verify:['batteries_delivery','batteries_history']};

export class BatteriesFlow extends PrivateRestFlow {
 constructor(request,changed,now=()=>performance.now()){super(request,changed,now,'batteries');}
 _empty(){return {entryId:null,mode:null,step:null,receipt:0,busy:false,options:[],details:null,summary:null,stateName:null,trackingAvailable:false,shipmentKind:null,readKind:null,originalReadAck:false,submittedAction:null,error:'',notice:''};}
 async start(entryId,mode){if(mode==='read')await super.start(entryId,mode);}
 async cancel(error=''){await super.cancel(error==='batteries_unconfirmed'?'batteries_unavailable':error);}
 _submitted(values){
  this.state.submittedAction=values.battery_action??null;
  if(this.state.step==='batteries_view' && shipment(values.battery_action))this.state.shipmentKind=values.battery_action;
  if(values.battery_action==='refresh' || values.battery_action==='back')Object.assign(this.state,{shipmentKind:null,readKind:null,originalReadAck:false});
  Object.assign(this.state,{step:null,options:[],details:null,summary:null,stateName:null,trackingAvailable:false});
 }
 async reconcile(selected){
  if(this.state.entryId && (selected?.reason!==null || selected.entry_id!==this.state.entryId || !Array.isArray(selected.private_actions) || !selected.private_actions.includes('batteries')))await this.cancel('batteries_expired');
 }
 _receive(result,previous){
  this._adopt(result);
  if(result.type==='abort'){
   const closed=result.reason==='batteries_closed' && this.state.submittedAction==='close';
   if(result.reason==='batteries_closed' && !closed)throw Error('batteries_false_close');
   this.id=null;this.state={...this._empty(),error:closed?'':failures.has(result.reason)?result.reason:'batteries_unavailable'};return;
  }
  if(!record(result.errors))throw Error('batteries_error');
  const errors=Object.keys(result.errors).length>0;
  if(errors && (!exact(result.errors,['base']) || result.errors.base!=='batteries_input_invalid'))throw Error('batteries_error');
  const step=result.step_id;
  if(result.type!=='form' || !Array.isArray(result.data_schema) || (previous===step?!errors && !(step==='batteries_overview' && this.state.submittedAction==='refresh'):!(allowed[previous]??[]).includes(step)))throw Error('batteries_step');
  const names=result.data_schema.map(field=>field.name).sort().join();
  const proof=step==='batteries_phone'||code(step),keys=proof?['original_read_ack','read_kind']:step==='batteries_overview'?['summary']:step==='batteries_view'?['details','state_name','tracking_available']:['batteries_delivery','batteries_history'].includes(step)?['details']:[];
  if(!exact(result.description_placeholders,keys))throw Error('batteries_metadata');
  let options=[],values=null,summary=null,stateName=null,trackingAvailable=false,readKind=this.state.readKind,originalReadAck=this.state.originalReadAck;
  if(proof){
   readKind=literal(result.description_placeholders.read_kind);originalReadAck=literal(result.description_placeholders.original_read_ack);
   if(!['overview','delivery','history'].includes(readKind) || typeof originalReadAck!=='boolean' || shipment(readKind) && readKind!==this.state.shipmentKind || originalReadAck && (readKind!=='overview' || !this.state.shipmentKind || !(this.state.originalReadAck || code(previous) && shipment(this.state.readKind))))throw Error('batteries_proof');
   if(code(step) && (previous!=='batteries_phone' && previous!==step || readKind!==this.state.readKind || originalReadAck!==this.state.originalReadAck || originalReadAck!==(step==='batteries_nested_verify')))throw Error('batteries_ack');
   if(step==='batteries_phone' && shipment(this.state.readKind) && code(previous) && !originalReadAck)throw Error('batteries_recheck');
  }
  if(step==='batteries_overview'){
   summary=literal(result.description_placeholders.summary);
   if(!exact(summary,['digital_count','non_digital_count']) || !Object.values(summary).every(v=>v===null || Number.isInteger(v) && v>=0 && v<=256))throw Error('batteries_summary');
   if(this.state.shipmentKind)throw Error('batteries_lost_read');
  }else if(step==='batteries_view'){
   values=details(literal(result.description_placeholders.details),['alias','name','state','remainingDays']);
   stateName=literal(result.description_placeholders.state_name);trackingAvailable=literal(result.description_placeholders.tracking_available);
   if(stateName!==null && (typeof stateName!=='string' || !Object.hasOwn(stateCodes,stateName) || stateCodes[stateName]!==values.state) || typeof trackingAvailable!=='boolean' || trackingAvailable && !['SENT','TIMEOUT','RECEIVED'].includes(stateName))throw Error('batteries_state');
  }
  else if(step==='batteries_delivery')values=details(literal(result.description_placeholders.details),['deliveryDeadlineDate','courierCompany']);
  else if(step==='batteries_history'){
   values=literal(result.description_placeholders.details);
   if(values!==null && (!Array.isArray(values) || values.length>256))throw Error('batteries_history');
   values?.forEach(row=>details(row,['date','status','incident']));
  }
  if(['batteries_delivery','batteries_history'].includes(step) && step!=='batteries_'+this.state.shipmentKind)throw Error('batteries_target');
  if(step==='batteries_select'||step==='batteries_phone'){
   const key=step==='batteries_select'?'task_ref':'phone_id';
   if(names!==key)throw Error('batteries_fields');
   options=choices(result.data_schema[0],step==='batteries_select'?256:16);
   if(step==='batteries_phone' && !options.every(([,label])=>/^[•*xX…\s+-]+[0-9]{2,4}$/.test(label)))throw Error('batteries_phone');
  }else if(code(step)){
   if(names!==(originalReadAck?'otp_code,resource_otp_code':'otp_code') || !result.data_schema.every(field=>field.selector?.text?.type==='password' && !Object.hasOwn(field,'default')))throw Error('batteries_code');
  }else{
   const select=result.data_schema[0]?.selector?.select;
   const permitted=step==='batteries_overview'?['select','refresh','close']:step==='batteries_view'?['delivery','history','back','close']:['back','close'];
   if(names!=='battery_action' || select?.translation_key!=='batteries_action' || !Array.isArray(select.options) || !select.options.length || new Set(select.options).size!==select.options.length || !select.options.every(v=>typeof v==='string'&&permitted.includes(v)))throw Error('batteries_actions');
   const required=step==='batteries_overview'?['refresh','close']:['back','close'];
   if(!required.every(v=>select.options.includes(v)) || step==='batteries_overview' && select.options.includes('select')!==(summary.digital_count>0) || step==='batteries_view' && ['delivery','history'].some(v=>select.options.includes(v)!==trackingAvailable))throw Error('batteries_authority');
   options=select.options.map(v=>[v,v]);
  }
  Object.assign(this.state,{step,receipt:++this.revision,options,details:values,summary,stateName,trackingAvailable,readKind,originalReadAck,error:errors?'batteries_input_invalid':'',notice:code(step)?'batteries_sms_sent':''});
 }
 _valid(values){
  if(!record(values))return false;
  const step=this.state.step;
  if(code(step))return exact(values,step==='batteries_nested_verify'?['otp_code','resource_otp_code']:['otp_code']) && Object.values(values).every(v=>typeof v==='string'&&/^[0-9]{6,8}$/.test(v));
  const key=step==='batteries_select'?'task_ref':step==='batteries_phone'?'phone_id':['batteries_overview','batteries_view','batteries_delivery','batteries_history'].includes(step)?'battery_action':null;
  return !!key && exact(values,[key]) && this.state.options.some(([id])=>id===values[key]);
 }
}
