import assert from 'node:assert/strict';
import test from 'node:test';
import { BatteriesFlow } from './batteries-flow.js';

const escape=text=>text.replace(/[\\`*_{}\[\]()#+\-.!<>|~:/]/g,ch=>'\\'+ch);
const encoded=value=>escape(JSON.stringify(value));
const menu=step=>({handler:'my_verisure',flow_id:'owned',type:'menu',step_id:step,menu_options:step==='installation_management'?['batteries']:['batteries_read']});
const field=(name,options)=>({name,selector:{select:{options}}});
function form(step,{kind='overview',ack=false,details={alias:'<literal> [text]',state:1,remainingDays:0},summary={digital_count:1,non_digital_count:0},track=true,stateName='SENT',errors={}}={}){
 let metadata={},schema=[];
 if(step==='batteries_overview'){metadata={summary:encoded(summary)};schema=[{name:'battery_action',selector:{select:{translation_key:'batteries_action',options:[...(summary.digital_count>0?['select']:[]),'refresh','close']}}}];}
 else if(step==='batteries_select')schema=[field('task_ref',[{value:'0',label:'1 · Invented task'}])];
 else if(step==='batteries_phone'){metadata={read_kind:encoded(kind),original_read_ack:encoded(ack)};schema=[field('phone_id',[{value:'0',label:'••••01'}])];}
 else if(['batteries_verify','batteries_nested_verify'].includes(step)){metadata={read_kind:encoded(kind),original_read_ack:encoded(ack)};schema=(ack?['otp_code','resource_otp_code']:['otp_code']).map(name=>({name,selector:{text:{type:'password'}}}));}
 else{
  metadata={details:encoded(step==='batteries_history'?[{date:null,status:'IN_PREPARATION'}]:step==='batteries_delivery'?{courierCompany:null}:details)};
  if(step==='batteries_view')Object.assign(metadata,{tracking_available:encoded(track),state_name:encoded(stateName)});
  schema=[{name:'battery_action',selector:{select:{translation_key:'batteries_action',options:[...(step==='batteries_view'&&track?['delivery','history']:[]),'back','close']}}}];
 }
 return {handler:'my_verisure',flow_id:'owned',type:'form',step_id:step,errors,description_placeholders:metadata,data_schema:schema};
}
const abort=reason=>({handler:'my_verisure',flow_id:'owned',type:'abort',reason});
function fixture(initial=form('batteries_overview')){
 const replies=[menu('installation_management'),menu('batteries'),initial],calls=[],clock={now:0};
 const flow=new BatteriesFlow(async(...args)=>{calls.push(structuredClone(args));if(args[0]==='DELETE')return;const reply=replies.shift();return typeof reply==='function'?await reply():reply;},()=>{},()=>clock.now);
 return {flow,replies,calls,clock};
}
async function selected(f){
 await f.flow.start('entry-a','read');f.replies.push(form('batteries_select'));await f.flow.submit({battery_action:'select'});
 f.replies.push(form('batteries_view'));await f.flow.submit({task_ref:'0'});return f;
}

test('a summary cannot collapse two required fields into one comma-bearing key',async()=>{
 const first=form('batteries_overview',{summary:{'digital_count,non_digital_count':0}});
 const {flow}=fixture(first);await flow.start('entry-a','read');assert.equal(flow.state.error,'batteries_unavailable');
});

test('ordinary reads preserve literal/null/false/zero and explicit read targets',async()=>{
 for(const kind of ['delivery','history']){
  const f=await selected(fixture());assert.deepEqual(f.flow.state.details,{alias:'<literal> [text]',state:1,remainingDays:0});
  f.replies.push(form('batteries_'+kind));await f.flow.submit({battery_action:kind});assert.equal(f.flow.state.step,'batteries_'+kind);
  f.replies.push(form('batteries_overview'));await f.flow.submit({battery_action:'back'});
  f.replies.push(form('batteries_overview',{summary:{digital_count:0,non_digital_count:2}}));await f.flow.submit({battery_action:'refresh'});
  assert.deepEqual(f.flow.state.summary,{digital_count:0,non_digital_count:2});
  f.replies.push(abort('batteries_closed'));await f.flow.submit({battery_action:'close'});assert.equal(f.flow.state.error,'');assert.equal(f.flow.state.details,null);
 }
});
test('native read proof needs a masked phone ACK and never stores entered codes',async()=>{
 const f=fixture(form('batteries_phone'));await f.flow.start('entry-a','read');
 for(const input of [null,{}, {phone_id:'9'}])await f.flow.submit(input);
 assert.equal(f.calls.length,3);f.replies.push(form('batteries_verify'));await f.flow.submit({phone_id:'0'});
 for(const otp_code of ['12345','１２３４５６','123456789',false])await f.flow.submit({otp_code});
 assert.equal(f.calls.length,4);f.replies.push(form('batteries_overview'));await f.flow.submit({otp_code:'012345'});
 assert.equal(f.flow.state.step,'batteries_overview');assert.ok(!JSON.stringify(f.flow.state).includes('012345'));
});
test('shipment and nested source proof retain exact kind and require two private inputs',async()=>{
 for(const kind of ['delivery','history']){
  const f=await selected(fixture());f.replies.push(form('batteries_phone',{kind:'overview'}));await f.flow.submit({battery_action:kind});
  f.replies.push(form('batteries_verify'));await f.flow.submit({phone_id:'0'});
  f.replies.push(form('batteries_phone',{kind}));await f.flow.submit({otp_code:'111111'});
  f.replies.push(form('batteries_verify',{kind}));await f.flow.submit({phone_id:'0'});
  f.replies.push(form('batteries_phone',{ack:true}));await f.flow.submit({otp_code:'012345'});
  assert.ok(!JSON.stringify(f.flow.state).includes('012345'));assert.equal(f.flow.state.originalReadAck,true);
  f.replies.push(form('batteries_nested_verify',{ack:true}));await f.flow.submit({phone_id:'0'});
  const before=f.calls.length;await f.flow.submit({otp_code:'654321'});assert.equal(f.calls.length,before);
  f.replies.push(form('batteries_'+kind));await f.flow.submit({otp_code:'654321',resource_otp_code:'012345'});
  assert.equal(f.flow.state.step,'batteries_'+kind);assert.ok(!JSON.stringify(f.flow.state).includes('654321'));
 }
});
test('unavailable lists and missing or empty history have distinct data',async()=>{
 const f=fixture(form('batteries_overview',{summary:{digital_count:null,non_digital_count:null}}));await f.flow.start('entry-a','read');assert.equal(f.flow.state.summary.digital_count,null);
 for(const value of [null,[]]){
  const f=await selected(fixture());const reply=form('batteries_history');reply.description_placeholders.details=encoded(value);f.replies.push(reply);await f.flow.submit({battery_action:'history'});assert.deepEqual(f.flow.state.details,value);
 }
});
test('typed state names and tracking grants preserve unknown float/string/boolean metadata',async()=>{
 for(const value of [1.0,'1',false,null,0,1.5]){
  const f=fixture();await f.flow.start('entry-a','read');f.replies.push(form('batteries_select'));await f.flow.submit({battery_action:'select'});
  const reply=form('batteries_view',{details:{state:value,name:null,remainingDays:false},stateName:null,track:false});
  if(value===1)reply.description_placeholders.details=escape('{"state":1.0,"remainingDays":0}');
  f.replies.push(reply);await f.flow.submit({task_ref:'0'});assert.equal(f.flow.state.stateName,null);assert.equal(f.flow.state.trackingAvailable,false);assert.equal(f.flow.state.details.state,value);
 }
});
test('malformed summaries, schemas, metadata and literal markup close safely',async()=>{
 const mutations=[r=>r.type='menu',r=>r.data_schema=null,r=>r.step_id='foreign',r=>r.errors=null,r=>r.errors={secret:'private'},r=>r.errors={base:'foreign'},r=>r.description_placeholders=null,r=>r.description_placeholders.extra='x',r=>r.description_placeholders.summary=false,r=>r.description_placeholders.summary='x'.repeat(1048577),r=>r.description_placeholders.summary='{',r=>r.description_placeholders.summary='"<raw>"',r=>r.description_placeholders.summary=encoded({digital_count:true,non_digital_count:0}),r=>r.description_placeholders.summary=encoded({digital_count:257,non_digital_count:0}),r=>r.data_schema[0].name='foreign',r=>r.data_schema[0].selector.select.translation_key='foreign',r=>r.data_schema[0].selector.select.options=null,r=>r.data_schema[0].selector.select.options=[],r=>r.data_schema[0].selector.select.options=['select','close'],r=>r.data_schema[0].selector.select.options=['refresh','close'],r=>r.data_schema[0].selector.select.options=['select','refresh','close','close'],r=>r.data_schema[0].selector.select.options=['select','refresh','close',true]];
 for(const mutate of mutations){const reply=form('batteries_overview');mutate(reply);const {flow}=fixture(reply);await flow.start('entry-a','read');assert.equal(flow.state.error,'batteries_unavailable');assert.equal(flow.state.details,null);}
});
test('ordinal and phone choices cannot smuggle resource identity or a raw destination',async()=>{
 const mutations=[r=>r.data_schema[0].selector.select.options=null,r=>r.data_schema[0].selector.select.options=[],r=>r.data_schema[0].selector.select.options=Array(257).fill({value:'0',label:'x'}),r=>r.data_schema[0].selector.select.options[0].value='00',r=>r.data_schema[0].selector.select.options[0].label='\n',r=>r.data_schema[0].selector.select.options[0].label='x'.repeat(4097),r=>r.data_schema[0].selector.select.options[0].extra=true,r=>r.data_schema[0].selector.select.options.push({value:'1',label:'1 · Invented task'}),r=>r.data_schema[0].selector.select.options[0].label=0];
 for(const mutate of mutations){const f=fixture();await f.flow.start('entry-a','read');const r=form('batteries_select');mutate(r);f.replies.push(r);await f.flow.submit({battery_action:'select'});assert.equal(f.flow.state.error,'batteries_unavailable');}
 for(const mutate of [r=>r.data_schema[0].selector.select.options[0].label='123456789',r=>r.data_schema[0].selector.select.options=Array(17).fill({value:'0',label:'••••01'}),r=>r.data_schema[0].name='foreign']){
  const r=form('batteries_phone');mutate(r);const f=fixture(r);await f.flow.start('entry-a','read');assert.equal(f.flow.state.error,'batteries_unavailable');
 }
});
test('unknown scalar fields or state grants cannot become tracking authority',async()=>{
 const mutations=[r=>r.description_placeholders.details=encoded([]),r=>r.description_placeholders.details=encoded({address:'not allowed'}),r=>r.description_placeholders.details=encoded({alias:'x'.repeat(257)}),r=>r.description_placeholders.details=encoded({state:{}}),r=>r.description_placeholders.details=escape('{"state":1e999}'),r=>r.description_placeholders.state_name=encoded(1),r=>r.description_placeholders.state_name=encoded('FOREIGN'),r=>r.description_placeholders.state_name=encoded('PROCESSING'),r=>r.description_placeholders.tracking_available=encoded(1),r=>r.description_placeholders.state_name=encoded(null),r=>r.data_schema[0].selector.select.options=['delivery','back','close']];
 for(const mutate of mutations){const f=fixture();await f.flow.start('entry-a','read');f.replies.push(form('batteries_select'));await f.flow.submit({battery_action:'select'});const reply=form('batteries_view');mutate(reply);f.replies.push(reply);await f.flow.submit({task_ref:'0'});assert.equal(f.flow.state.error,'batteries_unavailable');}
 for(const value of [{},Array(257).fill({}),[{'address':'no'}]]){
  const f=await selected(fixture());const r=form('batteries_history');r.description_placeholders.details=encoded(value);f.replies.push(r);await f.flow.submit({battery_action:'history'});assert.equal(f.flow.state.error,'batteries_unavailable');
 }
});
test('code schemas and ACK metadata cannot widen or skip their current phase',async()=>{
 const changes=[r=>r.data_schema[0].name='token',r=>r.data_schema[0].selector.text.type='text',r=>r.data_schema[0].default='',r=>r.description_placeholders.original_read_ack=encoded(true),r=>r.description_placeholders.original_read_ack=encoded('true'),r=>r.description_placeholders.read_kind=encoded('delivery'),r=>r.description_placeholders.read_kind=encoded('foreign')];
 for(const mutate of changes){const f=fixture(form('batteries_phone'));await f.flow.start('entry-a','read');const r=form('batteries_verify');mutate(r);f.replies.push(r);await f.flow.submit({phone_id:'0'});assert.equal(f.flow.state.error,'batteries_unavailable');}
 const initial=fixture(form('batteries_phone',{ack:true}));await initial.flow.start('entry-a','read');assert.equal(initial.flow.state.error,'batteries_unavailable');
 const f=await selected(fixture());f.replies.push(form('batteries_phone',{kind:'delivery'}));await f.flow.submit({battery_action:'delivery'});
 f.replies.push(form('batteries_verify',{kind:'delivery'}));await f.flow.submit({phone_id:'0'});
 f.replies.push(form('batteries_phone'));await f.flow.submit({otp_code:'012345'});assert.equal(f.flow.state.error,'batteries_unavailable');
});
test('target and lifetime outcomes cannot publish a foreign record or false close',async()=>{
 for(const reason of ['batteries_expired','batteries_paused','batteries_official_app_required','foreign','batteries_closed']){
  const {flow}=fixture(abort(reason));await flow.start('entry-a','read');assert.equal(flow.state.error,['foreign','batteries_closed'].includes(reason)?'batteries_unavailable':reason);
 }
 const f=await selected(fixture());f.replies.push(form('batteries_history'));await f.flow.submit({battery_action:'delivery'});assert.equal(f.flow.state.error,'batteries_unavailable');
 const other=await selected(fixture());other.replies.push(form('batteries_overview'));await other.flow.submit({battery_action:'delivery'});assert.equal(other.flow.state.error,'batteries_unavailable');
 for(const selected of [null,{reason:'stale'},{reason:null,entry_id:'other',private_actions:['batteries']},{reason:null,entry_id:'entry-a',private_actions:[]},{reason:null,entry_id:'entry-a',private_actions:null}]){
  const f=await selectedFlow();await f.flow.reconcile(selected);assert.equal(f.flow.state.details,null);
 }
 async function selectedFlow(){return selected(fixture());}
});
test('receipts, in-flight cancellation, same-form errors, read-only start and real default clock',async()=>{
 const f=await selected(fixture());await f.flow.reconcile({reason:null,entry_id:'entry-a',private_actions:['batteries']});
 f.replies.push(form('batteries_view',{errors:{base:'batteries_input_invalid'}}));await f.flow.submit({battery_action:'delivery'});assert.equal(f.flow.state.error,'batteries_input_invalid');
 let release;f.replies.push(()=>new Promise(resolve=>release=resolve));const pending=f.flow.submit({battery_action:'delivery'});assert.equal(f.flow.state.details,null);await f.flow.cancel();release(form('batteries_delivery'));await pending;await f.flow.reconcile(null);
 const plain=fixture();await plain.flow.start('entry-a','change');assert.equal(plain.calls.length,0);await plain.flow.start('entry-a','read');plain.clock.now=300000;await plain.flow.tick();assert.equal(plain.flow.state.error,'batteries_expired');
 assert.throws(()=>plain.flow._receive(form('batteries_overview'),'foreign'));plain.flow.state.step='foreign';assert.equal(plain.flow._valid({}),false);
 const clockFlow=new BatteriesFlow(async()=>null,()=>{});clockFlow.state.entryId='entry';clockFlow.deadline=performance.now()+300000;assert.equal(await clockFlow.tick(),false);
});
test('phone ACK cannot change the pending read kind and a local code error keeps no input',async()=>{
 const f=await selected(fixture());f.replies.push(form('batteries_phone'));await f.flow.submit({battery_action:'delivery'});
 f.replies.push(form('batteries_verify',{kind:'delivery'}));await f.flow.submit({phone_id:'0'});assert.equal(f.flow.state.error,'batteries_unavailable');
 const retry=fixture(form('batteries_phone'));await retry.flow.start('entry-a','read');retry.replies.push(form('batteries_verify'));await retry.flow.submit({phone_id:'0'});
 retry.replies.push(form('batteries_verify',{errors:{base:'batteries_input_invalid'}}));await retry.flow.submit({otp_code:'012345'});
 assert.equal(retry.flow.state.error,'batteries_input_invalid');assert.ok(!JSON.stringify(retry.flow.state).includes('012345'));
});
