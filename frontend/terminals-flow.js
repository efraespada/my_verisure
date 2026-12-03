import { PrivateRestFlow, record, exact } from './private-rest-flow.js';
const escape = text => text.replace(/[\\`*_{}\[\]()#+\-.!<>|~:/]/g,ch=>'\\'+ch);
const fields = ['alias','name','brand','OSVersion','status','biometric','timeStampLastAccess','authorizationDate','expirationDate'];
const text = value => value === null || typeof value==='string' && [...value].length<=128 && !/[\p{C}\p{Z}]/u.test(value.replaceAll(' ',''));
const raw = (value,key) => text(value) || typeof value==='boolean' && ['status','biometric'].includes(key) || typeof value==='number' && Number.isFinite(value) && Math.abs(value)<=2**53;
const failures = new Set(['management_disabled',...['unavailable','expired','unconfirmed','paused','intervention_required'].map(key=>'terminals_'+key)]);
function literal(encoded) {
 if(typeof encoded!=='string' || encoded.length>2048)throw Error('terminal_literal');
 const decoded=encoded.replace(/\\([\\`*_{}\[\]()#+\-.!<>|~:/])/g,'$1');
 if(escape(decoded)!==encoded)throw Error('terminal_literal');
 return JSON.parse(decoded);
}
export class TerminalsFlow extends PrivateRestFlow {
 constructor(request,changed,now=()=>performance.now()){super(request,changed,now,'terminals');}
 _empty(){return {entryId:null,mode:null,step:null,receipt:0,busy:false,options:[],details:null,error:'',notice:''};}
 _submitted(){Object.assign(this.state,{step:null,options:[],details:null});}
 async reconcile(selected){
  if(this.state.entryId && (selected?.reason!==null || selected.entry_id!==this.state.entryId || !Array.isArray(selected.private_actions) || !selected.private_actions.includes('terminals')))await this.cancel('terminals_expired');
 }
 _receive(result,previous){
  this._adopt(result);
  if(result.type==='abort'){
   const closed=previous==='terminals_view' && result.reason==='terminals_closed';
   const notice=['open','terminals_read_verify'].includes(previous) && ['terminals_empty','terminals_unknown'].includes(result.reason);
   this.id=null;this.state={...this._empty(),notice:notice?result.reason:'',error:closed||notice?'':failures.has(result.reason)?result.reason:'terminals_unconfirmed'};return;
  }
  const errors=record(result.errors) && Object.keys(result.errors).length>0;
  const allowed={open:['terminals_select','terminals_read_phone'],terminals_select:['terminals_view'],terminals_read_phone:['terminals_read_verify'],terminals_read_verify:['terminals_select']};
  const step=result.step_id;
  if(result.type!=='form' || !Array.isArray(result.data_schema) || (previous===step?!errors:!(allowed[previous]??[]).includes(step)))throw Error('terminal_step');
  const names=result.data_schema.map(field=>field.name).sort().join();let options=[],details=null;
  if(step==='terminals_select' || step==='terminals_read_phone'){
   const selecting=step==='terminals_select',limit=selecting?256:16;
   options=result.data_schema[0]?.selector?.select?.options;
   if(names!==(selecting?'terminal_ref':'phone_id') || !Array.isArray(options) || !options.length || options.length>limit)throw Error('terminal_choices');
   const ids=new Set(),labels=new Set();options=options.map(option=>{
    if(!exact(option,['value','label']) || typeof option.value!=='string' || !/^(?:0|[1-9][0-9]{0,2})$/.test(option.value) || Number(option.value)>=limit || ids.has(option.value) || typeof option.label!=='string' || option.label.length>1024 || /\p{C}/u.test(option.label) || labels.has(option.label) || !selecting && !/^[•*xX…\s+-]+[0-9]{2,4}$/.test(option.label))throw Error('terminal_choice');
    ids.add(option.value);labels.add(option.label);return [option.value,option.label];
   });
  }else if(step==='terminals_view'){
   if(names || errors || !exact(result.description_placeholders,fields))throw Error('terminal_details');
   details=Object.fromEntries(Object.entries(result.description_placeholders).map(([key,value])=>[key,literal(value)]));
   if(!fields.every(key=>['alias','name','brand','OSVersion'].includes(key)?text(details[key]):raw(details[key],key)))throw Error('terminal_details');
  }else if(step!=='terminals_read_verify' || names!=='otp_code' || result.data_schema[0].selector?.text?.type!=='password')throw Error('terminal_code');
  Object.assign(this.state,{step,receipt:++this.revision,options,details,error:errors?'terminals_input_invalid':'',notice:step==='terminals_read_verify'?'terminals_sms_sent':''});
 }
 _valid(values){
  if(!record(values))return false;
  const step=this.state.step;
  if(step==='terminals_view')return exact(values,[]);
  if(step==='terminals_select' || step==='terminals_read_phone'){
   const key=step==='terminals_select'?'terminal_ref':'phone_id';return exact(values,[key]) && this.state.options.some(([id])=>id===values[key]);
  }
  return step==='terminals_read_verify' && exact(values,['otp_code']) && typeof values.otp_code==='string' && /^[0-9]{6,8}$/.test(values.otp_code);
 }
}
