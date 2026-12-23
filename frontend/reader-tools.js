// Reader preferences are independent of the chat language.
let readingLanguage=ls.get('dg_read_language',ls.get('dg_en',true)?'en':'none');
let banglaPromise, languageRevision=0;
const verseCards=()=>Array.from(document.querySelectorAll('#verses .v'));
async function applyLanguage(){
 const rev=++languageRevision;
 const bn=['bn','both'].includes(readingLanguage);
 const en=['en','both'].includes(readingLanguage);
 for(const button of document.querySelectorAll('[data-language]')){
  const selected=button.dataset.language===readingLanguage;
  button.classList.toggle('on',selected);
  button.setAttribute('aria-pressed',String(selected));
 }
 $('#bnInfo').hidden=!bn;
 $('#bnState').textContent='';
 for(const card of verseCards()){
  card.querySelector('.en').hidden=!en;
  card.querySelector('.bn').hidden=!bn;
 }
 if(!bn||!cur)return;
 $('#bnState').textContent='বাংলা অনুবাদ লোড হচ্ছে…';
 try{
  if(!banglaPromise)banglaPromise=fetch('bengali_zakaria.json').then(r=>{
   if(!r.ok)throw Error('Translation unavailable');
   return r.json();
  });
  const data=await banglaPromise;
  if(rev!==languageRevision)return;
  const rows=data[cur.n];
  verseCards().forEach((card,i)=>{
   const row=rows[i],box=card.querySelector('.bn');
   if(row.chapter!==cur.n||row.verse!==cur.verses[i].a)throw Error('Verse mismatch');
   if(box.childElementCount||box.textContent)return;
   box.textContent=row.text;
   if(row.footnotes){
    const notes=document.createElement('details');
    const title=document.createElement('summary');
    title.textContent='টীকা';
    notes.append(title,row.footnotes.replace(/<br\s*\/?>/gi,'\n').replace(/<[^>]+>/g,''));
    box.append(notes);
   }
  });
  $('#bnState').textContent='';
 }catch{
  if(rev!==languageRevision)return;
  banglaPromise=null;
  $('#bnState').innerHTML='Bangla translation could not load. <button class="chip">Retry</button>';
  $('#bnState button').onclick=applyLanguage;
 }
}
$('#languages').onclick=e=>{
 const b=e.target.closest('[data-language]');
 if(!b)return;
 readingLanguage=b.dataset.language;
 ls.set('dg_read_language',readingLanguage);
 applyLanguage();
};
applyLanguage();
const defaults={arSize:30,trSize:17,spacing:2.2};
const styleNames={arSize:'--arabic',trSize:'--translation',spacing:'--leading'};
function applySizes(values){
 for(const key of Object.keys(defaults)){
  const slider=$('#'+key);
  slider.value=values[key]??defaults[key];
  const value=slider.value+(key==='spacing'?'':'px');
  $('#'+key+'Out').textContent=value;
  $('#read').style.setProperty(styleNames[key],value);
 }
}
applySizes(ls.get('dg_sizes',defaults));
$('#appearance').oninput=()=>{
 const settings=Object.fromEntries(Object.keys(defaults).map(k=>[k,$('#'+k).value]));
 applySizes(settings);
 ls.set('dg_sizes',settings);
};
$('#resetSize').onclick=()=>{applySizes(defaults);ls.set('dg_sizes',defaults)};

let practicing=false;
const memorized=new Set(ls.get('dg_memorized',[]));
function updateProgress(){
 if(!cur)return;
 const n=cur.verses.filter(v=>memorized.has(cur.n+':'+v.a)).length;
 $('#progress').textContent=n+' of '+cur.verses.length+' memorized in this surah · Tap ▶ to repeat one ayah';
}
function mask(card,hidden){
 card.classList.toggle('masked',hidden);
 card.querySelector('[data-reveal]').textContent=hidden?'Reveal':'Hide';
}
function renderPractice(){
 $('#practiceBar').hidden=!practicing;
 $('#practice').setAttribute('aria-pressed',String(practicing));
 $('#practice').textContent=practicing?'Exit memorization':'Memorization';
 verseCards().forEach((card,i)=>{
  card.querySelector('.practice-controls').hidden=!practicing;
  mask(card,practicing);
  const known=memorized.has(cur.n+':'+cur.verses[i].a);
  const b=card.querySelector('[data-known]');
  b.textContent=known?'✓ Memorized':'Mark memorized';
  b.classList.toggle('on',known);
  b.setAttribute('aria-pressed',String(known));
  card.querySelector('.sm').setAttribute('aria-label',(practicing?'Repeat verse ':'Play from verse ')+cur.verses[i].a);
 });
 updateProgress();
}
$('#practice').onclick=$('#exitPractice').onclick=()=>{
 stopAudio();
 practicing=!practicing;
 renderPractice();
 if(practicing)$('#practiceBar').scrollIntoView({block:'start'});
};
$('#hideAll').onclick=()=>verseCards().forEach(c=>mask(c,true));
$('#revealAll').onclick=()=>verseCards().forEach(c=>mask(c,false));
$('#verses').addEventListener('click',e=>{
 const button=e.target.closest('[data-known],[data-reveal]');
 if(!button)return;
 const card=button.closest('.v');
 if(button.hasAttribute('data-reveal'))return mask(card,!card.classList.contains('masked'));
 const key=cur.n+':'+card.id.slice(1);
 const known=!memorized.has(key);
 if(known)memorized.add(key);else memorized.delete(key);
 ls.set('dg_memorized',Array.from(memorized));
 button.textContent=known?'✓ Memorized':'Mark memorized';
 button.classList.toggle('on',known);
 button.setAttribute('aria-pressed',String(known));
 updateProgress();
});
function pv(a){
 const chapter=cur;
 let repeats=Number($('#loops').value);
 function start(i){
  if(chapter!==cur||i>=chapter.verses.length)return stopAudio();
  const verse=chapter.verses[i];
  document.querySelectorAll('.v.hi').forEach(el=>el.classList.remove('hi'));
  const el=document.getElementById('v'+verse.a);
  el.classList.add('hi');
  if(T.dataset.page==='read')el.scrollIntoView({block:'center'});
  play(verse.audio,()=>{
   if(!practicing)return start(i+1);
   if(--repeats>0)start(i);else stopAudio();
  });
 }
 start(a-1);
}
