import assert from 'node:assert/strict';
import test from 'node:test';
import { VisitsFlow } from './visits-flow.js';

const escape=text=>text.replace(/[\\`*_{}\[\]()#+\-.!<>|~:/]/g,ch=>'\\'+ch);
const literal=value=>escape(JSON.stringify(value));
const baseline={date:'2027-01-03',slot:'9-13',type:null,duration:0,suspended:false};
const menu=step=>({handler:'my_verisure',flow_id:'owned',type:'menu',step_id:step,menu_options:step==='installation_management'?['visits']:['visits_read']});
const abort=reason=>({handler:'my_verisure',flow_id:'owned',type:'abort',reason});
const field=(name,selector)=>({name,required:true,selector});
function form(step,{canManage=true,details=baseline,change={date:'2027-01-09',slot:'9-13'},complete=true,originalAck=false,errors={}}={}){
 const placeholders={can_manage:literal(canManage)};
 let schema;
 if(step==='visits_select')schema=[field('visit_ref',{select:{options:[{value:'0',label:'1 · Invented visit'}]}})];
 else if(step==='visits_view'){
  placeholders.details=literal(details);
  schema=[field('visit_action',{select:{translation_key:'visits_action',options:canManage?['slots','cancel','back','close']:['back','close']}})];
 }else if(step==='visits_date')schema=[field('date_from',{date:{}})];
 else if(step==='visits_cancel')schema=[field('reason',{select:{translation_key:'visits_cancellation_reason',options:['canNot','dontWant']}})];
 else if(step==='visits_slots'){
  placeholders.complete=literal(complete);
  schema=[field('slot_ref',{select:{options:[{value:'0',label:'1 · 2027-01-09 · 9-13'}]}})];
 }else if(step==='visits_review'){
  placeholders.details=literal(details);placeholders.change=literal(change);
  schema=[{...field('confirm',{boolean:{}}),default:false}];
 }else if(step.includes('phone')){
  placeholders.original_write_ack=literal(originalAck);
  schema=[field('phone_id',{select:{options:[{value:'0',label:'••••01'}]}})];
 }else{
  placeholders.original_write_ack=literal(originalAck);
  schema=[field('otp_code',{text:{type:'password'}})];
  if(step==='visits_nested_verify')schema.push(field('write_otp_code',{text:{type:'password'}}));
 }
 return {handler:'my_verisure',flow_id:'owned',type:'form',step_id:step,data_schema:schema,description_placeholders:placeholders,errors};
}
function fixture(initial='visits_select',canManage=true){
 const replies=[menu('installation_management'),menu('visits'),form(initial,{canManage})],calls=[],clock={now:0};
 const flow=new VisitsFlow(async(...args)=>{
  calls.push(structuredClone(args));if(args[0]==='DELETE')return;
  const value=replies.shift();return typeof value==='function'?await value():value;
 },()=>{},()=>clock.now);
 return {flow,replies,calls,clock};
}
async function view(f){
 await f.flow.start('entry-a','read');f.replies.push(form('visits_view'));await f.flow.submit({visit_ref:'0'});
}
async function review(f,cancel=false){
 await view(f);
 f.replies.push(form(cancel?'visits_cancel':'visits_date'));await f.flow.submit({visit_action:cancel?'cancel':'slots'});
 if(!cancel){f.replies.push(form('visits_slots'));await f.flow.submit({date_from:'2027-01-09'});}
 f.replies.push(form('visits_review',{change:cancel?{reason:'dontWant'}:undefined}));
 await f.flow.submit(cancel?{reason:'dontWant'}:{slot_ref:'0'});
}

test('booking and cancellation require local review and explicit true confirmation',async()=>{
 for(const cancel of [false,true]){
  const f=fixture();await review(f,cancel);
  assert.deepEqual(f.flow.state.details,baseline);
  const before=f.calls.length;await f.flow.submit({confirm:false});assert.equal(f.calls.length,before);
  assert.equal(f.flow.state.error,'visits_input_invalid');
  f.replies.push(abort('visits_confirmed'));await f.flow.submit({confirm:true});
  assert.equal(f.flow.state.notice,'visits_confirmed');assert.equal(f.flow.state.details,null);
 }
});
test('read-only details, unknown values, literal content and close/back stay private',async()=>{
 const f=fixture('visits_select',false);await f.flow.start('entry-a','read');
 const record={date:null,slot:null,type:'<b>[literal](https://invalid.example)</b>',duration:0,suspended:false};
 f.replies.push(form('visits_view',{canManage:false,details:record}));await f.flow.submit({visit_ref:'0'});
 assert.deepEqual(f.flow.state.details,record);assert.equal(f.flow._valid({visit_action:'slots'}),false);
 f.replies.push(form('visits_select',{canManage:false}));await f.flow.submit({visit_action:'back'});
 f.replies.push(form('visits_view',{canManage:false,details:{}}));await f.flow.submit({visit_ref:'0'});
 assert.deepEqual(f.flow.state.details,{});
 f.replies.push(abort('visits_closed'));await f.flow.submit({visit_action:'close'});assert.equal(f.flow.state.error,'');
});
test('read and capacity SMS expose codes only after the phone step',async()=>{
 const f=fixture('visits_phone');await f.flow.start('entry-a','read');
 assert.equal(f.flow._valid({otp_code:'012345'}),false);
 f.replies.push(form('visits_verify'));await f.flow.submit({phone_id:'0'});
 f.replies.push(form('visits_select'));await f.flow.submit({otp_code:'012345'});
 f.replies.push(form('visits_view'));await f.flow.submit({visit_ref:'0'});
 f.replies.push(form('visits_date'));await f.flow.submit({visit_action:'slots'});
 f.replies.push(form('visits_phone'));await f.flow.submit({date_from:'2027-01-09'});
 f.replies.push(form('visits_verify'));await f.flow.submit({phone_id:'0'});
 f.replies.push(form('visits_slots',{complete:false}));await f.flow.submit({otp_code:'112233'});
 assert.equal(f.flow.state.complete,false);assert.equal(f.flow.state.step,'visits_slots');
 assert(!JSON.stringify(f.flow.state).includes('012345'));
});
test('nested read/capacity proof uses distinct password inputs then readback cannot resend a write',async()=>{
 const f=fixture();await review(f);
 f.replies.push(form('visits_phone'));await f.flow.submit({confirm:true});
 f.replies.push(form('visits_verify'));await f.flow.submit({phone_id:'0'});
 f.replies.push(form('visits_phone',{originalAck:true}));await f.flow.submit({otp_code:'012345'});
 f.replies.push(form('visits_nested_verify',{originalAck:true}));await f.flow.submit({phone_id:'0'});
 const before=f.calls.length;await f.flow.submit({otp_code:'112233'});assert.equal(f.calls.length,before);
 f.replies.push(form('visits_phone',{originalAck:true}));await f.flow.submit({otp_code:'112233',write_otp_code:'012345'});
 f.replies.push(form('visits_nested_verify',{originalAck:true}));await f.flow.submit({phone_id:'0'});
 f.replies.push(form('visits_readback_phone'));await f.flow.submit({otp_code:'445566',write_otp_code:'012345'});
 assert.equal(f.flow.state.accepted,true);
 f.replies.push(form('visits_readback_verify'));await f.flow.submit({phone_id:'0'});
 f.replies.push(abort('visits_confirmed'));await f.flow.submit({otp_code:'778899'});
 assert.equal(f.flow.state.notice,'visits_confirmed');assert.equal(f.flow.state.step,null);
});
test('known acceptance survives a failed or cancelled confirmation without private data',async()=>{
 for(const reason of ['', 'visits_expired','visits_unconfirmed','visits_readback_paused']){
  const f=fixture();await review(f);
  f.replies.push(form('visits_readback_phone'));await f.flow.submit({confirm:true});
  await f.flow.cancel(reason);
  assert.equal(f.flow.state.error,reason==='visits_readback_paused'?reason:'visits_readback_unconfirmed');
  assert.equal(f.flow.state.details,null);assert.equal(f.flow.state.entryId,null);
 }
});
test('empty, unknown, no-slot, unchanged and official-app outcomes have bounded routes',async()=>{
 for(const reason of ['visits_empty','visits_unknown','visits_intervention_required','unknown-reason']){
  const f=fixture();f.replies[2]=abort(reason);await f.flow.start('entry-a','read');
  assert.equal(f.flow.state.notice,['visits_empty','visits_unknown'].includes(reason)?reason:'');
  assert.equal(f.flow.state.error,reason==='unknown-reason'?'visits_unconfirmed':reason==='visits_intervention_required'?reason:'');
 }
 for(const reason of ['visits_no_slots','visits_slots_unknown']){
  const f=fixture();await view(f);f.replies.push(form('visits_date'));await f.flow.submit({visit_action:'slots'});
  f.replies.push(abort(reason));await f.flow.submit({date_from:'2027-01-09'});assert.equal(f.flow.state.notice,reason);
 }
 const f=fixture();await review(f);f.replies.push(abort('visits_unchanged'));await f.flow.submit({confirm:true});assert.equal(f.flow.state.notice,'visits_unchanged');
});
test('false completion, old scalar nested continuation and missing original ACK are denied',async()=>{
 const f=fixture();await f.flow.start('entry-a','read');
 for(const reason of ['visits_confirmed','visits_unchanged','visits_closed','visits_no_slots'])assert.throws(()=>f.flow._receive(abort(reason),'open'));
 assert.throws(()=>f.flow._receive(form('visits_nested_verify',{originalAck:true}),'visits_phone'));
 assert.throws(()=>f.flow._receive(form('visits_readback_phone'),'visits_verify'));
 assert.throws(()=>f.flow._receive(form('visits_nested_verify'),'visits_phone'));
 const g=fixture();await review(g);g.replies.push(form('visits_phone'));await g.flow.submit({confirm:true});
 g.replies.push(form('visits_verify'));await g.flow.submit({phone_id:'0'});
 g.replies.push(form('visits_phone',{originalAck:true}));await g.flow.submit({otp_code:'012345'});
 g.replies.push(form('visits_nested_verify',{originalAck:true}));await g.flow.submit({phone_id:'0'});
 assert.throws(()=>g.flow._receive(form('visits_verify'),'visits_nested_verify'));
});
test('malformed scalar metadata and byte literals cannot become trusted visit details',async()=>{
 for(const encoded of [false,'x'.repeat(8193),'{','"<b>raw</b>"',literal([]),literal({foreign:1}),literal({type:{}}),literal({duration:2**53}),literal({type:'x'.repeat(257)})]){
  const f=fixture();await f.flow.start('entry-a','read');const r=form('visits_view');r.description_placeholders.details=encoded;
  assert.throws(()=>f.flow._receive(r,'visits_select'));
 }
 const f=fixture();await f.flow.start('entry-a','read');const r=form('visits_view');
 r.description_placeholders.details=escape(JSON.stringify(baseline).replace('"duration":0','"duration":1.0'));
 f.replies.push(r);await f.flow.submit({visit_ref:'0'});assert.equal(f.flow.state.details.duration,1);
});
test('unknowns cannot silently grant booking or cancellation',async()=>{
 for(const details of [{...baseline,suspended:null},{...baseline,date:0},{...baseline,slot:'23-6'},{...baseline,date:null,slot:null}, {suspended:false},{...baseline,slot:null}]){
  const f=fixture();await f.flow.start('entry-a','read');assert.throws(()=>f.flow._receive(form('visits_view',{details}),'visits_select'));
 }
 const f=fixture();await f.flow.start('entry-a','read');const r=form('visits_view',{details:{...baseline,date:null,slot:null}});
 r.data_schema[0].selector.select.options=['slots','back','close'];f.replies.push(r);await f.flow.submit({visit_ref:'0'});assert.equal(f.flow.state.error,'');
});
test('every displayed selector and proof schema is operation specific',async()=>{
 const f=fixture();await f.flow.start('entry-a','read');
 const cases=[
  ['visits_select','open',r=>r.data_schema=[]],
  ['visits_select','open',r=>r.data_schema[0].selector.select.options=[]],
  ['visits_select','open',r=>r.data_schema[0].selector.select.options[0].value='001'],
  ['visits_select','open',r=>r.data_schema[0].selector.select.options[0].label='bad\n'],
  ['visits_select','open',r=>r.data_schema[0].selector.select.options[0].label=0],
  ['visits_select','open',r=>r.data_schema[0].selector.select.options[0].extra=true],
  ['visits_select','open',r=>r.data_schema[0].selector.select.options.push({value:'1',label:r.data_schema[0].selector.select.options[0].label})],
  ['visits_select','open',r=>r.data_schema[0].selector.select.options=Array.from({length:257},(_,i)=>({value:String(i),label:String(i)}))],
  ['visits_phone','open',r=>r.data_schema[0].selector.select.options[0].label='unmasked phone'],
  ['visits_view','visits_select',r=>r.data_schema[0].selector.select.translation_key='foreign'],
  ['visits_view','visits_select',r=>r.data_schema[0].selector.select.options=['foreign']],
  ['visits_view','visits_select',r=>r.data_schema[0].selector.select.options=['back','back','close']],
  ['visits_view','visits_select',r=>r.data_schema[0].selector.select.options=['slots']],
  ['visits_view','visits_select',r=>r.description_placeholders.can_manage=literal(false)],
  ['visits_date','visits_view',r=>r.data_schema[0].selector={text:{type:'text'}}],
  ['visits_cancel','visits_view',r=>r.data_schema[0].selector.select.options=['canNot']],
  ['visits_slots','visits_date',r=>r.description_placeholders.complete='null'],
  ['visits_slots','visits_date',r=>r.description_placeholders.can_manage='false'],
  ['visits_review','visits_slots',r=>r.data_schema[0].default=true],
  ['visits_review','visits_slots',r=>r.data_schema[0].selector={text:{type:'text'}}],
  ['visits_verify','visits_phone',r=>r.data_schema[0].selector.text.type='text'],
  ['visits_verify','visits_phone',r=>r.data_schema[0].default='012345'],
  ['visits_verify','visits_phone',r=>r.description_placeholders.original_write_ack='null'],
  ['visits_verify','visits_phone',r=>r.description_placeholders.original_write_ack='true'],
 ];
 for(const [step,previous,mutate] of cases){const r=form(step);mutate(r);assert.throws(()=>f.flow._receive(r,previous),undefined,'malformed '+step);}
 assert.throws(()=>f.flow._receive({...form('visits_select'),description_placeholders:{}},'open'));
 assert.throws(()=>f.flow._receive({...form('visits_select'),description_placeholders:{can_manage:'null'}},'open'));
 assert.throws(()=>f.flow._receive({...form('visits_select'),errors:{other:'bad'}},'open'));
 assert.throws(()=>f.flow._receive({...form('visits_select'),errors:{base:'foreign'}},'open'));
 assert.throws(()=>f.flow._receive(form('visits_select'),'alien'));
 assert.throws(()=>f.flow._receive(form('visits_select'),'visits_select'));
});
test('review validates actual calendar dates and time ranges without inventing timezone units',async()=>{
 for(const change of [[],{}, {reason:'other'}, {date:null,slot:'9-13'}, {date:'0000-01-01',slot:'9-13'}, {date:'2027-02-31',slot:'9-13'}, {date:'2027-01-09',slot:null}, {date:'2027-01-09',slot:'9-13'+' '.repeat(32)}, {date:'2027-01-09',slot:'evening'}, {date:'2027-01-09',slot:'23-6'}, {date:'2027-01-09',slot:'9:60-13'}, {date:'2027-01-09',slot:'9-13:60'}, {date:'2027-01-09',slot:'0-24:01'}]){
  const f=fixture();await f.flow.start('entry-a','read');assert.throws(()=>f.flow._receive(form('visits_review',{change}),'visits_slots'));
 }
 for(const value of ['0-24','00:00 - 24:00','9:05-13','9-13:15']){
  const f=fixture();await f.flow.start('entry-a','read');f.flow._receive(form('visits_review',{change:{date:'2028-02-29',slot:value}}),'visits_slots');assert.equal(f.flow.state.change.slot,value);
 }
});
test('invalid submissions and failed forms keep the original deadline and bounded local fields',async()=>{
 const f=fixture();await f.flow.start('entry-a','read');
 f.replies.push(form('visits_select',{errors:{base:'visits_input_invalid'}}));await f.flow.submit({visit_ref:'0'});assert.equal(f.flow.state.error,'visits_input_invalid');
 await f.flow.submit(null);assert.equal(f.flow.state.error,'visits_input_invalid');
 f.flow.state.step='foreign_step';assert.equal(f.flow._valid({}),false);
 f.flow.state.step='visits_date';for(const value of [null,'２０２７-01-01','2027-02-31','0000-01-01'])assert.equal(f.flow._valid({date_from:value}),false);
 assert.equal(f.flow._valid({date_from:'0001-01-01'}),true);
});
test('scope revocation, stale receipts, queued replies and expiry cannot publish old data',async()=>{
 for(const selected of [null,{reason:'stale'},{reason:null,entry_id:'other',private_actions:['visits']},{reason:null,entry_id:'entry-a',private_actions:null},{reason:null,entry_id:'entry-a',private_actions:[]},{reason:null,entry_id:'entry-a',private_actions:['visits']}]){
  const f=fixture();await view(f);await f.flow.reconcile(selected);assert.equal(f.flow.state.details,null);
 }
 const f=fixture();await view(f);await f.flow.reconcile({reason:null,entry_id:'entry-a',private_actions:['visits','visits_manage']});assert(f.flow.state.details);
 const before=f.calls.length;await f.flow.submit({visit_action:'close'},{entry:'other',generation:f.flow.generation,receipt:0,step:'visits_view'});assert.equal(f.calls.length,before);
 let release;f.replies.push(()=>new Promise(resolve=>release=resolve));const pending=f.flow.submit({visit_action:'back'});assert.equal(f.flow.state.details,null);
 await f.flow.cancel();release(form('visits_select'));await pending;assert.equal(f.flow.state.step,null);
 await f.flow.reconcile(null);f.clock.now=300001;assert.equal(await f.flow.tick(),false);
 const g=fixture();await g.flow.start('entry-a','read');g.clock.now=300000;assert.equal(await g.flow.tick(),true);assert.equal(g.flow.state.error,'visits_expired');
 const defaultClock=new VisitsFlow(async()=>null,()=>{});defaultClock.state.entryId='entry';defaultClock.deadline=performance.now()+300000;assert.equal(await defaultClock.tick(),false);
});
