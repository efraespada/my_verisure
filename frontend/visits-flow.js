// Both presentations consume the same private HA field-visit workflow.
import { PrivateRestFlow, record, exact } from './private-rest-flow.js';

const fields = ['date','slot','duration','type','suspended'];
const failures = new Set(['unavailable','expired','unconfirmed','conflict','paused','intervention_required','readback_unconfirmed','readback_paused','readback_intervention_required'].map(key=>'visits_'+key));
const phone = step => ['visits_phone','visits_readback_phone'].includes(step);
const code = step => ['visits_verify','visits_nested_verify','visits_readback_verify'].includes(step);
const digits = value => typeof value==='string' && /^[0-9]{6,8}$/.test(value);
const scalar = value => value===null || typeof value==='boolean' || typeof value==='string' && value.length<=256 || typeof value==='number' && Number.isFinite(value) && Math.abs(value)<2**53;
const escape = text => [...text].map(ch=>'\\`*_{}[]()#+-.!<>|~:/'.includes(ch)?'\\'+ch:ch).join('');
function literal(encoded){
 if(typeof encoded!=='string' || encoded.length>8192)throw Error('visits_literal');
 const decoded=encoded.replace(/\\([\\`*_{}\[\]()#+\-.!<>|~:/])/g,'$1');
 if(escape(decoded)!==encoded)throw Error('visits_literal');
 return JSON.parse(decoded);
}
function details(value){
 const parsed=literal(value);
 if(!record(parsed) || !Object.keys(parsed).every(key=>fields.includes(key) && scalar(parsed[key])))throw Error('visits_details');
 return parsed;
}
function date(value){
 if(typeof value!=='string' || !/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(value))return false;
 const [year,month,day]=value.split('-').map(Number), observed=new Date(0);
 observed.setUTCHours(0,0,0,0);observed.setUTCFullYear(year,month-1,day);
 return year>=1 && observed.toISOString().slice(0,10)===value;
}
function slot(value){
 if(typeof value!=='string' || value.length>31 || !/^[0-9]{1,2}(?::[0-9]{2})? *- *[0-9]{1,2}(?::[0-9]{2})?$/.test(value))return false;
 const [start,end]=value.split('-').map(part=>{
  const [hour,minute='0']=part.trim().split(':');return [Number(hour),Number(minute)];
 });
 return start[1]<=59 && end[1]<=59 && start[0]*60+start[1]<end[0]*60+end[1] && end[0]*60+end[1]<=1440;
}
const editable=values=>values.suspended===false && Object.hasOwn(values,'date') && Object.hasOwn(values,'slot') && (values.date===null && values.slot===null || date(values.date) && slot(values.slot));
function choices(field,limit){
 const options=field?.selector?.select?.options;
 if(!Array.isArray(options) || !options.length || options.length>limit)throw Error('visits_choices');
 const labels=new Set();
 return options.map((option,index)=>{
  if(!exact(option,['value','label']) || option.value!==String(index) || typeof option.label!=='string' || option.label.length>2048 || /\p{C}/u.test(option.label) || labels.has(option.label))throw Error('visits_choice');
  labels.add(option.label);return [option.value,option.label];
 });
}
const allowed={
 open:['visits_select','visits_phone'],visits_select:['visits_view'],
 visits_view:['visits_select','visits_date','visits_cancel'],
 visits_date:['visits_slots','visits_phone'],visits_slots:['visits_review'],visits_cancel:['visits_review'],
 visits_review:['visits_phone','visits_readback_phone'],
 visits_phone:['visits_verify','visits_nested_verify'],
 visits_verify:['visits_select','visits_slots','visits_phone','visits_readback_phone'],
 visits_nested_verify:['visits_phone','visits_readback_phone'],
 visits_readback_phone:['visits_readback_verify'],visits_readback_verify:[],
};

export class VisitsFlow extends PrivateRestFlow {
 constructor(request,changed,now=()=>performance.now()){super(request,changed,now,'visits');}
 _empty(){return {entryId:null,mode:null,step:null,receipt:0,busy:false,options:[],details:null,change:null,canManage:null,complete:null,accepted:false,intentConfirmed:false,originalWriteAck:false,error:'',notice:''};}
 _submitted(){Object.assign(this.state,{step:null,options:[],details:null,change:null,complete:null});}
 async cancel(error=''){
  if(this.state.accepted && ['', 'visits_expired','visits_unconfirmed'].includes(error))error='visits_readback_unconfirmed';
  await super.cancel(error);
 }
 async reconcile(selected){
  if(this.state.entryId && (selected?.reason!==null || selected.entry_id!==this.state.entryId || !Array.isArray(selected.private_actions) || !selected.private_actions.includes('visits') || this.state.canManage===true && !selected.private_actions.includes('visits_manage')))await this.cancel('visits_expired');
 }
 _receive(result,previous){
  this._adopt(result);
  const intentConfirmed=this.state.intentConfirmed || previous==='visits_review';
  if(result.type==='abort'){
   const reason=result.reason;
   const closed=previous==='visits_view' && reason==='visits_closed' && !this.state.accepted;
   const success=intentConfirmed && ((reason==='visits_confirmed' && ['visits_review','visits_verify','visits_nested_verify','visits_readback_verify'].includes(previous)) || (reason==='visits_unchanged' && ['visits_review','visits_verify'].includes(previous) && !this.state.accepted));
   const empty=['visits_empty','visits_unknown'].includes(reason) && ['open','visits_verify'].includes(previous);
   const noSlots=['visits_no_slots','visits_slots_unknown'].includes(reason) && ['visits_date','visits_verify'].includes(previous);
   if(['visits_confirmed','visits_unchanged','visits_closed','visits_empty','visits_unknown','visits_no_slots','visits_slots_unknown'].includes(reason) && !closed && !success && !empty && !noSlots)throw Error('visits_false_result');
   this.id=null;
   this.state={...this._empty(),notice:success||empty||noSlots?reason:'',error:closed||success||empty||noSlots?'':failures.has(reason)?reason:'visits_unconfirmed'};
   return;
  }
  const errors=record(result.errors) && Object.keys(result.errors).length>0;
  if(errors && !exact(result.errors,['base']) || errors && result.errors.base!=='visits_input_invalid')throw Error('visits_error');
  const step=result.step_id;
  if(result.type!=='form' || !Array.isArray(result.data_schema) || (previous===step?!errors:!(allowed[previous]??[]).includes(step)))throw Error('visits_step');
  const names=result.data_schema.map(field=>field.name).sort().join();
  const placeholders=result.description_placeholders;
  const keys=['can_manage',...(['visits_view','visits_review'].includes(step)?['details']:[]),...(step==='visits_review'?['change']:[]),...(step==='visits_slots'?['complete']:[]),...(phone(step)||code(step)?['original_write_ack']:[])];
  if(!exact(placeholders,keys))throw Error('visits_placeholders');
  const canManage=literal(placeholders.can_manage);
  if(typeof canManage!=='boolean' || this.state.canManage!==null && this.state.canManage!==canManage)throw Error('visits_permission');
  const originalWriteAck=phone(step)||code(step)?literal(placeholders.original_write_ack):false;
  if(typeof originalWriteAck!=='boolean' || originalWriteAck && !intentConfirmed || code(step) && originalWriteAck!==(step==='visits_nested_verify') || step.startsWith('visits_readback_') && !intentConfirmed)throw Error('visits_proof');
  let options=[],values=null,change=null,complete=null;
  if(step==='visits_select' || step==='visits_slots' || phone(step)){
   const key=step==='visits_select'?'visit_ref':step==='visits_slots'?'slot_ref':'phone_id';
   if(names!==key)throw Error('visits_fields');
   options=choices(result.data_schema[0],step==='visits_select'?256:step==='visits_slots'?512:16);
   if(phone(step) && !options.every(([,label])=>/^[•*xX…\s+-]+[0-9]{2,4}$/.test(label)))throw Error('visits_phone');
   if(step==='visits_slots'){
    complete=literal(placeholders.complete);
    if(typeof complete!=='boolean' || !canManage)throw Error('visits_capacity');
   }
  }else if(step==='visits_view' || step==='visits_cancel'){
   const view=step==='visits_view',key=view?'visit_action':'reason';
   const select=result.data_schema[0]?.selector?.select;
   const permitted=view?['slots','cancel','back','close']:['canNot','dontWant'];
   if(names!==key || select?.translation_key!==(view?'visits_action':'visits_cancellation_reason') || !Array.isArray(select.options) || !select.options.length || new Set(select.options).size!==select.options.length || !select.options.every(value=>typeof value==='string' && permitted.includes(value)))throw Error('visits_actions');
   if(view){
    values=details(placeholders.details);
    if(!['back','close'].every(value=>select.options.includes(value)) || select.options.includes('cancel') && (!select.options.includes('slots') || values.date===null && values.slot===null) || select.options.includes('slots') && (!canManage || !editable(values)))throw Error('visits_actions');
   }else if(!canManage || select.options.length!==2)throw Error('visits_reason');
   options=select.options.map(value=>[value,value]);
  }else if(step==='visits_date'){
   if(names!=='date_from' || !record(result.data_schema[0].selector?.date) || !canManage)throw Error('visits_date');
  }else if(step==='visits_review'){
   if(names!=='confirm' || !record(result.data_schema[0].selector?.boolean) || result.data_schema[0].default===true || !canManage)throw Error('visits_review');
   values=details(placeholders.details);change=literal(placeholders.change);
   if(!record(change) || !(exact(change,['reason']) && ['canNot','dontWant'].includes(change.reason) || exact(change,['date','slot']) && date(change.date) && slot(change.slot)))throw Error('visits_change');
  }else{
   if(names!==(step==='visits_nested_verify'?'otp_code,write_otp_code':'otp_code') || !result.data_schema.every(field=>field.selector?.text?.type==='password' && !Object.hasOwn(field,'default')))throw Error('visits_code');
  }
  Object.assign(this.state,{step,receipt:++this.revision,options,details:values,change,canManage,complete,originalWriteAck,intentConfirmed,accepted:this.state.accepted||step.startsWith('visits_readback_'),error:errors?'visits_input_invalid':'',notice:code(step)?'visits_sms_sent':''});
 }
 _valid(values){
  if(!record(values))return false;
  const step=this.state.step;
  if(step==='visits_date')return exact(values,['date_from']) && date(values.date_from);
  if(step==='visits_review')return exact(values,['confirm']) && values.confirm===true;
  if(code(step))return exact(values,step==='visits_nested_verify'?['otp_code','write_otp_code']:['otp_code']) && Object.values(values).every(digits);
  const key={visits_select:'visit_ref',visits_view:'visit_action',visits_cancel:'reason',visits_slots:'slot_ref',visits_phone:'phone_id',visits_readback_phone:'phone_id'}[step];
  return !!key && exact(values,[key]) && this.state.options.some(([id])=>id===values[key]);
 }
}
