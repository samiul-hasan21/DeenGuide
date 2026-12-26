// Run with node --test tests/android_chat.test.cjs. No network or API key needed.
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const read=name=>fs.readFileSync(path.join(__dirname,'..',name),'utf8');
const engine=read('android/offline/engine.js');
const book=JSON.parse(read('data/reader/quran_full.json'));
const ok=obj=>({ok:true,status:200,json:async()=>obj});
const generated=obj=>ok({candidates:[{content:{parts:[{text:JSON.stringify(obj)}]}}]});
const error=status=>({ok:false,status,json:async()=>({error:{message:'PRIVATE DIAGNOSTIC'}})});
const listing=ok({models:['gemini-3.5-flash','gemini-2.5-flash-lite'].map(m=>({
 name:'models/'+m,supportedGenerationMethods:['generateContent']
}))});
function app(remote,online=true){
 const calls=[],delays=[],progress=[];
 const context={
  window:{}, URLSearchParams, TextEncoder,
  AbortController,URL,navigator:{onLine:online},clearTimeout(){},
  setTimeout(fn,ms){
   if(ms===2000||ms===4000||ms===8000){delays.push(ms);fn()}
   return 1;
  },
  async fetch(url,opts){
   if(url==='data/quran_full.json')return ok(book);
   if(url==='data/hadith.json')return ok(JSON.parse(read(url)));
   calls.push(url);
   return remote(url,opts);
  }
 };
 vm.runInNewContext(engine,context);
 vm.runInNewContext(read('android/mobile/online.js'),context);
 context.window.DG_SESSION.gemini=remote?'mock':'';
 const ask=async(question,extra={})=>(await context.window.askOnline(
  {thread_id:'abc',question,...extra},t=>progress.push(t)
 )).text;
 return {ask,calls,delays,progress};
}

test('all 6236 references return their own Arabic, English and citation locally',async()=>{
 const {ask,calls}=app(()=>error(503));
 let count=0;
 for(const s of book.surahs)for(const [a,ar,en] of s.verses){
  const id=s.n+':'+a;
  const answer=await ask('Quran '+id,{private:true});
  assert.ok(answer.includes('Quran '+id+' (')&&answer.includes(ar)&&answer.includes(en),id);
  count++;
 }
 assert.equal(count,6236);
 assert.match(await ask('১১৪:৬'),/Quran 114:6 /);
 assert.match(await ask('2:287'),/couldn't find/);
 assert.equal(calls.length,0);
});
test('a persistent 503 switches models, retries 2/4/8 seconds and retains anxiety sources',async()=>{
 const {ask,calls,delays,progress}=app(url=>url.includes('pageSize')?listing:error(503));
 const answer=await ask("I'm feeling anxious");
 assert.deepEqual(delays,[2000,4000,8000]);
 assert.equal(calls.filter(u=>u.includes('generateContent')).length,4);
 assert.ok(calls.at(-1).includes('gemini-2.5-flash-lite'));
 assert.match(progress[0],/Quran 13:28 /);
 assert.match(answer,/Quran 13:28 /);
 assert.match(answer,/Sahih al-Bukhari 6369/);
 assert.doesNotMatch(answer,/503|PRIVATE DIAGNOSTIC/);
});
test('alternative Gemini model can finish the answer',async()=>{
 const {ask,calls}=app(url=>url.includes('pageSize')?listing:url.includes('gemini-3.5-flash')?
  error(503):generated({explanation:'A verified reflection.',used_evidence_ids:['quran:94:5']}));
 const text=await ask('I am feeling overwhelmed');
 assert.match(text,/A verified reflection/);
 assert.match(text,/Quran 94:5 /);
 assert.equal(calls.length,4);
});
test('network loss during planning and explanation both preserve evidence',async()=>{
 const a=app(()=>{throw Error('PRIVATE DIAGNOSTIC')});
 assert.match(await a.ask('What does the Quran say about patience?'),/Quran \d+:\d+/);
 const b=app((url,o)=>o.body.includes('prepare a search')?
  generated({category:'quran',standalone:'patience',queries:['patience']}):error(503));
 const text=await b.ask('Tell me about patience');
 assert.match(text,/Quran \d+:\d+/);
 assert.doesNotMatch(text,/PRIVATE|503/);
 assert.deepEqual(b.delays,[2000,4000,8000]);
});
test('offline English, Bangla, hadith filtering, no match, rulings and crisis routing',async()=>{
 const {ask,calls}=app(()=>error(503),false);
 assert.match(await ask('আমার মন খারাপ'),/Quran 12:86 /);
 assert.match(await ask('আমি দুশ্চিন্তায় আছি'),/Quran 13:28 /);
 assert.match(await ask('I feel lonely'),/Quran 2:186 /);
 assert.match(await ask('I am feeling guilty'),/Quran 39:53 /);
 assert.match(await ask('I am angry'),/Quran 3:134 /);
 assert.match(await ask('I feel overwhelmed'),/Quran 94:5 /);
 assert.match(await ask('Hadith about worry'),/Sahih al-Bukhari 6369/);
 assert.match(await ask('xyzzyplugh'),/find a local match/);
 assert.match(await ask('Is xyzzyplugh halal?'),/scholar/);
 assert.match(await ask('I feel anxious and want to die'),/real-person support/);
 assert.equal(calls.length,0);
});
test('missing key and rejected credentials produce local results without retries',async()=>{
 for(const remote of [undefined,()=>error(403)]){
  const {ask,delays}=app(remote);
  assert.match(await ask('feeling anxious'),/Quran 13:28 /);
  assert.equal(delays.length,0);
 }
});
test('unsupported model citations never appear as evidence',async()=>{
 const {ask}=app(()=>generated({explanation:'Unsupported claim',used_evidence_ids:['quran:999:999']}));
 const text=await ask('I am overwhelmed');
 assert.doesNotMatch(text,/Unsupported claim|999:999/);
 assert.match(text,/Quran 94:5 /);
});

test('keyword search finds verses absent from the curated subset',async()=>{
 const curated=JSON.parse(read('data/quran.json'));
 const {ask}=app();
 for(const [word,s,a] of [['spider',29,41],['mosquito',2,26],['ginger',76,17]]){
  assert.ok(!curated.some(x=>x.surah===s&&x.ayah===a));
  assert.ok((await ask('What does the Quran say about '+word+'?')).includes('Quran '+s+':'+a+' '));
 }
});
test('404 uses an available alternative without retrying the retired model',async()=>{
 const {ask,calls}=app(url=>url.includes('pageSize')?listing:url.includes('gemini-3.5-flash')?
  error(404):generated({explanation:'Recovered response',used_evidence_ids:['quran:13:28']}));
 assert.match(await ask('I am feeling anxious'),/Recovered response/);
 assert.equal(calls.length,3);
});
test('malformed response and excessive Retry-After give a readable local fallback',async()=>{
 for(const remote of [()=>ok({candidates:[]}),()=>({...error(429),headers:{get:()=> '180'}})]){
  const {ask,delays}=app(remote);
  const answer=await ask('I feel anxious');
  assert.match(answer,/Quran 13:28 /);
  assert.doesNotMatch(answer,/429|PRIVATE|TypeError/);
  assert.equal(delays.length,0);
 }
});
