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
const BAD_BN='ব্যাখ্যায় এমন একটি সূত্রের উল্লেখ আছে যা উপরের সূত্রগুলোর মধ্যে নেই। অনুগ্রহ করে উপরে দেওয়া সূত্রগুলোর উপর নির্ভর করুন।';
const GEN_BN="\n6. Write the explanation in Bangla (বাংলা), in simple and respectful language. Do not translate, rewrite or quote the Arabic or the evidence text; the app shows those separately.";
const SCHOLAR='This is not a fatwa or religious ruling. For a ruling on your specific situation, please consult a qualified scholar.';
const SMALL=[[/^(আস\u09CD?সালামু|সালাম)/,"ওয়ালাইকুমুস সালাম ওয়া রাহমাতুল্লাহ! 😊 আমি আপনাকে কীভাবে সাহায্য করতে পারি? কুরআন বা সুন্নাহর কোনো বিষয়ে জিজ্ঞাসা করুন, অথবা আপনার মনের কথা বলুন।"],[/^(assalam|as-salam|salam)/i,"Wa alaikum assalam wa rahmatullah! 😊 How can I help you today? You can ask about a topic in the Quran or Sunnah, or tell me how you're feeling."],[/^(hi|hello|hey)\b/i,"Hello! 😊 I'm DeenGuide. Ask me about a topic in the Quran or Sunnah, or tell me what's on your mind, and I'll look for relevant verses and hadith."],[/^(thanks|thank you|jazak)/i,"You're most welcome! 😊 Feel free to ask another question anytime."]];
const RULING=[/হালাল/,/হারাম/,/ফতোয়া|ফতওয়া/,/জায়েজ|জায়েয/,/\bfatwa\b/,/\bhalal\b/,/\bharam\b/,/\bpermissible\b/,/\bis it (allowed|a sin)\b/,/\bruling\b/,/\bjaiz\b/],CRISIS_RE=[/আত্মহত্যা/,/মরে যেতে চাই/,/বাঁচতে চাই না/,/নিজেকে শেষ করে/,/\bsuicid/,/\bkill myself\b/,/\bend my life\b/,/\bwant to die\b/,/\bself[- ]harm\b/];
const PLAN="You prepare a search for an Islamic knowledge assistant. Return JSON: {\"category\":..., \"standalone\":..., \"queries\":[...]}. category is one of quran, hadith, emotional_support (user describes feelings or a situation), general_knowledge, religious_ruling (asks if something is halal/haram/permissible or wants a fatwa), chitchat (ONLY greetings, thanks, small talk or questions about the assistant; any factual question, even off-topic, is NOT chitchat). standalone: the latest message rewritten as a standalone English question using the conversation. queries: 4 short, diverse English search queries (different wording AND related concepts, e.g. for anxiety: worry, fear, trust in Allah, relief) to find Quran verses and hadith.";
const GEN="You are DeenGuide, a careful assistant for Quran and Sunnah knowledge. Return JSON: {\"explanation\":..., \"used_evidence_ids\":[...]}.\nRULES:\n1. Use ONLY the evidence provided. Never add verses, hadith, numbers, or scholarly opinions that are not in the evidence.\n2. List the IDs of evidence you rely on in used_evidence_ids. Do not copy verse or hadith text into the explanation; the app displays it separately.\n3. Question category is: {category}.\n   - emotional_support: be warm and supportive, do not claim religious authority.\n   - religious_ruling: do NOT issue a ruling. Explain what the evidence says and state that a qualified scholar should be consulted.\n4. Keep the explanation under 180 words. Express uncertainty honestly.\n5. Do NOT write verse numbers, hadith numbers, surah names or collection names in the explanation; the app shows every reference separately. Say 'the verse above' or 'the hadith above' instead. Only restate or gently reflect on what the evidence says.";
const GB='https://generativelanguage.googleapis.com/v1beta/',MK='dg_model:'+(CFG.model||'');
let MODEL=(()=>{try{return localStorage.getItem(MK)}catch{return null}})()||CFG.model||'gemini-3.5-flash-lite';
const gcall=(system,user)=>fetch(`${GB}models/${MODEL}:generateContent`,{method:'POST',headers:{'Content-Type':'application/json','x-goog-api-key':CFG.gemini},
 body:JSON.stringify({systemInstruction:{parts:[{text:system}]},contents:[{role:'user',parts:[{text:user}]}],generationConfig:{responseMimeType:'application/json'}})});
