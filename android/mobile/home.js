'use strict';
// Personal choices stay on this device. Dates follow the selected prayer location.
const homeBlocks = {reading:'Reading goal', journey:'My Islamic Journey', tools:'Worship tools', routines:'Daily routines', more:'Daily overview'};
const homeOrder = () => get('homeOrder',Object.keys(homeBlocks)).filter(k=>Object.prototype.hasOwnProperty.call(homeBlocks,k));
const homeHidden = () => get('homeHidden',[]);
const goals = {
  prayer:['Pray regularly','worship','times','duas','evening'],
  quran:['Understand the Quran','book-open','read','reflect','review'],
  hifz:['Memorize short surahs','layers','review','read','sleep'],
  faith:['Strengthen my faith','heart','duas','reflect','evening'],
  learn:['Learn about Islam','lightbulb','stories','quiz','read']
};
const focusLabels = {
  times:['Review today’s prayer times','clock'], duas:['Read a Quranic dua','heart'],
  evening:['Practice evening adhkar','moon'], read:['Read with translation','book-open'],
  reflect:['Reflect on today’s verse','sun'], review:['Practice from memory','layers'],
  sleep:['Read before sleep','moon-star'], stories:['Read a story','library-big'], quiz:['Practice quiz','trophy']
};
const journey = ()=>get('journey',null);
function planForToday() {
  const p=journey();
  if(!p)return [];
  const d=prayerDay(), index=Math.floor(Date.UTC(d.getFullYear(),d.getMonth(),d.getDate())/86400000);
  const verse=['112:1','113:1','114:1','103:1','108:1','110:1','97:1'][index%7];
  return goals[p.goal].slice(2,2+p.minutes/5).map(task=>{
    const key=task==='review'?task+verse:task;
    return {task,key,verse,done:getDay('steps').includes(key)};
  });
}
function homeJourney(){
  const p=journey(), tasks=planForToday(), done=tasks.filter(t=>t.done).length;
  const subtitle=p? (done===tasks.length?'Today’s plan complete':goals[p.goal][0]):'Choose a goal and a daily routine';
  return b('go journey',`<span class="cap">My Islamic Journey</span><strong>${subtitle}</strong><span class="journeyLink">${p?done+' / '+tasks.length+' '+ui('steps'):ui('Get started')} ${ic('arrow-right')}</span>`,'banner journeyCard');
}
function homeReading(){
  const count=getDay('reads').length, goal=get('goal',20);
  return b('read '+lr.s+':'+lr.a,`<span class="readRing" style="--angle:${Math.min(360,360*count/goal)}deg">${ic('book-open')}</span>
   <span class="grow"><strong>${get('lr',null)?'Continue reading':'Start reading'}</strong><small>${surahName(lr.s)} · ${ui('Verse')} ${lr.a}</small></span>
   <span class="readStat"><b>${count}/${goal}</b><small>verses today</small></span>${ic('chevron-right')}`,'dashRead');
}
function nextSalah(){
  for(let n=0;n<=1;n++){
    const times=timetable(prayerDay(n)), i=times.findIndex(t=>t>Date.now());
    if(i>=0)return {label:prayerNames[i],stamp:times[i]};
  }
  return {label:'Prayer times',stamp:NaN};
}
function prayerHeading(){
  const {label,stamp}=nextSalah();
  const minutes=Math.max(1,Math.ceil((stamp-Date.now())/60000));
  const left=bangla()? (minutes>=60?Math.floor(minutes/60)+' ঘণ্টা ':'')+minutes%60+' মিনিট বাকি':
    'In '+(minutes>=60?Math.floor(minutes/60)+'h ':'')+minutes%60+'m';
  return `<span class="cap">Next prayer</span><strong>${ui(label)} <span>${clock(stamp)}</span></strong>
   <span class="countdown">${ic('clock')}${Number.isFinite(stamp)?left:'—'}</span>`;
}
function dashboard(){
  const name=get('name','Guest'), logs=getDay('salah'), times=timetable(prayerDay());
  const blocks={
    reading:homeReading, journey:homeJourney,
    tools:()=>'<h2>Worship tools</h2><div class="grid">'+toolsGrid.map(x=>b('go '+x.toLowerCase(),`<img alt="" src="art/${x==="Khatam"?"book":x.toLowerCase()}.webp">${x}`,'tile')).join('')+'</div>',
    routines:()=>'<h2>Daily routines</h2>'+b('go evening','<h2>Evening adhkar</h2>'+marks('evening').length+' of '+routines.evening[1].length+' completed','banner routine sunset')+b('go sleep','<h2>Before sleep</h2>6 recitations','banner routine'),
    more:()=>'<h2>Today</h2>'+list(row('go today','house','Daily overview'),row('go feel','heart','How are you feeling?'),row('go times','bell','Prayer times',esc(locationPref.city)))
  };
  return `<header class="dashBar"><div class="grow"><div class="cap">${prayerDay().toLocaleDateString(bangla()?'bn-BD':'en-GB',{weekday:'long',day:'numeric',month:'short'})}</div>
  <h1>${ui('Assalamu Alaikum')}${name==='Guest'?'':', <span translate="no">'+esc(name.split(' ')[0])+'</span>'}</h1></div>
  ${icon('go calendar','calendar','Calendar')}${icon('editHome','settings','Customize home')}</header>
  <section class="banner hero dashPrayer">
   <div class="between"><button data-act="go times" id="nextSalah">${prayerHeading()}</button>
   ${b('place',ic('map-pin')+esc(locationPref.city),'placeChip')}</div>
   <div class="prayer">${prayerNames.map((n,i)=>b('log '+n,`<span class="dot ${logs.includes(n)?'done':''}">${logs.includes(n)?ic('check'):''}</span>${n}<small>${clock(times[i]).replace(/ (AM|PM)$/,'')}</small>`,'',ui(n)+' · '+ui(logs.includes(n)?'Logged':'Not logged'))).join('')}</div>
  </section>`+homeOrder().filter(k=>!homeHidden().includes(k)).map(k=>blocks[k]()).join('');
}
views.worship=dashboard;
act.editHome=()=>modal('Customize home',
  '<p class="sub">Show or hide sections. Use the arrows to reorder them.</p>'+
  homeOrder().map((k,i,arr)=>`<div class="between arrange">${b('homeShow '+k,sw(!homeHidden().includes(k))+'<span>'+homeBlocks[k]+'</span>','grow flex')}
  ${i?icon('moveHome '+i+' -1','arrow-left','Move up','upArrow'):''}${i<arr.length-1?icon('moveHome '+i+' 1','arrow-right','Move down','upArrow'):''}</div>`).join('')+
  '<div class="stack">'+btn('homeDone','Done','check')+btn('homeReset','Restore default order',null,'ghost')+'</div>');
