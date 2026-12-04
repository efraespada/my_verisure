import assert from 'node:assert/strict';
import test from 'node:test';
import { TerminalsFlow } from './terminals-flow.js';
const escape = text => text.replace(/[\\`*_{}\[\]()#+\-.!<>|~:/]/g,ch=>'\\'+ch);
const details = {alias:'<b>literal</b>',name:'',brand:null,OSVersion:'invented',status:'UNRECOGNIZED',biometric:false,timeStampLastAccess:0,authorizationDate:null,expirationDate:'raw date'};
const menu = step => ({handler:'my_verisure',flow_id:'owned',type:'menu',step_id:step,menu_options:step==='installation_management'?['terminals']:['terminals_read']});
const form = (step, errors={}) => ({handler:'my_verisure',flow_id:'owned',type:'form',step_id:step,errors,description_placeholders:step==='terminals_view'?Object.fromEntries(Object.entries(details).map(([k,v])=>[k,escape(JSON.stringify(v))])):{},data_schema:step==='terminals_view'?[]:step==='terminals_select'?[{name:'terminal_ref',selector:{select:{options:[{value:'0',label:'1 · Invented'}]}}}]:step.endsWith('_phone')?[{name:'phone_id',selector:{select:{options:[{value:'0',label:'••••12'}]}}}]:[{name:'otp_code',selector:{text:{type:'password'}}}]});
const abort = reason=>({handler:'my_verisure',flow_id:'owned',type:'abort',reason});
function fixture(initial='terminals_select') {
 const replies=[menu('installation_management'),menu('terminals'),form(initial)],calls=[],clock={now:0};
 const flow=new TerminalsFlow(async(...args)=>{calls.push(structuredClone(args));if(args[0]==='DELETE')return;const r=replies.shift();return typeof r==='function'?await r():r;},()=>{},()=>clock.now);
 return {flow,replies,calls,clock};
}

test('terminal details stay private, literal and unknown/empty/false/zero distinct',async()=>{
 const {flow,replies,calls}=fixture();await flow.start('entry-a','read');
 replies.push(form('terminals_view'));await flow.submit({terminal_ref:'0'});
 assert.deepEqual(flow.state.details,details);assert.deepEqual(calls.at(-1)[2],{terminal_ref:'0'});
 replies.push(abort('terminals_closed'));await flow.submit({});assert.equal(flow.state.details,null);assert.equal(flow.state.error,'');
});
test('request-owned phone ACK precedes private code; invalid fields do not send',async()=>{
 const {flow,replies,calls}=fixture('terminals_read_phone');await flow.start('entry-a','read');
 for(const value of [null,{}, {phone_id:'9'}])await flow.submit(value);
 assert.equal(calls.length,3);replies.push(form('terminals_read_verify'));await flow.submit({phone_id:'0'});
 for(const otp_code of ['12345','１２３４５６','123456789',false])await flow.submit({otp_code});
 assert.equal(calls.length,4);replies.push(form('terminals_select'));await flow.submit({otp_code:'001234'});
 assert.equal(flow.state.step,'terminals_select');assert.ok(!JSON.stringify(flow.state).includes('001234'));
});
test('empty, unknown and failure outcomes have separate notices and no retained roster',async()=>{
 for(const reason of ['terminals_empty','terminals_unknown','terminals_paused','alien']){
  const {flow,replies}=fixture();replies[2]=abort(reason);await flow.start('entry-a','read');
  assert.equal(flow.state.notice,['terminals_empty','terminals_unknown'].includes(reason)?reason:'');
  assert.equal(flow.state.error,reason==='alien'?'terminals_unconfirmed':reason==='terminals_paused'?reason:'');
 }
});
test('select validation, schema and raw primitive bounds reject unsafe results',async()=>{
 const mutations=[r=>r.type='menu',r=>r.data_schema=null,r=>r.step_id='alien',r=>r.data_schema[0].name='uuid',r=>r.data_schema[0].selector.select.options=null,r=>r.data_schema[0].selector.select.options=[],r=>r.data_schema[0].selector.select.options=Array(257).fill({value:'0',label:'x'}),r=>r.data_schema[0].selector.select.options.push({value:'0',label:'other'}),r=>r.data_schema[0].selector.select.options.push({value:'1',label:'1 · Invented'}),r=>r.data_schema[0].selector.select.options[0].value='00',r=>r.data_schema[0].selector.select.options[0].value='256',r=>r.data_schema[0].selector.select.options[0].label='\n',r=>r.data_schema[0].selector.select.options[0].extra=1];
 for(const mutate of mutations){const {flow,replies}=fixture();mutate(replies[2]);await flow.start('entry-a','read');assert.equal(flow.state.error,'terminals_unconfirmed');}
 for(const [key,value] of [['alias',7],['brand','x'.repeat(129)],['name','\n'],['status',{}],['biometric',[]],['expirationDate',true],['authorizationDate',2**54]]){
  const {flow,replies}=fixture();await flow.start('entry-a','read');const r=form('terminals_view');r.description_placeholders[key]=escape(JSON.stringify(value));replies.push(r);await flow.submit({terminal_ref:'0'});assert.equal(flow.state.error,'terminals_unconfirmed',key);
 }
});
test('literals must be bounded and escaped; repeated schemas cannot smuggle details',async()=>{
 for(const bad of [false,'x'.repeat(2049),'{', '"<b>raw</b>"']){
  const {flow,replies}=fixture();await flow.start('entry-a','read');const r=form('terminals_view');r.description_placeholders.alias=bad;replies.push(r);await flow.submit({terminal_ref:'0'});assert.equal(flow.state.error,'terminals_unconfirmed');
 }
 const {flow,replies}=fixture();await flow.start('entry-a','read');replies.push(form('terminals_select',{base:'bad'}));await flow.submit({terminal_ref:'0'});assert.equal(flow.state.error,'terminals_input_invalid');
 replies.push(form('terminals_view'));await flow.submit({terminal_ref:'0'});await flow.submit({extra:true});assert.equal(flow.state.error,'terminals_input_invalid');
});
test('submitted private state, cancellation, expiry and published revocation cannot retain details',async()=>{
 for(const selected of [null,{reason:'stale'}, {reason:null,entry_id:'other',private_actions:['terminals']},{reason:null,entry_id:'entry-a',private_actions:[]},{reason:null,entry_id:'entry-a',private_actions:null}]){
  const {flow,replies}=fixture();await flow.start('entry-a','read');replies.push(form('terminals_view'));await flow.submit({terminal_ref:'0'});await flow.reconcile(selected);assert.equal(flow.state.details,null);
 }
 const {flow,replies,clock}=fixture();await flow.start('entry-a','read');await flow.reconcile({reason:null,entry_id:'entry-a',private_actions:['terminals']});
 replies.push(form('terminals_view'));await flow.submit({terminal_ref:'0'});let release;replies.push(()=>new Promise(resolve=>release=resolve));const pending=flow.submit({});assert.equal(flow.state.details,null);await flow.cancel();release(abort('terminals_closed'));await pending;
 await flow.reconcile(null);clock.now=300001;assert.equal(await flow.tick(),false);
});
test('unsupported steps, code selectors, raw floats and default clock remain bounded',async()=>{
 const defaultFlow=new TerminalsFlow(async()=>null,()=>{});await defaultFlow.tick();
 const {flow,replies}=fixture();await flow.start('entry-a','read');
 assert.throws(()=>flow._receive(form('terminals_select'),'foreign_step'));
 flow.state.step='foreign_step';assert.equal(flow._valid({}),false);
 for(const change of [r=>r.data_schema[0].selector.select.options[0].label='unmasked phone',r=>r.data_schema[0].selector.select.options[0].value=3]){
  const {flow,replies}=fixture('terminals_read_phone');change(replies[2]);await flow.start('entry-a','read');assert.equal(flow.state.error,'terminals_unconfirmed');
 }
 for(const change of [r=>r.data_schema[0].name='token',r=>r.data_schema[0].selector.text.type='text']){
  const {flow,replies}=fixture('terminals_read_phone');await flow.start('entry-a','read');const r=form('terminals_read_verify');change(r);replies.push(r);await flow.submit({phone_id:'0'});assert.equal(flow.state.error,'terminals_unconfirmed');
 }
 const {flow:f,replies:q}=fixture();await f.start('entry-a','read');const r=form('terminals_view');r.description_placeholders.authorizationDate='1\\.0';q.push(r);await f.submit({terminal_ref:'0'});assert.equal(f.state.details.authorizationDate,1);
});
test('the real default clock and malformed detail shape close safely',async()=>{
 const clockFlow=new TerminalsFlow(async()=>null,()=>{});clockFlow.state.entryId='entry';clockFlow.deadline=performance.now()+300000;assert.equal(await clockFlow.tick(),false);
 for(const mutate of [r=>delete r.description_placeholders.brand,r=>r.errors={base:'bad'},r=>r.data_schema=[{name:'unexpected'}]]){
  const {flow,replies}=fixture();await flow.start('entry-a','read');const r=form('terminals_view');mutate(r);replies.push(r);await flow.submit({terminal_ref:'0'});assert.equal(flow.state.error,'terminals_unconfirmed');
 }
});
test('native proof requires official-app intervention and never opens an SMS field',async()=>{
 const {flow,replies,calls}=fixture();replies[2]=abort('terminals_intervention_required');await flow.start('entry-a','read');assert.equal(flow.state.error,'terminals_intervention_required');assert.equal(flow.state.step,null);assert.equal(calls.length,3);
});