// If Google says the model does not exist for this key (models get retired), pick the newest stable Flash model the key can use.
async function findModel(){const r=await fetch(GB+'models?pageSize=200',{headers:{'x-goog-api-key':CFG.gemini}});if(!r.ok)return null;
 const c=((await r.json()).models||[]).filter(m=>(m.supportedGenerationMethods||[]).includes('generateContent')).map(m=>{const x=/^models\/gemini-(\d+(?:\.\d+)?)-flash(-lite)?$/.exec(m.name);return x&&{n:m.name.slice(7),s:parseFloat(x[1])*10+(x[2]?0:1)}}).filter(Boolean).sort((a,b)=>b.s-a.s);return c[0]&&c[0].n}
async function gem(system,user){if(!CFG.gemini)throw new Error('Chat is not set up in this build of the app.');
 let r=await gcall(system,user);
 if(r.status==404){const m=await findModel();if(m&&m!=MODEL){MODEL=m;try{localStorage.setItem(MK,m)}catch{}r=await gcall(system,user)}}
 if(!r.ok){let msg='';try{msg=(await r.json()).error?.message||''}catch{}throw new Error(r.status==429?'The assistant is busy. Please try again in a minute.':`The assistant is unavailable right now (error ${r.status}${msg?': '+msg.slice(0,140):''}).`)}
 const d=await r.json(),t=(d.candidates?.[0]?.content?.parts||[]).map(p=>p.text||'').join('');try{return JSON.parse(t.replace(/^```json|```$/g,'').trim())}catch{throw new Error('The assistant sent an unreadable reply. Please try again.')}}
const STOP=new Set('the and for are was were with that this what does how you your about say tell quran hadith islam allah from have not but can his her him they them their there which when who why would could should into than then also any all'.split(' '));
const tok=s=>(s.toLowerCase().match(/[a-z]+/g)||[]).filter(w=>w.length>2&&!STOP.has(w)).map(w=>w.slice(0,6));
let IDX;async function index(){if(IDX)return IDX;const Q=await load('quran'),H=await hadith();
 const docs=[...Q.map(v=>({id:`quran:${v.surah}:${v.ayah}`,citation:`Quran ${v.surah}:${v.ayah} (${v.surah_name})`,arabic:v.arabic,text:v.translation,extra:v.translation_source?'Translation: '+v.translation_source:'',kw:v.translation+' '+v.surah_name})),
  ...H.map(h=>({id:h.id,citation:`${h.collection} ${h.number}`,arabic:h.arabic||'',text:h.text,extra:h.grade?'Grade: '+h.grade:'',kw:h.text+' '+(h.book||'')}))];
 const df={};docs.forEach(d=>{d.t=tok(d.kw);new Set(d.t).forEach(w=>df[w]=(df[w]||0)+1)});return IDX={docs,df,N:docs.length,avg:docs.reduce((a,d)=>a+d.t.length,0)/docs.length}}
async function search(qs,k=6){const{docs,df,N,avg}=await index(),qt=[...new Set(qs.flatMap(tok))];
 return docs.map(d=>{const tf={};d.t.forEach(w=>tf[w]=(tf[w]||0)+1);let s=0;for(const w of qt)if(tf[w])s+=Math.log(1+(N-df[w]+.5)/(df[w]+.5))*tf[w]*2.5/(tf[w]+1.5*(.25+.75*d.t.length/avg));return[s,d]}).filter(x=>x[0]>0).sort((a,b)=>b[0]-a[0]).slice(0,k).map(x=>x[1])}