act.homeShow=k=>{
  const hidden=new Set(homeHidden());
  if(hidden.has(k))hidden.delete(k);else hidden.add(k);
  put('homeHidden',[...hidden]);refresh();act.editHome();
};
act.moveHome=(i,d)=>{
  const arr=homeOrder(),j=+i+ +d;
  [arr[i],arr[j]]=[arr[j],arr[i]];
  put('homeOrder',arr);refresh();act.editHome();
};
act.homeDone=closeSheet;
act.homeReset=()=>{put('homeHidden',[]);put('homeOrder',Object.keys(homeBlocks));refresh()};
function planEditor(){
  const p=journey()||{goal:'quran',minutes:10};
  return `<div class="banner journeyCard"><span class="cap">A daily practice</span><strong>Start with five minutes</strong></div>
  <h2>What would you like to focus on?</h2><div class="list">${Object.entries(goals).map(([k,[label,symbol]])=>
    `<label class="row goalOption">${ic(symbol)}<span class="grow">${label}</span><input type="radio" name="path" value="${k}" ${p.goal===k?'checked':''}></label>`).join('')}</div>
  <h2>Time each day</h2><div class="timeChoices">${[5,10,15].map(n=>`<label><input type="radio" name="duration" value="${n}" ${p.minutes===n?'checked':''}><span>${n} ${ui('min')}</span></label>`).join('')}</div>
  <p class="sub">Each step takes about five minutes. You can change your plan anytime.</p>
  ${btn('saveJourney',journey()?'Save plan':'Start my journey','arrow-right')}`;
}
views.journey=()=>{
  if(!journey())return titlebar('My Islamic Journey')+planEditor();
  const p=journey(), tasks=planForToday(), count=tasks.filter(t=>t.done).length;
  const week=Array.from({length:7},(_,i)=>prayerDay(i-6));
  return titlebar('My Islamic Journey',true,icon('editPlan','pencil-line','Edit plan'))+
    `<section class="banner journeyCard"><span class="cap">${p.minutes} ${ui('min per day')}</span><strong>${goals[p.goal][0]}</strong>
    <span>${count===tasks.length?ui('Today’s plan complete'):count+' / '+tasks.length+' '+ui('steps')}</span>
    <span class="track"><i style="width:${count/tasks.length*100}%"></i></span></section>
    <h2>Today’s practice</h2><div class="list">${tasks.map(({task,done,verse},i)=>{
      const [title,glyph]=focusLabels[task];
      return `<div class="row">${b('stepDone '+i,done?ic('check'):'','tick '+(done?'on':''),ui(done?'Undo':'Complete step')+' · '+ui(title))}
      ${b('stepOpen '+i,'<b>'+title+'</b><small>5 '+ui('min')+(task==='review'?' · '+surahName(split(verse)[0]):'')+'</small>','grow')}${ic(glyph)}</div>`;
    }).join('')}</div><p class="sub">Tap a task to open it. Check the circle when you finish.</p>
    <h2>Last seven days</h2><div class="week">${week.map(d=>`<div>${d.toLocaleDateString(bangla()?'bn-BD':'en-US',{weekday:'short'})}<b class="${get('steps'+dateKey(d),[]).length?'active':''}">${d.getDate()}</b></div>`).join('')}</div>
    ${btn('editPlan','Edit plan','pencil-line','ghost')}`;
};
act.editPlan=()=>modal('Edit plan',planEditor());
act.saveJourney=()=>{
  const goal=$('input[name=path]:checked').value, minutes=+$('input[name=duration]:checked').value;
  put('journey',{goal,minutes});refresh();
};
act.stepDone=i=>{
  const t=planForToday()[i], keys=new Set(getDay('steps'));
  if(t.done)keys.delete(t.key);else keys.add(t.key);
  setDay('steps',[...keys]);refresh();
};
act.stepOpen=i=>{
  const {task,verse}=planForToday()[i];
  if(task==='review')act.memory(verse);
  else if(task==='read')read(lr.s+':'+lr.a);
  else go(task==='reflect'?'today':task);
};
act.widgets=()=>modal('Home screen widgets',
  '<p>Choose a widget to add it to your Android home screen.</p>'+list(row('pin prayer','clock','Next prayer'),row('pin reading','book-open','Continue reading'))+
  '<p class="sub">You can also long-press your phone’s home screen, choose Widgets and find DeenGuide.</p>');
