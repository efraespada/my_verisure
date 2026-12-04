// Independent invented responses. No production policy or credential imports.
const escaped=value=>JSON.stringify(value).replace(/[\\`*_{}\[\]()#+\-.!<>|~:/]/g,ch=>'\\'+ch);
export class TerminalsFixture{
 constructor(){this.scenario='ordinary';this.reads=this.sends=this.acks=0;this.devices={
  'synthetic-one':[{alias:'<terminal> [literal](https://example.invalid/)',name:'Invented device',brand:null,OSVersion:'',status:'UNRECOGNIZED',biometric:false,timeStampLastAccess:0,authorizationDate:null,expirationDate:'Unparsed provider date'},{alias:'<terminal> [literal](https://example.invalid/)',name:null,brand:null,OSVersion:null,status:null,biometric:null,timeStampLastAccess:null,authorizationDate:null,expirationDate:null}],
  'synthetic-two':[{alias:'Second invented terminal',name:'Invented model',brand:'Invented brand',OSVersion:'synthetic',status:0,biometric:true,timeStampLastAccess:1.5,authorizationDate:0,expirationDate:null}]};}
 result(id,flow,step,data_schema=[],description_placeholders={}){flow.step=step;return{handler:'my_verisure',flow_id:id,type:'form',step_id:step,data_schema,description_placeholders,errors:{}};}
 abort(id,reason){return{handler:'my_verisure',flow_id:id,type:'abort',reason};}
 select(id,flow){
  if(flow.scenario==='empty')return this.abort(id,'terminals_empty');
  if(flow.scenario==='unknown')return this.abort(id,'terminals_unknown');
  return this.result(id,flow,'terminals_select',[{name:'terminal_ref',selector:{select:{options:this.devices[flow.entryId].map((row,i)=>({value:String(i),label:`${i+1} · ${JSON.stringify(row.alias)}`}))}}}]);
 }
 step(id,flow,values){
  if(flow.step==='terminals'){
   if(values.next_step_id!=='terminals_read')throw Error('Invented terminal mode unavailable');
   flow.scenario=this.scenario;flow.deadline=performance.now()+300000;this.reads++;
   if(flow.scenario==='native_proof')return this.abort(id,'terminals_intervention_required');
   if(['sms','send_failure','read_failure'].includes(flow.scenario))return this.result(id,flow,'terminals_read_phone',[{name:'phone_id',selector:{select:{options:[{value:'0',label:'••••12'},{value:'1',label:'••••34'}]}}}]);
   return this.select(id,flow);
  }
  if(performance.now()>=flow.deadline)return this.abort(id,'terminals_expired');
  if(flow.step==='terminals_read_phone'){
   if(!['0','1'].includes(values.phone_id))throw Error('Invented destination unavailable');this.sends++;
   if(flow.scenario==='send_failure')return this.abort(id,'terminals_unconfirmed');
   this.acks++;return this.result(id,flow,'terminals_read_verify',[{name:'otp_code',selector:{text:{type:'password'}}}]);
  }
  if(flow.step==='terminals_read_verify'){
   if(!/^[0-9]{6,8}$/.test(values.otp_code))throw Error('Invented code invalid');this.reads++;
   return flow.scenario==='read_failure'?this.abort(id,'terminals_unconfirmed'):this.select(id,flow);
  }
  if(flow.step==='terminals_select'){
   const row=this.devices[flow.entryId][values.terminal_ref];if(!row)throw Error('Invented terminal unavailable');
   return this.result(id,flow,'terminals_view',[],Object.fromEntries(Object.entries(row).map(([k,v])=>[k,escaped(v)])));
  }
  if(flow.step==='terminals_view')return this.abort(id,'terminals_closed');
  throw Error('Invented terminal step unavailable');
 }
}