const TH={};
async function chat(b){const q=String(b.question||'').trim(),pv=!!b.private,hist=pv?[]:(TH[b.thread_id]=TH[b.thread_id]||[]),low=q.toLowerCase(),bn=b.lang=='bn'||/[\u0980-\u09FF]/.test(q),done=t=>{if(!pv)hist.push({q,a:t});return{text:t,suggestions:[],confidence:null}};
 if(CRISIS_RE.some(r=>r.test(low)))return done(bn?CRISIS_BN+'\n\n'+CRISIS:CRISIS);
 if(q.length<40){const s=SMALL.find(x=>x[0].test(q));if(s)return done(s[1])}
 const plan=await gem(PLAN,`Conversation:\n${hist.slice(-3).map(x=>`User: ${x.q}\nAssistant: ${x.a.slice(0,300)}`).join('\n')||'(none)'}\n\nLatest message: ${q}`);
 if(plan.category=='chitchat')return done(bn?ABOUT_BN:ABOUT);
 const sq=plan.standalone||q,qs=[sq,...(plan.queries||[])],ev=await search(qs);if(!ev.length)return done(bn?NOEV_BN:NOEV);
 const cat=RULING.some(r=>r.test(low))?'religious_ruling':plan.category;
 const g=await gem(GEN.replace('{category}',cat)+(bn?GEN_BN:''),`Question: ${sq}\n\nEvidence:\n${ev.map(e=>`[${e.id}] ${e.citation}: ${e.text.slice(0,900)}`).join('\n\n')}`);
 const ids=(g.used_evidence_ids||[]).map(x=>String(x).toLowerCase()),used=ev.filter(e=>ids.some(r=>r==e.id.toLowerCase()||e.id.toLowerCase().endsWith(':'+r))),shown=used.length?used:ev.slice(0,3);
 const bad=(String(g.explanation).match(/\b\d{1,3}:\d{1,3}\b/g)||[]).filter(r=>!shown.some(e=>e.id=='quran:'+r));
 let t=String(g.explanation).trim()+'\n\n### '+(bn?'প্রমাণ':'Evidence')+'\n'+shown.map(e=>[`**${e.citation}**`,e.arabic&&'> '+e.arabic,'> '+e.text,e.extra&&'*'+e.extra+'*'].filter(Boolean).join('\n')).join('\n\n')+'\n\n### '+(bn?'সূত্র':'Sources')+'\n'+shown.map(e=>'- '+e.citation).join('\n');
 if(cat=='religious_ruling')t+='\n\n⚠️ '+(bn?SCHOLAR_BN:SCHOLAR);if(bad.length)t+='\n\n⚠️ '+(bn?BAD_BN:'The explanation mentions a reference that is not among the sources above. Please rely on the sources shown.');
 if(b.transparency)t+=`\n\n### How this answer was found\n**Searches run:** ${qs.map(x=>'“'+x+'”').join(' · ')}\n**Candidates examined:** ${ev.length} (keyword search over the verified collection)`;
 return done(t)}
// ---------------------------------------------------------------- router (same URLs as api.py)
window.DG_LOCAL=async(url,o)=>{const u=new URL(url,'http://x'),p=u.pathname,q=u.searchParams,rc=q.get('reciter')||'alafasy';let m;
 if(p=='/api/daily')return daily(q);
 if(p=='/api/surahs')return(await quran()).surahs.map(s=>({n:s.n,name:s.name,meaning:s.meaning}));
 if(m=p.match(/^\/api\/surah\/(\d+)$/)){const n=+m[1];if(n<1||n>114)throw new Error('No such surah.');const s=await surah(n);return{n,basmala:n==1||n==9?'':(await quran()).basmala,verses:s.verses.map(v=>({a:v[0],ar:v[1],en:v[2],audio:audio(rc,n,v[0])}))}}
 if(p=='/api/stories')return(await load('stories')).map(({id,group,title,summary,themes})=>({id,group,title,summary,themes:themes||[]}));
 if(m=p.match(/^\/api\/story\/(.+)$/))return story(decodeURIComponent(m[1]),rc);
 if(p=='/api/quiz')return quiz(q.get('category')||'mixed',Math.min(Math.max(+q.get('n')||10,1),15));
 if(p=='/api/chat')return chat(JSON.parse(o.body));
 if(p=='/api/forget'){for(const k in TH)delete TH[k];return{ok:true}}
 throw new Error('Not found')};
})();