act.pin=kind=>{
  if(!APP?.pinWidget?.(kind))toast('Add DeenGuide from your phone’s Widgets menu.');
  closeSheet();
};
let widgetSignature='';
function pushWidgets(){
  if(!APP?.widgetData||!window.ready)return;
  const signature=JSON.stringify([day(),locationPref,lr,bangla(),new Date().getTimezoneOffset()]);
  if(signature===widgetSignature)return;
  const zone=locationPref.city in cities?'Asia/Dhaka':Intl.DateTimeFormat().resolvedOptions().timeZone;
  const times=Array.from({length:370},(_,i)=>timetable(prayerDay(i))).flat().map(t=>Number.isFinite(t)?t:0);
  APP.widgetData(JSON.stringify({bn:bangla(),times,zone,place:cityName(locationPref.city),surah:surahName(lr.s),ref:lr.s+':'+lr.a}));
  widgetSignature=signature;
}
function openWidget(kind){
  if(kind==='reading')read(lr.s+':'+lr.a);
  else if(kind==='prayer')go('times');
}
function homeTick(){
  if(!window.ready)return;
  const slot=$('#nextSalah');
  if(slot)slot.innerHTML=prayerHeading();
  pushWidgets();
}
setInterval(homeTick,30000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)homeTick()});


act.interface=()=>modal('App language',list(row('setInterface en','languages','<span translate="no">English</span>',bangla()?'':ic('check'),false),
  row('setInterface bn','languages','বাংলা',bangla()?ic('check'):'',false))+'<p class="sub">Chat language and Quran translation stay as selected.</p>');
act.setInterface=lang=>{
  put('interface',lang);
  document.documentElement.lang=lang;
  $('nav').setAttribute('aria-label',ui('Main'));
  refresh();
  if(!player.hidden){
    currentTrack='';
    APP?.audioSync?.();
  }
};
