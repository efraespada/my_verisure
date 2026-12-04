// Independent invented provider state. No production policy or account connection.
const escaped=value=>JSON.stringify(value).replace(/[\\`*_{}\[\]()#+\-.!<>|~:/]/g,ch=>'\\'+ch);
const field=(name,selector)=>({name,required:true,selector});
const actions=options=>[field('battery_action',{select:{translation_key:'batteries_action',options}})];
const states=[[-1,'PRE_DIY'],[0,'PROCESSING'],[1,'SENT'],[2,'TIMEOUT'],[3,'RECEIVED'],[4,'MAINTENANCE_ENDED'],[5,'REMOTE_ASSISTANCE_REQUIRED'],[6,'ASSISTANCE_SCHEDULED'],[8,'PENDING_VALIDATION']];

export class BatteriesFixture{
 constructor(){this.scenario='ordinary';this.reads=this.sends=this.acks=this.verifiedReads=0;}
 rows(entry){
  if(this.scenario==='unknown')return null;
  if(['empty','non_digital'].includes(this.scenario))return [];
  if(entry==='synthetic-two')return [{identity:'other-case',state:0,stateName:'PROCESSING',alias:false,name:'Other invented sensor',remainingDays:1.5}];
  return [{identity:'case-first',state:1,stateName:'SENT',alias:'Invented <sensor> [literal](https://example.invalid/)',name:null,remainingDays:0},
   ...states.map(([state,stateName],i)=>({identity:this.scenario==='duplicate'?'case-first':'case-'+i,state,stateName,alias:'Invented <sensor> [literal](https://example.invalid/)',name:'Synthetic sensor '+(i+1),remainingDays:null})),
   {identity:'case-unknown',state:7,stateName:null},{identity:'case-null',state:null,stateName:null},
   {identity:'case-false',state:false,stateName:null},{identity:'case-string',state:'1',stateName:null},{identity:'case-float',state:1.0,stateName:null}];
 }
 result(id,flow,step,schema,metadata={}){
  flow.step=step;return{handler:'my_verisure',flow_id:id,type:'form',step_id:step,errors:{},data_schema:schema,description_placeholders:metadata};
 }
 abort(id,reason){return{handler:'my_verisure',flow_id:id,type:'abort',reason};}
 task(row){return Object.fromEntries(['alias','name','state','remainingDays'].filter(k=>Object.hasOwn(row,k)).map(k=>[k,row[k]]));}
 eligible(flow){const row=flow.rows?.[flow.selected];return !!row && ['SENT','TIMEOUT','RECEIVED'].includes(row.stateName) && flow.rows.filter(r=>r.identity===row.identity).length===1;}
 overview(id,flow){return this.result(id,flow,'batteries_overview',actions([...(flow.rows?.length?['select']:[]),'refresh','close']),{summary:escaped({digital_count:flow.rows===null?null:flow.rows.length,non_digital_count:flow.scenario==='non_digital'?2:flow.scenario==='unknown'?null:0})});}
 selected(id,flow){return this.result(id,flow,'batteries_select',[field('task_ref',{select:{options:flow.rows.map((r,i)=>({value:String(i),label:`${i+1} · ${JSON.stringify(this.task(r))}`}))}})]);}
 view(id,flow){const row=flow.rows[flow.selected],available=this.eligible(flow);return this.result(id,flow,'batteries_view',actions([...(available?['delivery','history']:[]),'back','close']),{details:escaped(this.task(row)),state_name:escaped(row.stateName),tracking_available:escaped(available)});}
 observation(id,flow){
  const details=flow.kind==='delivery'?{deliveryDeadlineDate:null,courierCompany:'Invented courier <literal>'}:flow.scenario==='unknown_history'?null:flow.scenario==='empty_history'?[]:
   ['IN_PREPARATION','WHAREHOUSE_DEPARTURE','IN_DELIVERY','INCIDENT','DELIVERED_IN_PARCEL_SHOP','DELIVERED'].map((status,i)=>({date:i===0?null:`2027-01-0${i+1}T09:00:00`,status,...(status==='INCIDENT'?{incident:'ABSENT'}:{})}));
  return this.result(id,flow,'batteries_'+flow.kind,actions(['back','close']),{details:escaped(details)});
 }
 challenge(flow,phase){return !flow.proof[phase] && (flow.scenario==='all_sms' || ['read_sms','send_failure'].includes(flow.scenario)&&phase==='list' || ['shipment_sms','nested','source_removed'].includes(flow.scenario)&&['delivery','history'].includes(phase) || flow.scenario==='nested'&&phase==='recheck');}
 phone(id,flow,phase){flow.pending=phase;return this.result(id,flow,'batteries_phone',[field('phone_id',{select:{options:[{value:'0',label:'••••12'},{value:'1',label:'••••34'}]}})],{read_kind:escaped(['delivery','history'].includes(phase)?phase:'overview'),original_read_ack:escaped(!!flow.held)});}
 drive(id,flow,phase){
  this.reads++;
  if(flow.scenario==='native_proof')return this.abort(id,'batteries_official_app_required');
  if(flow.scenario==='read_failure')return this.abort(id,'batteries_unavailable');
  if(this.challenge(flow,phase))return this.phone(id,flow,phase);
  if(phase==='list'){flow.rows=this.rows(flow.entryId);return this.overview(id,flow);}
  if(phase==='check'||phase==='recheck'){
   flow.rows=this.rows(flow.entryId);
   if(flow.scenario==='source_removed' && phase==='recheck')Object.assign(flow.rows[flow.selected],{state:4,stateName:'MAINTENANCE_ENDED'});
   if(!this.eligible(flow))return this.abort(id,'batteries_unavailable');
   return phase==='check'?this.drive(id,flow,flow.kind):null;
  }
  if(flow.scenario==='unidentified')return this.abort(id,'batteries_unavailable');
  return this.observation(id,flow);
 }
 step(id,flow,input){
  if(flow.deadline && performance.now()>=flow.deadline)return this.abort(id,'batteries_expired');
  const step=flow.step;
  if(step==='batteries'){
   if(input.next_step_id!=='batteries_read')throw Error('Invented read unavailable');
   Object.assign(flow,{scenario:this.scenario,deadline:performance.now()+300000,rows:null,selected:null,kind:null,held:null,pending:null,proof:{}});
   return this.drive(id,flow,'list');
  }
  if(step==='batteries_overview'){
   if(input.battery_action==='select'&&flow.rows?.length)return this.selected(id,flow);
   if(input.battery_action==='refresh')return this.drive(id,flow,'list');
   if(input.battery_action==='close')return this.abort(id,'batteries_closed');
  }
  if(step==='batteries_select' && typeof input.task_ref==='string' && /^(0|[1-9][0-9]{0,2})$/.test(input.task_ref) && +input.task_ref<flow.rows.length){flow.selected=+input.task_ref;return this.view(id,flow);}
  if(['batteries_view','batteries_delivery','batteries_history'].includes(step)){
   if(input.battery_action==='close')return this.abort(id,'batteries_closed');
   if(input.battery_action==='back'){flow.kind=null;flow.held=null;return this.overview(id,flow);}
   if(step==='batteries_view'&&['delivery','history'].includes(input.battery_action)&&this.eligible(flow)){flow.kind=input.battery_action;return this.drive(id,flow,'check');}
  }
  if(step==='batteries_phone' && ['0','1'].includes(input.phone_id)){
   this.sends++;
   if(flow.scenario==='send_failure')return this.abort(id,'batteries_unavailable');
   this.acks++;flow.ack=true;
   const fields=flow.held?['otp_code','resource_otp_code']:['otp_code'];
   return this.result(id,flow,flow.held?'batteries_nested_verify':'batteries_verify',fields.map(name=>field(name,{text:{type:'password'}})),{read_kind:escaped(['delivery','history'].includes(flow.pending)?flow.pending:'overview'),original_read_ack:escaped(!!flow.held)});
  }
  if(['batteries_verify','batteries_nested_verify'].includes(step)&&flow.ack&&/^[0-9]{6,8}$/.test(input.otp_code)&&(!flow.held||/^[0-9]{6,8}$/.test(input.resource_otp_code))){
   flow.ack=false;const phase=flow.pending;
   if(['delivery','history'].includes(phase)){
    flow.held=phase;const result=this.drive(id,flow,'recheck');
    if(result)return result;
    flow.proof[phase]=true;flow.held=null;this.verifiedReads++;return this.drive(id,flow,phase);
   }
   flow.proof[phase]=true;this.verifiedReads++;const result=this.drive(id,flow,phase);
   if(result)return result;
   flow.proof[flow.held]=true;flow.held=null;this.verifiedReads++;return this.drive(id,flow,flow.kind);
  }
  throw Error('Invented battery form unavailable');
 }
}
