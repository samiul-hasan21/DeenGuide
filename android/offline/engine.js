/* DeenGuide offline engine: does inside the app what api.py does on the PC (Today, Read, Stories, Quiz, Chat). */
(()=>{
const CFG=window.DG_CFG||{},J={};
const load=async n=>J[n]||(J[n]=await(await fetch('data/'+n+'.json')).json());
const sha=async s=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s)))].map(b=>b.toString(16).padStart(2,'0')).join('');
const gcd=(a,b)=>b?gcd(b,a%b):a,slug=s=>[...s].map(c=>/[a-z0-9]/i.test(c)?c.toLowerCase():'-').join('').replace(/^-+|-+$/g,'');
const R=a=>a[Math.floor(Math.random()*a.length)],shuf=a=>{a=[...a];for(let i=a.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[a[i],a[j]]=[a[j],a[i]]}return a},samp=(a,k)=>shuf(a).slice(0,k);
const REC={alafasy:'Alafasy_128kbps',husary:'Husary_128kbps',abdulbasit:'Abdul_Basit_Murattal_192kbps',minshawy:'Minshawy_Murattal_128kbps',sudais:'Abdurrahmaan_As-Sudais_192kbps',shuraym:'Saood_ash-Shuraym_128kbps'};
const p3=n=>String(n).padStart(3,'0'),audio=(r,s,a)=>`https://everyayah.com/data/${REC[r]||REC.alafasy}/${p3(s)}${p3(a)}.mp3`;
const quran=()=>load('quran_full'),surah=async n=>(await quran()).surahs[n-1];
const hadith=async()=>{const r=await load('hadith');r.forEach(h=>h.id=`hadith:${slug(h.collection)}:${h.number}`);return r};
async function resolve(ref){const p=ref.split(':');
 if(p[0]=='quran'){const s=await surah(+p[1]),v=s.verses[p[2]-1];return{title:`Quran ${p[1]}:${p[2]} (Surah ${s.name})`,arabic:v[1],en:v[2],audio:audio('alafasy',+p[1],+p[2]),url:'',extra:''}}
 const h=(await hadith()).find(x=>x.id==ref);return h&&{title:`${h.collection} ${h.number}`,arabic:h.arabic||'',en:h.text,audio:'',url:h.source_url||'',extra:h.grade||''}}
// ---------------------------------------------------------------- Today (same pick as the server: same date = same ayah/hadith)
const PROMPTS=["What is one small way you can act on this today?","Which part of this speaks to what you are going through right now?","What are you grateful for after reading this?","Is there someone you could share this reminder with today?","What would change if you remembered this every day this week?","What does this ask of you, and what does it comfort you with?","Is there a worry you can place in Allah's hands after reading this?","How could this guide the way you treat the people around you?","Which word or phrase stays with you most, and why?","What is one habit this encourages you to start or restart?","Think of a moment when this was true in your own life. What happened?","What dua would you make after reflecting on this?"];
const DN=['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'],MN=['January','February','March','April','May','June','July','August','September','October','November','December'];
const stride=n=>{let a=Math.max(1,Math.floor(n*0.6180339887));while(gcd(a,n)!=1)a++;return a};
const pick=async(o,n,kind)=>(o*stride(n)+parseInt((await sha(kind)).slice(0,8),16)%n)%n;
async function daily(q){const t=new Date(),m=/(\d{4})-(\d\d)-(\d\d)/.exec(q.get('day')||'')||[0,t.getFullYear(),t.getMonth()+1,t.getDate()];
 const y=+m[1],mo=+m[2],d=+m[3],o=Date.UTC(y,mo-1,d)/864e5+719163,iso=`${y}-${String(mo).padStart(2,'0')}-${String(d).padStart(2,'0')}`;
 const Q=await load('quran'),H=(await hadith()).filter(h=>h.text.length<=1200),a=Q[await pick(o,Q.length,'ayah')],h=H[await pick(o,H.length,'hadith')];
 return{label:`Today · ${DN[new Date(Date.UTC(y,mo-1,d)).getUTCDay()]}, ${d} ${MN[mo-1]} ${y}`,prompt:PROMPTS[Number(BigInt('0x'+await sha('prompt:'+iso))%12n)],ayah:await resolve(`quran:${a.surah}:${a.ayah}`),hadith:await resolve(h.id)}}
// ---------------------------------------------------------------- Stories
async function story(id,r){const st=(await load('stories')).find(x=>x.id==id);if(!st)throw new Error('No such story.');
 const passages=[];for(const p of st.passages){const m=/^(\d+):(\d+)(?:-(\d+))?$/.exec(p.quran),s=+m[1],a=+m[2],b=+(m[3]||a);
  passages.push({title:p.title,quran:p.quran,verses:(await surah(s)).verses.slice(a-1,b).map(v=>({a:v[0],ar:v[1],en:v[2],audio:audio(r,s,v[0])}))})}
 return{id:st.id,group:st.group,title:st.title,summary:st.summary,themes:st.themes||[],passages,hadith:(await Promise.all(st.hadith.map(resolve))).filter(Boolean)}}
