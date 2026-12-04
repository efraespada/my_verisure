// Independent invented visit state. No application builder or provider import.
const escaped=value=>JSON.stringify(value).replace(/[\\`*_{}\[\]()#+\-.!<>|~:/]/g,ch=>'\\'+ch);
const field=(name,selector)=>({name,required:true,selector});
const select=(name,options)=>field(name,{select:{options}});
export class VisitsFixture{
 constructor(){
  this.scenario='ordinary';this.reads=this.attempts=this.accepted=this.sends=this.acks=this.confirmed=0;
  this.visits={
   'synthetic-one':[
    {date:'2027-01-03',slot:'9-13',type:'Invented <visit> [literal](https://example.invalid/)',duration:0,suspended:false},
    {date:'2027-01-03',slot:'9-13',type:'Invented <visit> [literal](https://example.invalid/)',duration:null,suspended:null},
   ],
   'synthetic-two':[{date:'2027-02-11',slot:'14:00 - 18:00',type:false,duration:1.5,suspended:false}],
  };
 }
 canManage(){return this.scenario!=='read_only';}
 result(id,flow,step,schema=[],details={}){
  flow.step=step;
  const placeholders={can_manage:escaped(flow.manage),...details};
  if(step.includes('phone')||step.includes('verify'))placeholders.original_write_ack=escaped(!!flow.held);
  return{handler:'my_verisure',flow_id:id,type:'form',step_id:step,data_schema:schema,description_placeholders:placeholders,errors:{}};
 }
 abort(id,reason){return{handler:'my_verisure',flow_id:id,type:'abort',reason};}
 roster(id,flow){
  if(flow.scenario==='empty')return this.abort(id,'visits_empty');
  if(flow.scenario==='unknown')return this.abort(id,'visits_unknown');
  return this.result(id,flow,'visits_select',[select('visit_ref',flow.roster.map((row,i)=>({value:String(i),label:`${i+1} · ${JSON.stringify(row)}`})))]);
 }
 view(id,flow){
  const row=flow.roster[flow.selected],actions=['back','close'];
  if(flow.manage && row.suspended===false){actions.unshift('slots');if(row.date!==null || row.slot!==null)actions.splice(1,0,'cancel');}
  return this.result(id,flow,'visits_view',[field('visit_action',{select:{translation_key:'visits_action',options:actions}})],{details:escaped(row)});
 }
 offered(flow){return [{date:flow.from,slot:'9-13'},{date:flow.from,slot:'14:00 - 18:00'}];}
 slots(id,flow){
  if(flow.scenario==='no_slots')return this.abort(id,'visits_no_slots');
  if(flow.scenario==='unknown_slots')return this.abort(id,'visits_slots_unknown');
  flow.offers=this.offered(flow);
  return this.result(id,flow,'visits_slots',[select('slot_ref',flow.offers.map((row,i)=>({value:String(i),label:`${i+1} · ${row.date} · ${row.slot}`})))],{complete:escaped(true)});
 }
 review(id,flow){return this.result(id,flow,'visits_review',[{...field('confirm',{boolean:{}}),default:false}],{details:escaped(flow.roster[flow.selected]),change:escaped(flow.change)});}
 challenge(flow,phase){
  if(flow.proof[phase])return false;
  if(flow.scenario==='all_sms')return !phase.startsWith('recheck');
  if(flow.scenario==='read_sms'||flow.scenario==='send_failure')return phase==='read';
  if(flow.scenario==='write_sms')return phase==='write';
  return flow.scenario==='nested' && ['write','recheck_list','recheck_slots','readback'].includes(phase);
 }
 drive(id,flow){
  while(flow.queue.length){
   const phase=flow.queue[0];
   if(phase==='write')this.attempts++;else this.reads++;
   if(phase==='read' && flow.scenario==='native_proof')return this.abort(id,'visits_intervention_required');
   if(phase==='preflight' && flow.scenario==='conflict')return this.abort(id,'visits_conflict');
   if(phase==='preflight'){
    const current=this.visits[flow.entryId][flow.selected];
    const clock=value=>value.split('-').map(part=>{const [hour,minute=0]=part.trim().split(':').map(Number);return hour*60+minute;}).join('-');
    const unchanged=flow.change.reason?current.date===null && current.slot===null:current.date===flow.change.date && current.slot!==null && clock(current.slot)===clock(flow.change.slot);
    if(unchanged)return this.abort(id,'visits_unchanged');
   }
   if(phase==='readback' && flow.scenario==='readback_failure')return this.abort(id,'visits_readback_unconfirmed');
   if(phase==='readback' && flow.scenario==='readback_native')return this.abort(id,'visits_readback_intervention_required');
   if(this.challenge(flow,phase)){
    flow.pending=phase;
    return this.result(id,flow,flow.accepted?'visits_readback_phone':'visits_phone',[select('phone_id',[{value:'0',label:'••••12'},{value:'1',label:'••••34'}])]);
   }
   flow.queue.shift();
   if(phase==='read')return this.roster(id,flow);
   if(phase==='capacity')return this.slots(id,flow);
   if(phase==='write'){
    this.accepted++;flow.accepted=true;flow.held=false;
    const row=this.visits[flow.entryId][flow.selected];
    if(flow.change.reason)Object.assign(row,{date:null,slot:null});
    else Object.assign(row,{date:flow.change.date,slot:flow.change.slot==='9-13'?'09:00 - 13:00':flow.change.slot});
   }
   if(phase==='readback'){
    const actual=this.visits[flow.entryId][flow.selected];
    if(flow.change.reason?actual.date!==null||actual.slot!==null:actual.date!==flow.change.date)throw Error('Invented readback mismatch');
    this.confirmed++;return this.abort(id,'visits_confirmed');
   }
  }
  throw Error('Invented visit queue ended without an outcome');
 }
 step(id,flow,values){
  if(flow.step==='visits'){
   if(values.next_step_id!=='visits_read')throw Error('Invented visit mode unavailable');
   flow.scenario=this.scenario;flow.manage=this.canManage();flow.deadline=performance.now()+300000;
   flow.roster=structuredClone(this.visits[flow.entryId]);flow.proof={};flow.queue=['read'];flow.accepted=flow.held=false;
   if(flow.scenario==='unscheduled'){flow.roster[0].date=flow.roster[0].slot=null;this.visits[flow.entryId][0].date=this.visits[flow.entryId][0].slot=null;}
   return this.drive(id,flow);
  }
  if(performance.now()>=flow.deadline)return this.abort(id,'visits_expired');
  if(flow.step==='visits_select'){
   if(!/^(?:0|[1-9][0-9]{0,2})$/.test(values.visit_ref) || !flow.roster[Number(values.visit_ref)])throw Error('Invented visit unavailable');
   flow.selected=Number(values.visit_ref);return this.view(id,flow);
  }
  if(flow.step==='visits_view'){
   if(values.visit_action==='close')return this.abort(id,'visits_closed');
   if(values.visit_action==='back')return this.roster(id,flow);
   if(!flow.manage || flow.roster[flow.selected].suspended!==false)throw Error('Invented visit change unavailable');
   if(values.visit_action==='slots')return this.result(id,flow,'visits_date',[field('date_from',{date:{}})]);
   if(values.visit_action==='cancel')return this.result(id,flow,'visits_cancel',[field('reason',{select:{translation_key:'visits_cancellation_reason',options:['canNot','dontWant']}})]);
   throw Error('Invented action unavailable');
  }
  if(flow.step==='visits_date'){
   if(typeof values.date_from!=='string'||!/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(values.date_from))throw Error('Invented date invalid');
   flow.from=values.date_from;flow.queue=['capacity'];return this.drive(id,flow);
  }
  if(flow.step==='visits_slots'){
   const row=flow.offers[values.slot_ref];if(!row)throw Error('Invented offer unavailable');
   flow.change=structuredClone(row);return this.review(id,flow);
  }
  if(flow.step==='visits_cancel'){
   if(!['canNot','dontWant'].includes(values.reason))throw Error('Invented reason unavailable');
   flow.change={reason:values.reason};return this.review(id,flow);
  }
  if(flow.step==='visits_review'){
   if(values.confirm!==true)throw Error('Invented review unconfirmed');
   flow.queue=['preflight',...(flow.change.reason?[]:['preflight_slots']),'write','readback'];return this.drive(id,flow);
  }
  if(flow.step.includes('phone')){
   if(!['0','1'].includes(values.phone_id))throw Error('Invented destination unavailable');this.sends++;
   if(flow.scenario==='send_failure')return this.abort(id,'visits_unconfirmed');
   this.acks++;
   const step=flow.held?'visits_nested_verify':flow.accepted?'visits_readback_verify':'visits_verify';
   const schema=[field('otp_code',{text:{type:'password'}})];
   if(flow.held)schema.push(field('write_otp_code',{text:{type:'password'}}));
   return this.result(id,flow,step,schema);
  }
  if(flow.step.includes('verify')){
   if(!/^[0-9]{6,8}$/.test(values.otp_code) || flow.held && !/^[0-9]{6,8}$/.test(values.write_otp_code))throw Error('Invented code invalid');
   const phase=flow.pending;flow.proof[phase]=true;
   if(phase==='write'){
    if(flow.scenario==='nested'){
     flow.held=true;flow.queue.unshift('recheck_list',...(flow.change.reason?[]:['recheck_slots']));
    }else{
     this.reads+=flow.change.reason?1:2;
    }
   }
   return this.drive(id,flow);
  }
  throw Error('Invented visit step unavailable');
 }
}