// ---------------------------------------------------------------- Quiz (generated from the verified data, as on the server)
const short=(t,l=320)=>{t=t.split(/\s+/).join(' ');return t.length<=l?t:t.slice(0,l).replace(/\s+\S*$/,'')+'…'};
const mk=(cat,kind,prompt,correct,wrong,expl,body='',arabic='')=>{wrong=[...new Set(wrong)].filter(w=>w!=correct);if(wrong.length<3||!correct)return null;const ch=shuf([...samp(wrong,3),correct]);return{kind,category:cat,prompt,body,arabic,choices:ch,answer:ch.indexOf(correct),explanation:expl}};
const rng=(a,b)=>Array.from({length:b-a},(_,i)=>a+i);
async function quiz(category,n){const S=(await quran()).surahs,Q=await load('quran'),H=await hadith(),B=await load('basics'),V=await load('vocabulary'),BU=H.filter(h=>h.collection=='Sahih al-Bukhari');
 const NAR=/^Narrated\s+([^:]{2,60}):\s*([\s\S]*)$/,DIR=/^(The Prophet|Allah.s (Messenger|Apostle)|I (heard|saw)\b)/,PRE=/^Narrated\s+[^:]{2,60}:\s*/,OTHER=["Sunan Abi Dawud","Jami` at-Tirmidhi","Sunan an-Nasa'i","Sunan Ibn Majah","Muwatta Malik"];
 const nar=BU.map(h=>{const m=NAR.exec(h.text);return m&&DIR.test(m[2].trim())?{h,who:m[1].replace(/`/g,'').replace(/’/g,"'").split(/\s+/).join(' '),body:m[2].trim()}:null}).filter(Boolean);
 const books=BU.filter(h=>h.book&&!h.book.startsWith('('));
 const G={quran:[[()=>{const v=R(Q),s=S[v.surah-1];return mk('quran','surah_of_verse','Which surah is this verse from?',s.name,samp(S.filter(x=>x.name!=s.name).map(x=>x.name),8),`This is Quran ${v.surah}:${v.ayah}, from Surah ${s.name} (${s.meaning}).`,short(v.translation),v.arabic)},4],
  [()=>{const s=R(S);return mk('quran','surah_meaning',`What does the name of Surah ${s.name} mean?`,s.meaning,samp(S.filter(x=>x.meaning.toLowerCase()!=s.meaning.toLowerCase()).map(x=>x.meaning),8),`Surah ${s.name} is Surah ${s.n}, and its name means “${s.meaning}”.`)},2],
  [()=>{const s=R(S),n=s.verses.length;return mk('quran','verse_count',`How many verses does Surah ${s.name} have?`,String(n),rng(Math.max(1,n-4),n+6).filter(x=>x!=n).map(String),`Surah ${s.name} has ${n} verses.`)},2],
  [()=>{const s=R(S);if(Math.random()<.5)return mk('quran','surah_number',`Which surah is number ${s.n} in the Quran?`,s.name,samp(S.filter(x=>x.n!=s.n).map(x=>x.name),8),`Surah ${s.n} is ${s.name} (${s.meaning}).`);
   return mk('quran','surah_number',`What is the number of Surah ${s.name} in the Quran?`,String(s.n),rng(Math.max(1,s.n-6),Math.min(114,s.n+6)+1).filter(x=>x!=s.n).map(String),`Surah ${s.name} is number ${s.n}.`)},2]],
 hadith:[[()=>{if(new Set(nar.map(x=>x.who)).size<4)return null;const p=R(nar);return mk('hadith','narrator','Who narrated this hadith (as reported in Sahih al-Bukhari)?',p.who,nar.filter(x=>x.who!=p.who).map(x=>x.who),`Sahih al-Bukhari ${p.h.number}: narrated by ${p.who}.`,short(p.body))},3],
  [()=>{const h=R(H);return mk('hadith','source','Which collection contains this hadith?',h.collection,[h.collection=='Sahih al-Bukhari'?'Sahih Muslim':'Sahih al-Bukhari',...samp(OTHER,3)],`This is ${h.collection}, hadith ${h.number}.`,short(h.text.replace(PRE,'')))},3],
  [()=>{if(new Set(books.map(h=>h.book)).size<4)return null;const h=R(books);return mk('hadith','book','In which book of Sahih al-Bukhari does this hadith appear?',h.book,books.filter(x=>x.book!=h.book).map(x=>x.book),`Sahih al-Bukhari ${h.number} appears in the book “${h.book}”.`,short(h.text.replace(PRE,'')))},1]],
 basics:[[()=>{const b=R(B);return mk('basics','basic',b.q,b.correct,b.wrong,b.explain)},4],
  [()=>{const v=R(V),o=V.filter(x=>x.term!=v.term);return Math.random()<.5?mk('basics','vocab',`What does “${v.term}” mean?`,v.meaning,samp(o,8).map(x=>x.meaning),`${v.term}: ${v.meaning}.`):mk('basics','vocab',`Which term means “${v.meaning}”?`,v.term,samp(o,8).map(x=>x.term),`${v.term}: ${v.meaning}.`)},3]]};
 const cats=G[category]?[category]:shuf(Object.keys(G)),out=[],seen=new Set();
 for(let t=0;out.length<n&&t<n*40;t++){const l=G[cats[out.length%cats.length]],w=l.reduce((a,x)=>a+x[1],0);let r=Math.random()*w,f=l[0][0];for(const x of l){if((r-=x[1])<0){f=x[0];break}}
  const q=f();if(!q)continue;const k=JSON.stringify([q.prompt,q.body,q.choices[q.answer]]);if(seen.has(k))continue;seen.add(k);out.push(q)}
 return out}
// ---------------------------------------------------------------- Chat: search the verified data, then ask Gemini to explain ONLY what was found
const CRISIS="I'm really sorry you're in this much pain. You deserve immediate, real-person support: please contact your local emergency number or a crisis line right now, or reach out to someone you trust and ask them to stay with you. If you'd like, I can also share verses and hadith about hope and mercy once you're safe, but your safety comes first.";
const NOEV="I couldn't find reliable supporting evidence for this in my verified collection, so I won't guess or invent a reference. You could rephrase the question, or ask a qualified scholar.";
const ABOUT="I'm DeenGuide, a study assistant for the Quran and Sunnah. I can find verses and hadith from my verified collection on a topic, help when you describe how you're feeling, and explain them with the sources shown. Try: “What does the Quran say about patience?” I don't give fatwas, so for rulings please ask a qualified scholar.";
const CRISIS_BN="আপনি এত কষ্টে আছেন জেনে আমি সত্যিই দুঃখিত। এখনই সরাসরি কারও সাহায্য পাওয়া আপনার প্রয়োজন: অনুগ্রহ করে আপনার দেশের জরুরি নম্বরে বা কোনো হেল্পলাইনে এখনই যোগাযোগ করুন, অথবা বিশ্বস্ত কাউকে বলুন যেন তিনি আপনার পাশে থাকেন। আপনার নিরাপত্তাই সবার আগে।";
const NOEV_BN="আমার যাচাইকৃত সংগ্রহে এ বিষয়ে নির্ভরযোগ্য প্রমাণ খুঁজে পাইনি, তাই আন্দাজে কিছু বলব না বা কোনো সূত্র বানাব না। প্রশ্নটি অন্যভাবে করে দেখতে পারেন, অথবা একজন যোগ্য আলেমকে জিজ্ঞাসা করতে পারেন।";
const ABOUT_BN="আমি DeenGuide, কুরআন ও সুন্নাহ অধ্যয়নের একটি সহায়ক। আমি আমার যাচাইকৃত সংগ্রহ থেকে বিষয়ভিত্তিক আয়াত ও হাদীস খুঁজে দিই এবং সূত্রসহ ব্যাখ্যা করি। আমি ফতোয়া দিই না; মাসআলার জন্য যোগ্য আলেমকে জিজ্ঞাসা করুন।";
const SCHOLAR_BN='এটি কোনো ফতোয়া বা শরয়ী রায় নয়। আপনার নির্দিষ্ট পরিস্থিতির সিদ্ধান্তের জন্য অনুগ্রহ করে একজন যোগ্য আলেমের পরামর্শ নিন।';
const BAD_BN='ব্যাখ্যাটি যাচাই করা যায়নি। মূল সূত্রগুলো নিচে দেওয়া হলো।';
const GEN_BN="\n6. Write the explanation in Bangla (বাংলা), in simple and respectful language. Do not translate, rewrite or quote the Arabic or the evidence text; the app shows those separately.";
const SCHOLAR='This is not a fatwa or religious ruling. For a ruling on your specific situation, please consult a qualified scholar.';
const SMALL=[[/^(আস\u09CD?সালামু|সালাম)/,"ওয়ালাইকুমুস সালাম ওয়া রাহমাতুল্লাহ! 😊 আমি আপনাকে কীভাবে সাহায্য করতে পারি? কুরআন বা সুন্নাহর কোনো বিষয়ে জিজ্ঞাসা করুন, অথবা আপনার মনের কথা বলুন।"],[/^(assalam|as-salam|salam)/i,"Wa alaikum assalam wa rahmatullah! 😊 How can I help you today? You can ask about a topic in the Quran or Sunnah, or tell me how you're feeling."],[/^(hi|hello|hey)\b/i,"Hello! 😊 I'm DeenGuide. Ask me about a topic in the Quran or Sunnah, or tell me what's on your mind, and I'll look for relevant verses and hadith."],[/^(thanks|thank you|jazak)/i,"You're most welcome! 😊 Feel free to ask another question anytime."]];
const RULING=[/হালাল/,/হারাম/,/ফতোয়া|ফতওয়া/,/জায়েজ|জায়েয/,/\bfatwa\b/,/\bhalal\b/,/\bharam\b/,/\bpermissible\b/,/\bis it (allowed|a sin)\b/,/\bruling\b/,/\bjaiz\b/],CRISIS_RE=[/আত্মহত্যা/,/মরে যেতে চাই/,/বাঁচতে চাই না/,/নিজেকে শেষ করে/,/\bsuicid/,/\bkill myself\b/,/\bend my life\b/,/\bwant to die\b/,/\bself[- ]harm\b/];
const PLAN="You prepare a search for an Islamic knowledge assistant. Return JSON: {\"category\":..., \"standalone\":..., \"queries\":[...]}. category is one of quran, hadith, emotional_support (user describes feelings or a situation), general_knowledge, religious_ruling (asks if something is halal/haram/permissible or wants a fatwa), chitchat (ONLY greetings, thanks, small talk or questions about the assistant; any factual question, even off-topic, is NOT chitchat). standalone: the latest message rewritten as a standalone English question using the conversation. queries: 4 short, diverse English search queries (different wording AND related concepts, e.g. for anxiety: worry, fear, trust in Allah, relief) to find Quran verses and hadith.";
const GEN="You are DeenGuide, a careful assistant for Quran and Sunnah knowledge. Return JSON: {\"explanation\":..., \"used_evidence_ids\":[...]}.\nRULES:\n1. Use ONLY the evidence provided. Never add verses, hadith, numbers, or scholarly opinions that are not in the evidence.\n2. List the IDs of evidence you rely on in used_evidence_ids. Do not copy verse or hadith text into the explanation; the app displays it separately.\n3. Question category is: {category}.\n   - emotional_support: be warm and supportive, do not claim religious authority.\n   - religious_ruling: do NOT issue a ruling. Explain what the evidence says and state that a qualified scholar should be consulted.\n4. Keep the explanation under 180 words. Express uncertainty honestly.\n5. Do NOT write verse numbers, hadith numbers, surah names or collection names in the explanation; the app shows every reference separately. Say 'the verse above' or 'the hadith above' instead. Only restate or gently reflect on what the evidence says.";
// One retry budget covers both planning and explanation for a single message.
const GB='https://generativelanguage.googleapis.com/v1beta/';
const RETRY_MS=[2000,4000,8000];
const preferred=CFG.model||'gemini-3.5-flash';
let recentModel=null;
const online=()=>!!CFG.gemini && globalThis.navigator?.onLine!==false;
const routerEnabled=()=>!!CFG.openrouter&&CFG.fallbackProvider==='openrouter'&&window.DG_ROUTER_ENABLED!==false;
const routerModels=[CFG.fallbackModel||'openrouter/free',CFG.secondFallbackModel||'openai/gpt-4o-mini'];
const temporary=status=>[404,408,429,500,502,503,504].includes(status);
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));

async function requestJSON(path,options,timeout){
 const controller=new AbortController();
 const timer=setTimeout(()=>controller.abort(),timeout);
 try{
  const response=await fetch(GB+path,{...options,signal:controller.signal,
   headers:{'x-goog-api-key':CFG.gemini,'Content-Type':'application/json'}});
  if(!response.ok){
   const retry=response.headers?.get('Retry-After');
   const after=retry && !Number.isFinite(+retry)?Date.parse(retry)-Date.now():Number(retry)*1000;
   return {status:response.status,after:Number.isFinite(after)?after:0};
  }
  return {status:200,data:await response.json()};
 }catch(error){
  return {status:0,timedOut:controller.signal.aborted};
 }finally{clearTimeout(timer)}
}

// Use only stable Flash models advertised for this key. Skip the failed model.
async function alternative(model){
 const {data}=await requestJSON('models?pageSize=200',{},3500);
 if(!Array.isArray(data?.models))return null;
 return data.models.filter(m=>m?.supportedGenerationMethods?.includes('generateContent'))
  .map(m=>/^models\/(gemini-(\d+)(?:\.(\d+))?-flash(-lite)?)$/.exec(m.name))
  .filter(m=>m&&m[1]!==model)
  .sort((a,b)=>Number(b[2])-Number(a[2])||Number(b[3]||0)-Number(a[3]||0)||Number(!!a[4])-Number(!!b[4]))[0]?.[1]||null;
}

async function gem(system,user,turn){
 const body=JSON.stringify({systemInstruction:{parts:[{text:system}]},
  contents:[{role:'user',parts:[{text:user}]}],generationConfig:{responseMimeType:'application/json'}});
 while(online()){
  const remaining=turn.until-Date.now();
  if(remaining<1000)return null;
  const result=await requestJSON('models/'+encodeURIComponent(turn.model)+':generateContent',
   {method:'POST',body},Math.min(remaining,12000));
  // Never forward safety blocks, invalid credentials or malformed replies.
  turn.busy=result.timedOut||temporary(result.status);
  if(result.status===200){
   try{
    const parts=result.data.candidates[0].content.parts;
    const text=parts.map(p=>p.text||'').join('').trim().replace(/^```json\s*|```$/g,'');
    const obj=JSON.parse(text);
    if(!obj||typeof obj!=='object'||Array.isArray(obj))return null;
    if(turn.model!==preferred)recentModel={name:turn.model,until:Date.now()+300000};
    return obj;
   }catch{return null}
  }
  const status=result.status;
  if(!temporary(status)||turn.retries>=RETRY_MS.length||!online())return null;
  // With a backup, retry overloaded Gemini once. Don't wait out a quota
  // window or discover another Gemini model before trying the free router.
  if(turn.hasBackup&&(turn.retries>=1||status===404||status===429))return null;
  turn.progress('retry');
  // A missing model needs immediate replacement. For overload, retry the
  // primary once before searching for another model. Respect quota responses.
  if(!turn.hasBackup&&!turn.discovered && (status===404||([500,502,503,504].includes(status)&&turn.retries>=1))){
   turn.discovered=true;
   if(turn.until-Date.now()<4500)return null;
   const other=await alternative(turn.model);
   if(other)turn.model=other;
   else if(status===404)return null;
  }else if(status===404)return null;
  const delay=status===404?0:Math.max(RETRY_MS[turn.retries],result.after||0);
  turn.retries++;
  if(Date.now()+delay+1000>turn.until)return null;
  if(delay)await wait(delay);
 }
 return null;
}

// Direct, bounded fallback. Keep Google headers, conversation history and
// thread IDs out of this request. The caller supplies only the latest question
// and, for the explanation, the evidence retrieved on the phone.
async function openRouter(model,system,user,timeout){
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),timeout);
 try{
  const response=await fetch('https://openrouter.ai/api/v1/chat/completions',{
   method:'POST',signal:controller.signal,redirect:'error',credentials:'omit',referrerPolicy:'no-referrer',
   headers:{Authorization:'Bearer '+CFG.openrouter,'Content-Type':'application/json'},
   body:JSON.stringify({
    model,
    messages:[{role:'system',content:system},{role:'user',content:user}],
    temperature:0,max_tokens:system===PLAN?400:1000,response_format:{type:'json_object'}
   })
  });
  if(!response.ok)return {retry:temporary(response.status)&&response.headers?.get('X-Should-Retry')!=='false'};
  const data=await response.json();
  if(data.error)return {retry:temporary(Number(data.error.code))};
  const choice=data.choices?.[0];
  if(choice?.finish_reason!=='stop'||choice.message?.refusal)return {};
  const result=JSON.parse(choice.message.content);
  return result&&typeof result==='object'&&!Array.isArray(result)?{result}:{};
 }catch{return {retry:controller.signal.aborted}}
 finally{clearTimeout(timer)}
}

// IDs point into the bundled texts. Never generate a quotation or citation.
const SUPPORT=[
 [/\b(anxi\w*|worr\w*|panic\w*|overthink\w*|nervous|uneasy)\b|উদ্বিগ্ন|উদ্বেগ|দুশ্চিন্তা|অস্থির|চিন্তা হচ্ছে|টেনশন/,['13:28','hadith:sahih-al-bukhari:6369','2:186']],
 [/\b(overwhelm\w*|stress\w*|burn[ -]?out|burnt out|exhaust\w*|too much|under pressure)\b|মানসিক চাপ|চাপে আছি|ক্লান্ত|সামলাতে পারছি না/,['94:5','94:6','2:286']],
 [/\b(grie\w*|mourning|bereav\w*|passed away|lost a loved one)\b|শোক|মারা গেছ/,['2:156','12:86','hadith:sahih-muslim:918b']],
 [/\b(sad\w*|heartbr\w*|depress\w*|unhappy|crying|upset|sorrow\w*)\b|মন খারাপ|দুঃখ|বিষণ্ণ|কষ্ট পাচ্ছি/,['12:86','hadith:sahih-al-bukhari:5641','94:5']],
 [/\b(lonely|loneliness|alone|isolated|abandoned)\b|একাকী|একাকিত্ব|একা লাগ|নিঃসঙ্গ/,['2:186','2:152']],
 [/\b(guilt\w*|ashamed|regret\w*|sinned|repent\w*)\b|অপরাধবোধ|অনুতপ্ত|তওবা/,['39:53','3:135']],
 [/\b(hopeless\w*|despair\w*|lost hope|giving up|no hope)\b|হতাশ|নিরাশ/,['12:87','39:53']],
 [/\b(angry|anger|furious|rage)\b|রাগ|ক্রোধ/,['3:134','hadith:sahih-al-bukhari:6116']],
 [/\b(fear\w*|scared|afraid|frightened)\b|ভয়|ভয়|আতঙ্ক/,['20:46','3:173']],
 [/\b(grateful|gratitude|thankful)\b|কৃতজ্ঞ|শুকরিয়া/,['14:7','2:152']],
 [/\b(sick|illness|disease|unwell)\b|অসুস্থ|রোগে/,['26:80','21:83']],
 [/\b(betrayed|wronged|hurt me)\b|বিশ্বাসঘাতক|অবিচার/,['42:43','3:134']]
];
const TOPICS=[
 [/ধৈর্য|\bsabr\b/,'patience'],[/নামাজ|নামায|সালাত|\bsalah\b/,'prayer'],
 [/ক্ষমা/,'forgiveness'],[/রিজিক|রিযিক/,'provision'],[/দোয়া|দোয়া|\bdua\b/,'supplication'],
 [/রোজা|সিয়াম/,'fasting'],[/মা-বাবা|বাবা-মা|পিতা-মাতা/,'parents'],[/দান|যাকাত/,'charity'],
 [/তাওয়াক্কুল|ভরসা/,'rely trust'],[/দয়া|রহমত/,'mercy'],[/হেদায়েত/,'guidance']
];
const STOP=new Set(('the and for are was were with that this what does how you your about say tell quran hadith islam allah from have not but can his her him they them their there which when who why would could should into than then also any all some give show find please feeling feel today need want know verse verses surah ayah ayat says said prophet really very something hadiths explain meaning').split(' '));
function tokens(text){
 return (text.toLowerCase().match(/[a-z]+/g)||[]).filter(w=>w.length>2&&!STOP.has(w))
  .map(w=>w.replace(/^patient(s)?$/,'patience').replace(/^prayers$/,'prayer').slice(0,7));
}
let cachedIndex;
async function buildIndex(){
 const [book,reports]=await Promise.all([quran(),hadith()]);
 const docs=[],byId=new Map(),postings=new Map();
 let total=0;
 function add(doc,keywords){
  const words=tokens(keywords);
  doc.length=words.length;
  total+=words.length;
  docs.push(doc);
  byId.set(doc.id,doc);
  for(const word of words){
   if(!postings.has(word))postings.set(word,new Map());
   const list=postings.get(word);
   list.set(doc,(list.get(doc)||0)+1);
  }
 }
 for(const chapter of book.surahs){
  for(const [a,arabic,text] of chapter.verses){
   const ref=chapter.n+':'+a;
   add({id:'quran:'+ref,citation:'Quran '+ref+' ('+chapter.name+')',arabic,text,
    extra:'Translation: '+book.credits.translation},text+' '+chapter.name);
  }
 }
 for(const h of reports){
  add({id:h.id,citation:h.collection+' '+h.number,arabic:h.arabic||'',text:h.text,
   extra:h.grade?'Grade: '+h.grade:''},h.text+' '+(h.book||''));
 }
 return {byId,postings,N:docs.length,avg:total/docs.length};
}
async function index(){
 if(!cachedIndex)cachedIndex=buildIndex().catch(e=>{cachedIndex=null;throw e});
 return cachedIndex;
}
function directRefs(q){
 const digits=q.replace(/[০-৯]/g,c=>String(c.charCodeAt(0)-0x9e6)).replace(/[٠-٩]/g,c=>String(c.charCodeAt(0)-0x660));
 return Array.from(digits.matchAll(/\b(\d{1,3})\s*:\s*(\d{1,3})\b/g),m=>Number(m[1])+':'+Number(m[2]));
}
async function search(queries,pins,kind,limit=6){
 const {byId,postings,N,avg}=await index();
 const results=new Set();
 const allowed=d=>kind==='hadith'?d.id.startsWith('hadith:'):kind==='quran'?d.id.startsWith('quran:'):true;
 for(const id of pins){
  const doc=byId.get(id.includes('hadith:')?id:'quran:'+id);
  if(doc&&allowed(doc))results.add(doc);
 }
 const scores=new Map(),seen=new Set();
 for(const [i,query] of queries.entries()){
  for(const word of tokens(query)){
   const list=postings.get(word);
   if(!list||seen.has(word))continue;
   seen.add(word);
   const weight=(i===0?2:1)*Math.log(1+(N-list.size+0.5)/(list.size+0.5));
   for(const [doc,tf] of list){
    if(allowed(doc))scores.set(doc,(scores.get(doc)||0)+weight*tf*2.5/(tf+1.5*(0.25+0.75*doc.length/avg)));
   }
  }
 }
 for(const [doc] of [...scores].sort((a,b)=>b[1]-a[1])){
  if(results.size>=limit)break;
  results.add(doc);
 }
 return [...results].slice(0,limit);
}

function evidenceText(docs){
 return docs.map(d=>['**'+d.citation+'**',d.arabic&&'> '+d.arabic,'> '+d.text,
  d.extra&&'*'+d.extra+'*'].filter(Boolean).join('\n')).join('\n\n');
}
function checkedExplanation(answer,docs){
 if(typeof answer?.explanation!=='string'||!answer.explanation.trim()||
    !Array.isArray(answer.used_evidence_ids)||!answer.used_evidence_ids.length)return null;
 const ids=new Set(answer.used_evidence_ids.map(x=>String(x).toLowerCase()));
 const used=docs.filter(d=>ids.has(d.id.toLowerCase()));
 if(used.length!==ids.size||directRefs(answer.explanation).length)return null;
 return {text:answer.explanation.trim(),used};
}
const TH=Object.create(null);
async function chat(b,onProgress=()=>{}){
 const q=String(b.question||'').trim(), low=q.toLowerCase().normalize('NFC');
 const bn=b.lang==='bn'||/[\u0980-\u09FF]/.test(q);
 const hist=b.private?[]:(TH[b.thread_id]||(TH[b.thread_id]=[]));
 function done(text){
  if(!b.private){
   hist.push({q,a:text.slice(0,300)});
   if(hist.length>3)hist.shift();
  }
  return {text,suggestions:[],confidence:null};
 }
 if(CRISIS_RE.some(r=>r.test(low))||/\b(hurt myself|take my own life|don't want to live)\b|নিজেকে আঘাত|বেঁচে থাকতে চাই না/.test(low))
  return done(bn?CRISIS_BN+'\n\n'+CRISIS:CRISIS);
 let ruling=RULING.some(r=>r.test(low));
 const scholar=()=>ruling?'\n\n'+(bn?SCHOLAR_BN:SCHOLAR):'';
 const refs=directRefs(q);
 const emotions=SUPPORT.filter(([pattern])=>pattern.test(low)).slice(0,2);
 const topics=TOPICS.filter(([pattern])=>pattern.test(low)).map(([,words])=>words);
 const asksHadith=/\bhadiths?\b|হাদিস|হাদীস/.test(low);
 const asksQuran=/\b(qur['’]?an|ayah|verse|surah)\b|কুরআন|আয়াত/.test(low);
 const kind=refs.length?'quran':asksHadith!==asksQuran?(asksHadith?'hadith':'quran'):'all';
 const pins=refs.length?refs:emotions.flatMap(([,ids])=>ids);
 if(!ruling&&!pins.length&&!topics.length&&q.length<40){
  const small=SMALL.find(([r])=>r.test(q));
  if(small&&q.split(/\s+/).length<=2)return done(small[1]);
 }
 const noEvidence=()=>done((bn?NOEV_BN:NOEV)+scholar());
 let queries=[q,...topics], evidence=[];
 const heading=bn?'প্রাসঙ্গিক সূত্র':'Related sources';
 const intro=emotions.length&&!ruling&&!refs.length?
  (bn?'মনের কথা জানানোর জন্য ধন্যবাদ। এই সূত্রগুলো পড়ে দেখতে পারেন।':'Thank you for sharing how you feel. These passages may help.')+'\n\n':'';
 function localAnswer(note){
  const shown=evidence.slice(0,3);
  const trace=b.transparency?'\n\n'+(bn?'অ্যাপের ভেতরে অনুসন্ধান করা হয়েছে।':'Searched the Quran and hadith stored on this device.'):'';
  return intro+note+'\n\n### '+heading+'\n'+evidenceText(shown)+scholar()+trace;
 }
 const offline=()=>evidence.length?done(localAnswer(bn?
  'এখন ব্যাখ্যা দেওয়া যাচ্ছে না। সংরক্ষিত সূত্রগুলো দেখুন।':
  'An explanation is unavailable right now. Here are sources saved on your device.')):done((bn?
  'এখন ব্যাখ্যা পাওয়া যাচ্ছে না এবং সংরক্ষিত সূত্রে মিল পাইনি। ইংরেজি শব্দ বা সূরা ও আয়াত নম্বর (যেমন ১৩:২৮) লিখে দেখুন।':
  'I couldn’t get an explanation or find a local match. Try a keyword or a reference such as 13:28.')+scholar());
 try{
  evidence=await search(refs.length?[]:queries,pins,kind);
  if(refs.length){
   if(evidence.length!==new Set(refs).size)return noEvidence();
   if(!ruling&&!/\b(explain|why|meaning|reflect|interpret|context)\b|ব্যাখ্যা|অর্থ/.test(low))
    return done(evidenceText(evidence));
  }
  if(!online())return offline();
  const turn={
   hasBackup:routerEnabled(),route:0,
   model:!routerEnabled()&&recentModel?.until>Date.now()?recentModel.name:preferred,
   retries:0,discovered:false,until:Date.now()+35000,
   progress(){
    const message=bn?'ব্যাখ্যা পেতে আবার চেষ্টা করছি…':'Trying again to get an explanation…';
    onProgress(evidence.length?localAnswer(message):message);
   }
  };
  // A failed provider is skipped for the rest of this turn. Always start
  // the next question with Gemini. Only availability failures can escalate.
  async function generate(system,user,backupUser){
   if(!turn.route){
    const result=await gem(system,user,turn);
    if(result||!turn.busy||!turn.hasBackup)return result;
    turn.route=1;
    turn.routerUntil=Date.now()+35000;
   }
   while(turn.route<=routerModels.length&&online()&&routerEnabled()){
    const left=turn.routerUntil-Date.now();
    if(left<1000)return null;
    const model=routerModels[turn.route-1];
    const note=bn?'OpenRouter দিয়ে চেষ্টা করছি…':'Trying OpenRouter…';
    onProgress((evidence.length?localAnswer(note):note)+'\n\n'+model);
    const attempt=await openRouter(model,system,backupUser,Math.min(left,turn.route===1?10000:13000));
    if(!attempt.retry)return attempt.result||null;
    turn.route++;
   }
   return null;
  }
  if(pins.length&&evidence.length)onProgress(localAnswer(bn?'ব্যাখ্যা তৈরি হচ্ছে…':'Preparing an explanation…'));
  // A direct lookup or recognized feeling already has a local search plan.
  let category=emotions.length?'emotional_support':'quran',standalone=q;
  if(!pins.length){
   const conversation=hist.map(x=>'User: '+x.q+'\nAssistant: '+x.a).join('\n')||'(none)';
   const plan=await generate(PLAN,'Conversation:\n'+conversation+'\n\nLatest message: '+q,'Latest message: '+q);
   if(typeof plan?.category!=='string'||!Array.isArray(plan.queries))return offline();
   if(plan.category==='chitchat'&&!ruling)return done(bn?ABOUT_BN:ABOUT);
   ruling=ruling||plan.category==='religious_ruling';
   category=plan.category;
   if(typeof plan.standalone==='string'&&plan.standalone.trim())standalone=plan.standalone;
   queries=[...queries,standalone,...plan.queries.filter(x=>typeof x==='string').slice(0,4)];
   evidence=await search(queries,[],kind);
  }
  if(!evidence.length)return noEvidence();
  const prompt=GEN.replace('{category}',ruling?'religious_ruling':category)+(bn?GEN_BN:'');
  const context=evidence.map(d=>'['+d.id+'] '+d.citation+': '+d.text.slice(0,900)).join('\n\n');
  const evidencePrompt='\n\nEvidence:\n'+context;
  const answer=await generate(prompt,'Question: '+standalone+evidencePrompt,'Question: '+q+evidencePrompt);
  if(!answer)return offline();
  const checked=checkedExplanation(answer,evidence);
  if(!checked)return done(localAnswer(bn?BAD_BN:'I could not verify the explanation. Here are the original sources.'));
  let text=checked.text+'\n\n### '+(bn?'প্রমাণ':'Evidence')+'\n'+evidenceText(checked.used);
  text+='\n\n### '+(bn?'সূত্র':'Sources')+'\n'+checked.used.map(d=>'- '+d.citation).join('\n')+scholar();
  if(turn.route)text+='\n\n*'+(bn?'ব্যাখ্যা দিয়েছে OpenRouter':'Explanation via OpenRouter')+' · '+routerModels[turn.route-1]+'*';
  if(b.transparency)text+='\n\n### How this answer was found\n**Searches run:** '+queries.join(' · ')+
   '\n**Sources considered:** '+evidence.length+(turn.retries?'\n**Retries:** '+turn.retries:'');
  return done(text);
 }catch{
  if(evidence.length)return offline();
  return done((bn?'সূত্রগুলো লোড করা যাচ্ছে না। অ্যাপটি আবার খুলে চেষ্টা করুন।':
   'I couldn’t open the saved sources. Reopen DeenGuide and try again.')+scholar());
 }
}
// ---------------------------------------------------------------- router (same URLs as api.py)
window.DG_LOCAL=async(url,o)=>{const u=new URL(url,'http://x'),p=u.pathname,q=u.searchParams,rc=q.get('reciter')||'alafasy';let m;
 if(p=='/api/daily')return daily(q);
 if(p=='/api/surahs')return(await quran()).surahs.map(s=>({n:s.n,name:s.name,meaning:s.meaning}));
 if(m=p.match(/^\/api\/surah\/(\d+)$/)){const n=+m[1];if(n<1||n>114)throw new Error('No such surah.');const s=await surah(n);return{n,basmala:n==1||n==9?'':(await quran()).basmala,verses:s.verses.map(v=>({a:v[0],ar:v[1],en:v[2],audio:audio(rc,n,v[0])}))}}
 if(p=='/api/stories')return(await load('stories')).map(({id,group,title,summary,themes})=>({id,group,title,summary,themes:themes||[]}));
 if(m=p.match(/^\/api\/story\/(.+)$/))return story(decodeURIComponent(m[1]),rc);
 if(p=='/api/quiz')return quiz(q.get('category')||'mixed',Math.min(Math.max(+q.get('n')||10,1),15));
 if(p=='/api/chat')return chat(JSON.parse(o.body),o.onProgress);
 if(p=='/api/forget'){for(const k in TH)delete TH[k];return{ok:true}}
 throw new Error('Not found')};
})();
