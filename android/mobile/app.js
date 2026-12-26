'use strict';
const main = $('#main'),
  sheet = $('#sheet'),
  get = (k, d) => ls.get('dg_' + k, d),
  put = (k, v) => ls.set('dg_' + k, v);
const esc = (t) =>
  String(t ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
const ic = (n) =>
  `<svg aria-hidden="true" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.65" stroke-linejoin="round" stroke-linecap="round" fill="none">${icons[n] || icons.info}</svg>`;
const b = (act, html, cls = '', label = '') =>
  `<button type="button" data-act="${esc(act)}" class="${cls}" ${label ? 'aria-label="' + esc(label) + '"' : ''}>${html}</button>`;
const icon = (a, n, t, c = '') => b(a, ic(n), 'icon ' + c, t || n),
  btn = (a, t, n, c = '') => b(a, (n ? ic(n) : '') + t, 'btn ' + c);
const row = (a, n, t, v = '', end = true) =>
  b(
    a,
    ic(n) + `<span class="grow">${t}</span><span class="sub">${v}</span>` + (end ? ic('chevron-right') : ''),
    'row',
  );
const list = (...x) => `<div class="list">${x.join('')}</div>`;
const sw = (on) => `<span class="switch ${on ? 'on' : ''}" role="switch" aria-checked="${!!on}"></span>`;
const tabs = (names, i, a) =>
  `<div class="tabs">${names.map((x, j) => b(a + ' ' + j, x, i == j ? 'on' : '')).join('')}</div>`;
const brand = `<div class="brand"><img src="art/logo.png" alt="">DeenGuide</div>`;
const titlebar = (title, back = true, right = '') =>
  `<header class="bar">${back ? icon('back', 'arrow-left', 'Back') : ''}<h1>${title}</h1>${right}</header>`;
const opt = (arr, v) =>
  arr
    .map(([k, title]) => `<option value="${esc(k)}" ${k == v ? 'selected' : ''}>${esc(title)}</option>`)
    .join('');
function modal(title, body) {
  sheet.innerHTML = `<div class="between"><h2>${title}</h2>${icon('close', 'x', 'Close')}</div><div class="sheetbody">${body}</div>`;
  if (!sheet.open) sheet.showModal();
}
function closeSheet() {
  if (sheet.open) sheet.close();
}
let timeout;
function toast(text) {
  let t = $('#toast');
  t.hidden = false;
  t.textContent = text;
  clearTimeout(timeout);
  timeout = setTimeout(() => (t.hidden = true), 3300);
}
const dateKey = (d = new Date()) => [d.getFullYear(), d.getMonth() + 1, d.getDate()].join('-');
const day = () => dateKey(prayerDay());
const getDay = (k, d = []) => get(k + day(), d),
  setDay = (k, val) => put(k + day(), val);
function theme() {
  const dark = get('theme', 'light') === 'dark';
  document.documentElement.classList.toggle('dark', dark);
  APP?.dark(dark);
}
theme();
let Q,
  H,
  Bn,
  pronunciation,
  basmala,
  stories,
  screen = 'worship',
  stack = [],
  pos = 0,
  revision = 0,
  chosen = 0;
let lr = get('lr', { s: 1, a: 1 }),
  s = lr.s,
  a = lr.a;
const views = {},
  act = {
    close: closeSheet,
    back: backDG,
    go,
    tab: (dest) => {
      stack = [];
      change(dest);
    },
    theme: () => {
      put('theme', get('theme', 'light') === 'dark' ? 'light' : 'dark');
      theme();
      refresh();
    },
  };
function go(dest) {
  if (dest !== screen && screen !== 'journal') stack.push([screen, main.scrollTop, s, a, chosen]);
  change(dest);
}
function change(dest, scroll = 0) {
  closeSheet();
  if (screen === 'qibla') APP?.compass(false);
  screen = dest;
  const rev = ++revision;
  const current =
    {
      chat: 1,
      quote: 1,
      feel: 1,
      library: 2,
      reader: 2,
      stories: 2,
      story: 2,
      quiz: 3,
      mem: 2,
      saved: 2,
      profile: 4,
      settings: 4,
      journal: 4,
      downloads: 4,
      plan: 4,
      legal: 4,
    }[dest] || 0;
  $('nav').innerHTML = [
    ['worship', 'worship', 'Worship'],
    ['chat', 'ask', 'Ask AI'],
    ['library', 'book-open', 'Library'],
    ['quiz', 'trophy', 'Quiz'],
    ['profile', 'user', 'Profile'],
  ]
    .map(([k, n, t], i) => b('tab ' + k, ic(n) + t, current === i ? 'on' : ''))
    .join('');
  main.innerHTML = views[dest]();
  main.dataset.page = dest;
  main.scrollTop = scroll;
  if (dest === 'chat' && chat.length) {
    const last = main.querySelectorAll('.bubble');
    main.scrollTop = last[last.length - 1].offsetTop - 16;
  }
  if (dest === 'qibla') APP?.compass(true);
  if (dest === 'downloads') listDownloads(rev);
  if (dest === 'today') daily(rev);
  if (dest === 'reader' && scroll === -1) jump();
}
function refresh() {
  change(screen, main.scrollTop);
}
function backDG() {
  if (sheet.open) {
    closeSheet();
    return true;
  }
  if (stack.length) {
    let [dest, y, oldS, oldA, oldC] = stack.pop();
    if (['reader', 'mem'].includes(dest)) {
      s = oldS;
      a = oldA;
    }
    chosen = oldC;
    change(dest, y);
    return true;
  }
  if (screen !== 'worship') {
    change('worship');
    return true;
  }
  return false;
}
function lockJournal() {
  if (screen === 'journal') {
    closeSheet();
    backDG();
  }
}
document.addEventListener('click', async (e) => {
  const target = e.target.closest('[data-act]');
  if (!target) return;
  const [name, ...args] = target.dataset.act.split(' ');
  try {
    await act[name](...args);
  } catch (error) {
    console.error(error);
    toast('Could not complete this action. Please try again.');
  }
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && e.target.id === 'question') {
    e.preventDefault();
    act.send();
  }
});
const prayerDefaults = { method: 'MuslimWorldLeague', asr: 'Shafi' };
// Version 3.0 saved the original defaults even when only the district changed.
// Apply the new pair once. Later user choices, including Karachi/Hanafi, remain intact.
if (!get('prayer_defaults_v31', false) && !APP?.originalPackage?.()) {
  if (locationPref?.method === 'Karachi' && locationPref?.asr === 'Hanafi') {
    Object.assign(locationPref, prayerDefaults);
    put('prayer_place', locationPref);
  }
  put('prayer_defaults_v31', true);
}
if (!locationPref)
  locationPref = {
    city: 'Dhaka',
    lat: cities.Dhaka[0],
    lon: cities.Dhaka[1],
    ...prayerDefaults,
  };
const clock = (stamp) =>
  Number.isFinite(stamp)
    ? new Date(stamp).toLocaleTimeString('en-US', {
        hour: 'numeric',
        minute: '2-digit',
        ...(locationPref.city in cities ? { timeZone: 'Asia/Dhaka' } : {}),
      })
    : '—';
const toolsGrid = ['Qibla', 'Tasbih', 'Duas', 'Adhkar', 'Ramadan', 'Calendar'];
const routines = {
  evening: [
    'Evening adhkar',
    [
      '2:255',
      '2:285',
      '2:286',
      '112:1',
      '112:2',
      '112:3',
      '112:4',
      '113:1',
      '113:2',
      '113:3',
      '113:4',
      '113:5',
    ],
  ],
  sleep: ['Before sleep', ['2:255', '112:1', '113:1', '114:1', '2:285', '2:286']],
  duas: [
    'Quranic duas',
    ['2:201', '2:286', '3:8', '14:40', '14:41', '20:25', '20:26', '20:114', '21:87', '25:74'],
  ],
  adhkar: ['Remembrance', ['2:152', '3:191', '13:28', '33:41', '33:42', '33:43', '59:22', '59:23', '59:24']],
  ramadan: [
    'Ramadan reading',
    ['2:183', '2:184', '2:185', '2:186', '2:187', '97:1', '97:2', '97:3', '97:4', '97:5'],
  ],
};
const marks = (k) => getDay('mark' + k);
const split = (ref) => ref.split(':').map(Number),
  verse = (ref) => {
    let [u, v] = split(ref);
    return Q[u - 1].verses[v - 1];
  };
const log = (k) => {
  let ids = getDay('salah');
  setDay('salah', ids.includes(k) ? ids.filter((i) => i !== k) : ids.concat(k));
  refresh();
};
views.worship = () => {
  let ids = getDay('salah');
  return (
    titlebar(
      'Worship',
      false,
      icon('go times', 'clock', 'Prayer times') + icon('go calendar', 'calendar', 'Calendar'),
    ) +
    `<section class="banner hero"><button class="intro" data-act="go times"><h1>Daily prayers</h1>${ids.length} of 5 logged</button><div class="prayer">${prayerNames.map((n) => b('log ' + n, `<span class="dot ${ids.includes(n) ? 'done' : ''}">${ids.includes(n) ? ic('check') : ''}</span>${n}`, '', n + (ids.includes(n) ? ' logged' : ' unlogged'))).join('')}</div></section>
 <h2>Worship tools</h2><div class="grid">${toolsGrid.map((x) => b('go ' + x.toLowerCase(), `<img alt="" src="art/${x.toLowerCase()}.webp">${x}`, 'tile')).join('')}</div>
 <h2>Daily routines</h2>${b('go evening', '<h2>Evening adhkar</h2>' + marks('evening').length + ' of 12 completed', 'banner routine sunset')}${b('go sleep', '<h2>Before sleep</h2>6 recitations', 'banner routine')}
 <h2>Today</h2>${list(row('go today', 'house', 'Daily overview'), row('go feel', 'heart', 'How are you feeling?'), row('go times', 'bell', 'Prayer times', esc(locationPref.city)))}`
  );
};
function prayerSettings() {
  const l = locationPref;
  modal(
    'Prayer settings',
    `<label>District<select id="city">${opt([...Object.entries(cities).map(([c, x]) => [c, c + ' · ' + x[2]]), ['auto', 'Detect current location'], ['custom', 'Custom coordinates']], l.city === 'Current location' ? 'custom' : l.city)}</select></label>
 <div id="coords"><label>Latitude<input type="number" id="lat" step="any" value="${l.lat}"></label><label>Longitude<input type="number" id="lon" step="any" value="${l.lon}"></label></div>
 <label>Calculation<select id="method">${opt(
   [
     ['MuslimWorldLeague', 'Muslim World League · 18° / 17°'],
     ['Karachi', 'Karachi · 18° / 18°'],
   ],
   l.method,
 )}</select></label>
 <label>Asr<select id="asr">${opt(
   [
     ['Shafi', 'Standard'],
     ['Hanafi', 'Hanafi'],
   ],
   l.asr,
 )}</select></label><p class="sub" id="placeInfo"></p>${btn('saveplace', 'Save settings')}`,
  );
  ($('#city').onchange = () => {
    $('#coords').hidden = $('#city').value !== 'custom';
    $('#placeInfo').textContent =
      $('#city').value in cities
        ? 'District times use Bangladesh local time.'
        : 'Times use your phone’s time zone. Approximate location is saved on this device.';
  })();
}
async function saveplace() {
  let city = $('#city').value,
    lat = Number($('#lat').value),
    lon = Number($('#lon').value);
  if (city in cities) [lat, lon] = cities[city];
  else if (city === 'auto') {
    let note = $('#placeInfo');
    note.textContent = 'Finding your location…';
    try {
      let p = await new Promise((ok, no) =>
        navigator.geolocation.getCurrentPosition(ok, no, { timeout: 15000 }),
      );
      if (!sheet.open || note !== $('#placeInfo')) return;
      lat = +p.coords.latitude.toFixed(3);
      lon = +p.coords.longitude.toFixed(3);
      city = 'Current location';
    } catch {
      note.textContent = 'Location unavailable. Select your district.';
      return;
    }
  } else if (!$('#lat').value || !$('#lon').value) {
    $('#placeInfo').textContent = 'Enter both coordinates.';
    return;
  }
  if (!Number.isFinite(lat + lon) || Math.abs(lat) > 48 || Math.abs(lon) > 180) {
    $('#placeInfo').textContent = 'Use a latitude within ±48° and longitude within ±180°.';
    return;
  }
  locationPref = { city, lat, lon, method: $('#method').value, asr: $('#asr').value };
  put('prayer_place', locationPref);
  syncPrayers();
  refresh();
}
views.times = () =>
  titlebar('Prayer times', true, icon('place', 'settings', 'Prayer settings')) +
  `<div class="banner hero"><div class="intro">${ic('map-pin')} ${esc(locationPref.city)}<h1>${prayerDay().toLocaleDateString('en-GB', { day: 'numeric', month: 'long' })}</h1></div>${locationPref.method === 'MuslimWorldLeague' ? 'Muslim World League' : 'Karachi'} · ${locationPref.asr === 'Shafi' ? 'Standard' : 'Hanafi'}</div><h2>Prayer reminders</h2>` +
  list(
    ...timetable(prayerDay()).map((t, i) =>
      row(
        'alert ' + prayerNames[i],
        'bell',
        prayerNames[i],
        clock(t) + ' &nbsp; ' + sw(alerts.has(prayerNames[i])),
        false,
      ),
    ),
  ) +
  `<p class="sub">Times are calculated locally. Check your mosque for congregation times. Android may delay reminders.</p>${btn('place', 'Change location or method', 'map-pin', 'ghost')}`;
let wantAlert;
function alertPrayer(k) {
  if (!nativePrayer) return toast('Prayer reminders work in the Android app.');
  let on = k === 'all' ? alerts.size > 0 : alerts.has(k);
  if (!on && !APP.canNotify()) {
    wantAlert = k;
    APP.requestNotify();
    return;
  }
  for (const n of k === 'all' ? prayerNames : [k]) on ? alerts.delete(n) : alerts.add(n);
  put('prayer_alerts', [...alerts]);
  syncPrayers();
  refresh();
}
function permissionChanged(ok) {
  if (ok && wantAlert) alertPrayer(wantAlert);
  else toast(ok?'Notifications enabled.':'Enable notifications in Android settings.');
  wantAlert = null;
}
let bearing;
function heading(deg) {
  if ($('#needle')) {
    $('#needle').style.transform = 'rotate(' + (bearing - deg) + 'deg)';
    $('#direction').textContent = 'Magnetic compass estimate · hold your phone flat';
  }
}
views.qibla = () => {
  bearing = adhan.Qibla(new adhan.Coordinates(locationPref.lat, locationPref.lon));
  return (
    titlebar('Qibla') +
    `<div class="center">${esc(locationPref.city)}<div class="tally mid center"><div id="needle" style="transform:rotate(${bearing}deg);line-height:1">↑</div></div><h1>${bearing.toFixed(1)}°</h1>Clockwise from true north<p class="sub" id="direction">Static bearing with north at the top. Live rotation needs a supported sensor.</p></div>` +
    btn('place', 'Change location', 'map-pin', 'ghost')
  );
};
views.tasbih = () =>
  titlebar('Tasbih') +
  `<div class="center"><p>Tap to count</p>${b('count', get('count', 0), 'tally')}<p>${Math.floor(get('count', 0) / 33)} rounds of 33</p></div><div class="actions">${btn('undo', 'Undo', 'minus', 'ghost')}${btn('reset', 'Reset', 'rotate-ccw', 'ghost')}</div>`;
let month = prayerDay();
views.calendar = () => {
  const y = month.getFullYear(),
    m = month.getMonth(),
    days = new Date(y, m + 1, 0).getDate(),
    gap = new Date(y, m, 1).getDay(),
    logs = (i) => get('salah' + dateKey(new Date(y, m, i)), []).length;
  return (
    titlebar('Calendar') +
    `<div class="between">${icon('month -1', 'chevron-left')}<h2>${month.toLocaleDateString('en', { month: 'long', year: 'numeric' })}</h2>${icon('month 1', 'chevron-right')}</div><div class="grid center" style="grid-template-columns:repeat(7,1fr);gap:.23rem">${[...'SMTWTFS'].map((x) => '<b>' + x + '</b>').join('')}${'<i></i>'.repeat(gap)}${Array.from({ length: days }, (_, j) => b('date ' + (j + 1), j + 1 + '<small>' + logs(j + 1) + '/5</small>', 'panel ' + (day() === dateKey(new Date(y, m, j + 1)) ? 'correct' : ''))).join('')}</div><p class="notice">Prayers logged each day. Tap a date to see times.</p>`.replaceAll(
      'class="panel ',
      'style="padding:.45rem 0;text-align:center" class="panel ',
    )
  );
};
Object.assign(act, {
  log,
  place: prayerSettings,
  saveplace,
  alert: alertPrayer,
  count: () => {
    put('count', get('count', 0) + 1);
    refresh();
  },
  undo: () => {
    put('count', Math.max(0, get('count', 0) - 1));
    refresh();
  },
  reset: () => modal('Reset count?', btn('zero', 'Reset to zero')),
  zero: () => {
    put('count', 0);
    refresh();
  },
  month: (n) => {
    month = new Date(month.getFullYear(), month.getMonth() + +n, 1);
    refresh();
  },
  date: (i) => {
    const d = new Date(month.getFullYear(), month.getMonth(), i, 12);
    modal(
      d.toLocaleDateString('en-GB', { day: 'numeric', month: 'long' }),
      '<p>' +
        d.toLocaleDateString('en-u-ca-islamic-umalqura', { day: 'numeric', month: 'long', year: 'numeric' }) +
        ' · estimated</p>' +
        list(
          ...timetable(d).map(
            (t, j) => `<div class="row between">${prayerNames[j]} <b>${clock(t)}</b></div>`,
          ),
        ),
    );
  },
});
for (const [k, [title, refs]] of Object.entries(routines)) {
  views[k] =
    () => `<div class="arttop">${icon('back', 'arrow-left', 'Back')}<div><h1>${title}</h1>${marks(k).length} of ${refs.length} completed<span class="track"><i style="width:${(100 * marks(k).length) / refs.length}%"></i></span></div></div><div class="list">${refs
      .map((ref) => {
        let [u, v] = split(ref),
          done = marks(k).includes(ref);
        return `<div class="row">${b('tick ' + ref, done ? ic('check') : '', 'tick ' + (done ? 'on' : ''), 'Mark ' + ref)}${b('read ' + ref, '<b>' + (ref === '2:255' ? 'Ayatul Kursi' : Q[u - 1].name) + '</b><small>Quran ' + ref + '</small>', 'grow')}${icon('play ' + ref, 'circle-play', 'Listen')}</div>`;
      })
      .join('')}</div>
 <div class="stack">${k === 'sleep' ? row('timer', 'timer', 'Sleep timer', timerText()) : ''}${btn('playlist ' + k, 'Play all', 'play')}${k === 'adhkar' ? btn('go evening', 'Evening adhkar', 'moon', 'ghost') : ''}</div><p class="notice">Personal Quran reading selection. Tap a title to read the verse.</p>`;
}
act.tick = (ref) => {
  let items = marks(screen);
  setDay('mark' + screen, items.includes(ref) ? items.filter((x) => x !== ref) : items.concat(ref));
  refresh();
};

// Reading, bookmarks, playback and private audio downloads
function reciterPicker(){
  return `<label class="reciterBox">${ic('headphones')}<span>Reciters<strong id="reciterName">${esc(reciters[rec()])}</strong></span><select aria-label="Reciters" id="reciterPicker">${opt(Object.entries(reciters),rec())}</select><svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2"><path d="m6 9 6 6 6-6"/></svg></label>`;
}
function selectReciter(id) {
  if(!Object.prototype.hasOwnProperty.call(reciters,id)||id===rec())return;
  stop();
  put('rec',id);
  if($('#reciterName'))$('#reciterName').textContent=reciters[id];
  toast('Reciter · '+reciters[id]);
}
document.addEventListener('change',e=>{
  if(e.target.id==='reciterPicker')selectReciter(e.target.value);
});
function applyReadingStyle(){
  const prefs=get('sizes',{});
  const style=document.documentElement.style;
  style.setProperty('--ar',get('size',(prefs.arSize||27.2)/16)+'rem');
  style.setProperty('--translationSize',(prefs.trSize||17)/16+'rem');
  style.setProperty('--arabicLeading',prefs.spacing||2.2);
}
const memorized=()=>get('memorized',[]);
function memoryStatus(){
  const known=memorized();
  return row('know',known.includes(refNow())?'bookmark-check':'bookmark',known.includes(refNow())?'Memorized':'Mark memorized',known.filter(r=>r.startsWith(s+':')).length+' / '+Q[s-1].verses.length,false);
}
act.know=()=>{
  const ref=refNow(),known=new Set(memorized());
  if(known.has(ref))known.delete(ref);else known.add(ref);
  put('memorized',[...known]);refresh();
};
const reminders={quran:['Quran reading','06:00'],hifz:['Memorization','20:00'],ayah:['Daily verse','08:00'],hadith:['Daily hadith','13:00']};
act.reminders=()=>{
  const prefs=get('rem',{});
  modal('Daily reminders',Object.entries(reminders).map(([key,[label,time]])=>`<div class="row"><label class="grow"><input type="checkbox" id="on-${key}" ${prefs[key]?.on?'checked':''}> ${label}</label><input aria-label="${label} time" style="width:7.8rem" type="time" id="at-${key}" value="${esc(prefs[key]?.t||time)}"></div>`).join('')+'<p class="sub">Uses your phone’s local time. Battery optimization may delay reminders.</p>'+btn('saveReminders','Save'));
};
function updateDailyAlerts(){
  if(!APP)return;
  const prefs=get('rem',{});
  for(const key in reminders){
    const times=[];
    if(prefs[key]?.on){
      const [hour,min]=prefs[key].t.split(':').map(Number);
      const when=new Date();
      when.setHours(hour,min,0,0);
      for(let i=0;i<366;i++){
        if(when.getTime()>Date.now())times.push(when.getTime());
        when.setDate(when.getDate()+1);
      }
    }
    APP.setPrayerSchedule(key,JSON.stringify(times));
  }
}
act.saveReminders=()=>{
  const prefs={};
  for(const key in reminders)prefs[key]={on:$('#on-'+key).checked,t:$('#at-'+key).value||reminders[key][1]};
  put('rem',prefs);updateDailyAlerts();closeSheet();
  if(APP&&Object.values(prefs).some(x=>x.on)&&!APP.canNotify())APP.requestNotify();
  else toast(APP?'Reminders saved':'Notifications require the Android app.');
};
function openReminder(dest){
  if(dest==='quran')read(lr.s+':'+lr.a);
  else if(dest==='hifz')act.memory(lr.s+':'+lr.a);
  else if(['ayah','hadith'].includes(dest))go('today');
  else go('times');
}
window.DG_ROUTER_ENABLED=get('router_enabled',true);
const chatEnabled=()=>!!DG_SESSION.gemini && (!DG_SESSION.bundled || get('online_enabled',true));
act.assistant=()=>{
  const credentials=DG_SESSION.bundled
    ? `<label class="row"><input type="checkbox" id="onlineEnabled" ${chatEnabled()?'checked':''}> Use online chat · Gemini 3.5 Flash</label>`
    : `<label>Gemini · gemini-3.5-flash<input id="geminiKey" type="password" autocomplete="off" placeholder="${DG_SESSION.gemini?'Already set':'Gemini API key'}"></label>
       <label>OpenRouter · optional<input id="routerKey" type="password" autocomplete="off" placeholder="${DG_SESSION.openrouter?'Already set':'OpenRouter API key'}"></label>`;
  modal('Chat options',`<p>Online chat sends your question and relevant sources to Gemini. When Gemini is busy, OpenRouter can receive the same question and sources. Offline search stays on your device.</p>
  ${credentials}
  <label class="row"><input type="checkbox" id="enableRouter" ${window.DG_ROUTER_ENABLED?'checked':''}> First fallback · openrouter/free</label>
  ${DG_SESSION.bundled?'<small>OpenRouter uses free models only. Local search remains available if the providers are busy.</small>':`<label class="row"><input type="checkbox" id="paid" ${DG_SESSION.paid?'checked':''}> Allow paid second fallback · openai/gpt-4o-mini</label>`}
  <label class="row"><input type="checkbox" id="privateMode" ${get('private',true)?'checked':''}> Keep previous messages out of requests</label>
  <label class="row"><input type="checkbox" id="trace" ${get('trace',false)?'checked':''}> Show how answers were found</label>
  <div class="stack">${btn('setChat','Save options')}${DG_SESSION.bundled?'':btn('clearChatKeys','Clear chat keys & use offline search',null,'ghost')}</div>`);
};
act.setChat=()=>{
  DG_SESSION.paid=!DG_SESSION.bundled && $('#paid').checked;
  if(DG_SESSION.bundled){
    put('online_enabled',$('#onlineEnabled').checked);
  }else{
    DG_SESSION.gemini=$('#geminiKey').value.trim()||DG_SESSION.gemini;
    DG_SESSION.openrouter=$('#routerKey').value.trim()||DG_SESSION.openrouter;
  }
  window.DG_ROUTER_ENABLED=$('#enableRouter').checked;put('router_enabled',window.DG_ROUTER_ENABLED);
  put('private',$('#privateMode').checked);put('trace',$('#trace').checked);
  if(!chatEnabled()||get('private',true))forgetConversation();
  sheet.innerHTML='';refresh();
  toast(chatEnabled()?'Online chat enabled':'Offline search enabled');
};
act.clearChatKeys=()=>{
  if(DG_SESSION.bundled)return;
  Object.assign(DG_SESSION,{gemini:'',openrouter:'',paid:false});forgetConversation();
  sheet.innerHTML='';refresh();toast('Chat keys cleared');
};
sheet.addEventListener('close',()=>{ if(!sheet.open && $('#geminiKey'))sheet.innerHTML=''; });
act.acknowledge=()=>{put('welcome',1);closeSheet()};

act.about=()=>modal('Before you begin',`<p>DeenGuide was made by <b>Samiul Hasan</b>, for one person: the brightest star of my life.</p>
<p>I made it with care, but I am not a scholar and mistakes are possible. If you find anything incorrect, or anything that may be harmful, please forgive me, and tell me so I can correct it.</p>
<p>For any religious ruling, please ask a qualified scholar.</p>
<p>Contact: <a href="mailto:samiulhasan226@gmail.com">samiulhasan226@gmail.com</a></p>
`+btn('acknowledge','I understand'));
const reciters = {
  alafasy: 'Mishary Rashid Alafasy',
  husary: 'Mahmoud Khalil Al-Husary',
  abdulbasit: 'Abdul Basit (Murattal)',
  minshawy: 'Mohamed Siddiq Al-Minshawi',
  sudais: 'Abdurrahman As-Sudais',
  shuraym: 'Saood Ash-Shuraym',
  shaatree: 'Abu Bakr Ash-Shaatree',
  maher: 'Maher Al-Muaiqly',
  rifai: 'Hani Ar-Rifai',
  ayyoub: 'Muhammad Ayyoub',
  yasser: 'Yasser Ad-Dussary',

};
const rec = () => get('rec', 'alafasy');
const saved = () => get('saved', []),
  bookmark = (ref) =>
    icon(
      'save ' + ref,
      'bookmark',
      saved().includes(ref) ? 'Remove bookmark' : 'Bookmark',
      saved().includes(ref) ? 'active' : '',
    );
const resume = () =>
  b(
    'read ' + lr.s + ':' + lr.a,
    `<span>${get('lr', null) ? 'Continue reading' : 'Start reading'}</span><h1>${Q[lr.s - 1].name}</h1><span>Verse ${lr.a}</span><span class="pill">Read ${ic('arrow-right')}</span>`,
    'banner resume',
  );
let tabIndex = 0;
function savedRows() {
  return (
    saved()
      .map(
        (ref) =>
          `<div class="row">${b('read ' + ref, 'Quran ' + ref + '<small>' + esc(verse(ref)[2].slice(0, 64)) + '…</small>', 'grow')}${bookmark(ref)}</div>`,
      )
      .join('') || '<p class="notice">Use the bookmark beside a verse to save it here.</p>'
  );
}
function shelf() {
  if (tabIndex === 2) return savedRows();
  if (tabIndex === 1) {
    const start = [];
    for (let c of Q)
      for (let [i, , , j] of c.verses)
        if (!start[j]) start[j] = row('read ' + c.n + ':' + i, 'book-open', 'Juz ' + j, c.n + ':' + i);
    return start.join('');
  }
  return Q.map(
    (c) =>
      `<div class="surah flex"><span class="num">${c.n}</span>${b('read ' + c.n + ':1', `<b>${c.name}</b><small>${c.verses.length} verses · ${c.place}</small>`, 'grow')}${b('surah ' + c.n, ic('play'), 'round', 'Play ' + c.name)}</div>`,
  ).join('');
}
views.library = () =>
  titlebar(
    'Quran',
    false,
    icon('search', 'search', 'Search Quran') + icon('go saved', 'bookmark', 'Saved verses'),
  ) +
  reciterPicker() +
  resume() +
  list(row('go stories','book-open','Stories & lives of the prophets',stories.length)) +
  tabs(['Surah', 'Juz', 'Saved'], tabIndex, 'shelf') +
  shelf();
views.saved = () => titlebar('Bookmarks') + savedRows();
const readerLanguages = [
  ['en', 'English'],
  ['bn', 'বাংলা'],
  ['both', 'Both'],
  ['none', 'None'],
];
function pronunciationLine(ref) {
  if (!get('show_bn_pronunciation', false) || !pronunciation?.[ref]) return '';
  return `<div class="pronunciation" lang="bn" dir="ltr"><strong>বাংলা উচ্চারণ</strong>${esc(pronunciation[ref])}</div>`;
}
function readerControls() {
  const selected = get('read_language', 'en');
  const enabled = get('show_bn_pronunciation', false);
  return `<div class="reader-controls">
  <div class="tabs" role="group" aria-label="Translation">${readerLanguages
    .map(
      ([key, label]) =>
        `<button type="button" data-act="translation ${key}" aria-pressed="${selected === key}" class="${selected === key ? 'on' : ''}">${label}</button>`,
    )
    .join('')}</div>
  <button class="between pronunciation-toggle" type="button" data-act="togglePronunciation" role="switch" aria-checked="${enabled}">
   <span lang="bn">বাংলা উচ্চারণ</span><span class="sub grow">Transliteration</span>
   <span aria-hidden="true" class="switch ${enabled ? 'on' : ''}"></span>
  </button>
  ${enabled ? '<small lang="bn" class="pronunciation-note">বাংলা উচ্চারণ আনুমানিক। শুদ্ধ উচ্চারণের জন্য তিলাওয়াত শুনুন।</small>' : ''}
 </div>`;
}
// Preserve the visible verse when font sizes or reading layers change.
function redrawReading() {
  const y = main.getBoundingClientRect().top+reciterHeight();
  const first =
    screen === 'reader' &&
    Array.from(main.querySelectorAll('.verse')).find((el) => el.getBoundingClientRect().bottom > y);
  const offset = first && first.getBoundingClientRect().top - y;
  refresh();
  if (first && offset <= 2)
    main.scrollTop += document.getElementById(first.id).getBoundingClientRect().top - y - offset;
}
act.translation = (lang) => {
  if (readerLanguages.some(([key]) => key === lang)) {
    put('read_language', lang);
    redrawReading();
  }
};
act.togglePronunciation = () => {
  put('show_bn_pronunciation', !get('show_bn_pronunciation', false));
  redrawReading();
};
function langHtml(ref) {
  const lang = get('read_language', 'en'),
    [u, v] = split(ref),
    bn = Bn?.[u]?.[v - 1];
  return (
    pronunciationLine(ref) +
    (['en', 'both'].includes(lang) ? '<p>' + esc(verse(ref)[2]) + '</p>' : '') +
    (['bn', 'both'].includes(lang) && bn
      ? `<div class="bn" lang="bn">${esc(bn.text)}${bn.footnotes ? '<details><summary>টীকা</summary>' + esc(bn.footnotes.replace(/<br\s*\/?>/gi, '\n').replace(/<[^>]+>/g, '')) + '</details>' : ''}</div>`
      : '')
  );
}
let practiceSurah=0;
const revealed=new Set();
function practiceActions(){
  const count=memorized().filter(r=>r.startsWith(s+':')).length;
  return `<div class="chips">${b('recall',practiceSurah===s?'Exit memorization':'Memorization',practiceSurah===s?'on':'')}${practiceSurah===s?b('maskAll','Hide all')+b('showAll','Reveal all'):''}</div>`+
    (practiceSurah===s?`<div class="row">${count} / ${Q[s-1].verses.length} memorized <span class="grow"></span>${icon('reps -1','minus','Fewer repeats')}${reps}×${icon('reps 1','plus','More repeats')}</div>`:'');
}
Object.assign(act,{
  recall:()=>{stop();practiceSurah=practiceSurah===s?0:s;revealed.clear();refresh()},
  maskAll:()=>{revealed.clear();refresh()},
  showAll:()=>{for(const [v] of Q[s-1].verses)revealed.add(v);refresh()},
  revealVerse:v=>{if(revealed.has(+v))revealed.delete(+v);else revealed.add(+v);refresh()},
  knowVerse:r=>{const known=new Set(memorized());if(known.has(r))known.delete(r);else known.add(r);put('memorized',[...known]);refresh()},
  loopVerse:r=>play(Array(reps).fill(r))
});
function verseCard(u, v) {
  let ref = u + ':' + v;
  const practice=practiceSurah===u;
  const controls=practice?`<div class="chips">${b('revealVerse '+v,revealed.has(v)?'Hide':'Reveal')+b('knowVerse '+ref,memorized().includes(ref)?'✓ Memorized':'Mark memorized')}</div>`:'';
  return `<article id="v${v}" class="panel verse ${lr.s === u && lr.a === v ? 'mark' : ''}"><header class="between"><b>${ref}</b><div>${icon((practice?'loopVerse ':'play ') + ref, 'circle-play', practice?'Repeat verse':'Listen') + bookmark(ref) + icon('share ' + ref, 'share-2', 'Share')}</div></header>${controls}<div ${practice&&!revealed.has(v)?'hidden':''}><div class="ar" lang="ar">${esc(verse(ref)[1])}</div>${langHtml(ref)}</div><div class="between">${b('mark ' + ref, lr.s === u && lr.a === v ? '✓ Last read' : 'Mark as read', 'pill')}${icon('memory ' + ref, 'layers', 'Memorize') + icon('download ' + ref, 'download', 'Download verse') + icon('explain ' + ref, 'ask', 'Explain verse with free AI')}</div></article>`;
}
function reciterHeight(){return main.querySelector('.reciterBox')?.offsetHeight||0}
function jump() {
  const el = $('#v' + a);
  if (el) main.scrollTop += el.getBoundingClientRect().top - main.getBoundingClientRect().top - reciterHeight() - 10;
}
views.reader = () =>
  titlebar(Q[s - 1].name, true, icon('reading', 'settings', 'Reading preferences')) +
  reciterPicker() +
  `<div class="between">${btn('surah ' + s + ' ' + a, 'Play from ' + s + ':' + a, 'play', 'ghost')}${icon('jump', 'list-music', 'Jump to a verse')}</div>${readerControls()}${practiceActions()}<p class="notice">Tanzil · ${get('read_language', 'en') === 'none' ? 'Arabic' : get('read_language', 'en') === 'en' ? 'Saheeh International' : (get('read_language', 'en') === 'both' ? 'Saheeh International · ' : '') + 'Dr. Abu Bakr Muhammad Zakaria'}</p>${s !== 1 && s !== 9 ? '<div class="ar" style="text-align:center">' + basmala + '</div>' + pronunciationLine('1:1') : ''}${Q[s - 1].verses.map(([v]) => verseCard(s, v)).join('')}${s < 114 ? btn('read ' + (s + 1) + ':1', 'Next surah', 'arrow-right') : ''}`;
function read(ref) {
  if(practiceSurah!==split(ref)[0]||screen!=='reader'){practiceSurah=0;revealed.clear()}
  if (screen !== 'reader') stack.push([screen, main.scrollTop, s, a, chosen]);
  [s, a] = split(ref);
  change('reader', a === 1 ? 0 : -1);
}
const refNow = () => s + ':' + a;
function reading() {
  modal(
    'Reading preferences',
    `<label>Translation<select id="translation">${opt(
      [
        ['en', 'English'],
        ['bn', 'বাংলা'],
        ['both', 'English + বাংলা'],
        ['none', 'None · no translation'],
      ],
      get('read_language', 'en'),
    )}</select></label><label class="pronunciation-pref"><input type="checkbox" id="bnPronunciation" ${get('show_bn_pronunciation', false) ? 'checked' : ''}><span><b lang="bn">বাংলা উচ্চারণ</b><small>Bangla transliteration with any translation option</small></span></label><label>Arabic text size<input type="range" min="1.3" max="2.8" step=".1" id="size" value="${get('size', 1.7)}"></label><label>Translation size<input type="range" min="13" max="32" id="translationSize" value="${get('sizes',{}).trSize||17}"></label><label>Arabic line spacing<input type="range" min="1.5" max="3.2" step=".1" id="spacing" value="${get('sizes',{}).spacing||2.2}"></label><label>Reciters<select id="rec">${opt(Object.entries(reciters), rec())}</select></label>${btn('saveReading', 'Save')}`,
  );
}
function searchBooks() {
  modal(
    'Search Quran',
    '<input autofocus type="search" placeholder="Name, keyword or 13:28" id="query"><div id="found"></div>',
  );
  $('#query').oninput = () => {
    let q = $('#query').value.trim().toLowerCase(),
      refs = Library.directRefs(q),
      hits = [];
    if (q)
      for (let c of Q) {
        if (!refs.length && [c.name, c.meaning, c.n].join(' ').toLowerCase().includes(q))
          hits.push(row('read ' + c.n + ':1', 'book-open', c.name));
        for (let [v, ar, en] of c.verses) {
          let ref = c.n + ':' + v;
          if (
            refs.length
              ? refs.includes(ref)
              : en.toLowerCase().includes(q) ||
                ar.includes(q) ||
                Bn?.[c.n]?.[v - 1]?.text.includes(q) ||
                (get('show_bn_pronunciation', false) &&
                  pronunciation[ref]?.normalize('NFC').includes(q.normalize('NFC')))
          )
            hits.push(
              row(
                'read ' + ref,
                'book-open',
                ref +
                  ' · ' +
                  esc(
                    (get('show_bn_pronunciation', false) &&
                    pronunciation[ref]?.normalize('NFC').includes(q.normalize('NFC'))
                      ? pronunciation[ref]
                      : en
                    ).slice(0, 65),
                  ) +
                  '…',
              ),
            );
          if (hits.length >= 25) break;
        }
        if (hits.length >= 25) break;
      }
    $('#found').innerHTML = hits.join('') || (q ? 'No match.' : '');
  };
}
Object.assign(act, {
  read,
  reading,
  search: searchBooks,
  shelf: (i) => {
    tabIndex = +i;
    refresh();
  },
  save: (ref) => {
    let arr = saved(),
      had = arr.includes(ref);
    put('saved', had ? arr.filter((x) => x !== ref) : [ref, ...arr]);
    refresh();
    toast(had ? 'Bookmark removed' : 'Verse bookmarked');
  },
  mark: (ref) => {
    [s, a] = split(ref);
    lr = { s, a };
    put('lr', lr);
    let learned = new Set(get('learned', []));
    learned.add(ref);
    put('learned', [...learned]);
    let x = new Set(getDay('reads'));
    x.add(ref);
    setDay('reads', [...x]);
    refresh();
    toast('Reading position saved');
  },
  share: async (ref) => {
    let v = verse(ref),
      t = v[1] + '\n' + v[2] + '\nQuran ' + ref + ' · Saheeh International · https://tanzil.net/#' + ref;
    if (APP) APP.share(t);
    else {
      await navigator.clipboard.writeText(t);
      toast('Copied');
    }
  },
  jump: () =>
    modal(
      'Jump to verse',
      `<label>Verse<select id="jump">${opt(
        Q[s - 1].verses.map(([v]) => [v, v]),
        a,
      )}</select></label>${btn('jumpto', 'Go to verse')}`,
    ),
  jumpto: () => read(s + ':' + $('#jump').value),
  saveReading: () => {
    put('read_language', $('#translation').value);
    put('show_bn_pronunciation', $('#bnPronunciation').checked);
    put('size', +$('#size').value);
    selectReciter($('#rec').value);
    put('sizes',{arSize:16*+$('#size').value,trSize:+$('#translationSize').value,spacing:+$('#spacing').value});
    applyReadingStyle();
    redrawReading();
  },
  memory: (ref) => {
    if (screen === 'reader') a = split(ref)[1];
    [s, a] = split(ref);
    hidden = true;
    go('mem');
  },
});
let hidden = true,
  reps = 3;
let practiceSession = null,
  clip = null,
  recTimeout;
function discard() {
  if (practiceSession) {
    if (practiceSession.state === 'recording') practiceSession.stop();
    practiceSession.stream.getTracks().forEach((t) => t.stop());
    practiceSession = null;
  }
  if (clip) URL.revokeObjectURL(clip);
  clearTimeout(recTimeout);
  clip = null;
}
sheet.addEventListener('close', discard);
document.addEventListener('visibilitychange', () => {
  if (document.hidden && practiceSession) {
    discard();
    closeSheet();
  }
});
act.record = async () => {
  let slot = $('#recordArea');
  if (practiceSession?.state === 'recording') {
    practiceSession.stop();
    return;
  }
  discard();
  slot.textContent = 'Waiting for microphone…';
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    if (!sheet.open || slot !== $('#recordArea')) {
      stream.getTracks().forEach((t) => t.stop());
      return;
    }
    let recording = (practiceSession = new MediaRecorder(stream)),
      chunks = [];
    recording.ondataavailable = (e) => {
      if (e.data.size) chunks.push(e.data);
    };
    recording.onstop = () => {
      stream.getTracks().forEach((t) => t.stop());
      clearTimeout(recTimeout);
      if (practiceSession !== recording || !sheet.open) return;
      clip = URL.createObjectURL(new Blob(chunks, { type: recording.mimeType }));
      slot.innerHTML =
        '<audio controls style="max-width:100%" src="' +
        clip +
        '"></audio>' +
        btn('record', 'Record again', 'mic', 'ghost');
    };
    recording.start();
    slot.innerHTML = btn('record', 'Stop recording', 'circle-stop');
    recTimeout = setTimeout(() => {
      if (recording.state === 'recording') recording.stop();
    }, 60000);
  } catch {
    stream?.getTracks().forEach((t) => t.stop());
    slot.textContent = 'Microphone unavailable. You can still reveal and listen to the verse.';
  }
};

function shift(n) {
  let v = Math.min(Q[s - 1].verses.length, Math.max(1, a + n));
  stop();
  a = v;
  hidden = true;
  refresh();
}
views.mem = () =>
  titlebar('Memorization') + reciterPicker() +
  `<div class="between"><h2>${Q[s - 1].name}</h2>Verse ${a} of ${Q[s - 1].verses.length}</div><div class="stack">${hidden ? '<div class="banner memory"></div>' : '<article class="panel"><div class="ar">' + verse(refNow())[1] + '</div>' + langHtml(refNow()) + '</article>'}
<div class="mid">${icon('shift -1', 'skip-back', 'Previous verse')}${b('repeat', ic('play'), 'round', 'Play repeated verse')}${icon('shift 1', 'skip-forward', 'Next verse')}</div>
<div class="list"><div class="row">${ic('repeat')}<span class="grow">Repeat verse</span>${icon('reps -1', 'minus')}${reps}×${icon('reps 1', 'plus')}</div>${memoryStatus()}${row('hide', 'eye-off', 'Hide text', sw(hidden), false)}</div>
${btn('practice', 'Practice reciting', 'mic')}${btn('read ' + refNow(), 'Open in Quran', 'book-open', 'ghost')}</div>`;
Object.assign(act, {
  shift: (n) => shift(+n),
  hide: () => {
    hidden = !hidden;
    refresh();
  },
  reps: (n) => {
    reps = Math.max(1, Math.min(20, reps + +n));
    refresh();
  },
  repeat: () => play(Array(reps).fill(refNow())),
  practice: () => {
    stop();
    modal(
      'Practice reciting',
      `<p>Recite ${Q[s - 1].name} ${s}:${a} from memory. Reveal the verse to check yourself.</p><div id="recordArea">${btn('record', 'Record up to 60 seconds', 'mic', 'ghost')}</div><small>Self-check only. The recording is discarded when you leave practice.</small><details><summary>Reveal Arabic</summary><div class="ar">${verse(refNow())[1]}</div></details><div class="stack">${btn('compare', 'Listen and compare', 'headphones')}${btn('shift 1', 'Next verse', 'arrow-right', 'ghost')}</div>`,
    );
  },
  compare: () => {
    closeSheet();
    act.play(refNow());
  },
});
let dbPromise;
function storeAudio(op, key, data) {
  if (!dbPromise)
    dbPromise = new Promise((ok, no) => {
      let req = indexedDB.open('DeenGuideAudio', 1);
      req.onupgradeneeded = () => req.result.createObjectStore('verses');
      req.onsuccess = () => ok(req.result);
      req.onerror = () => no(req.error);
    });
  return dbPromise.then(
    (db) =>
      new Promise((ok, no) => {
        let tx = db.transaction('verses', op === 'get' || op === 'getAllKeys' ? 'readonly' : 'readwrite');
        let store = tx.objectStore('verses');
        let req =
          op === 'put' ? store.put(data, key) : op === 'getAllKeys' ? store.getAllKeys() : store[op](key);
        tx.oncomplete = () => ok(req.result);
        tx.onabort = () => no(tx.error);
      }),
  );
}
const player = $('#player'),
  sound = new Audio();
let queue = [],
  at = 0,
  mediaID = 0,
  offlineUrl = null,
  stopAt = 0,
  alarm;
const timerText = () => (stopAt > Date.now() ? Math.ceil((stopAt - Date.now()) / 60000) + ' min' : 'Off');
function stop() {
  mediaID++;
  queue = [];
  sound.pause();
  sound.removeAttribute('src');
  sound.load();
  player.hidden = true;
  if (offlineUrl) URL.revokeObjectURL(offlineUrl);
  offlineUrl = null;
}
function progress() {
  if (!queue.length) return;
  $('#toggle').innerHTML = ic(sound.paused ? 'play' : 'pause');
  $('#seek').value = sound.duration ? Math.floor((1000 * sound.currentTime) / sound.duration) : 0;
}
sound.onpause =
  sound.onplay =
  sound.ontimeupdate =
    () => {
      if (!player.hidden) progress();
    };
sound.onended = () => (at + 1 < queue.length ? start(at + 1) : stop());
async function start(i) {
  if (!queue[i]) return;
  const seq = ++mediaID,
    ref = queue[(at = i)],
    r = rec(),
    url = Library.audio(r, ...split(ref));
  sound.pause();
  let blob = await storeAudio('get', r + '|' + ref).catch(() => null);
  if (seq !== mediaID) return;
  if (offlineUrl) URL.revokeObjectURL(offlineUrl);
  offlineUrl = blob ? URL.createObjectURL(blob) : null;
  sound.src = offlineUrl || url;
  player.hidden = false;
  player.innerHTML = `<div class="between"><div class="grow">${b('read ' + ref, '<b>' + Q[split(ref)[0] - 1].name + ' ' + ref + '</b>')}<input aria-label="Seek" type="range" id="seek" min="0" max="1000" value="0"></div>${icon('track -1', 'skip-back', 'Previous')}<button id="toggle" data-act="toggle" class="round" aria-label="Play or pause">${ic('play')}</button>${icon('track 1', 'skip-forward', 'Next')}${icon('stop', 'x', 'Close player')}</div>`;
  $('#seek').onchange = (e) => {
    if (sound.duration) sound.currentTime = (sound.duration * e.target.value) / 1000;
  };
  try {
    await sound.play();
  } catch (e) {
    if (seq === mediaID && e.name !== 'AbortError') {
      toast('Audio unavailable. Check internet or try another reciter.');
      stop();
    }
  }
}
function play(arr) {
  queue = arr;
  start(0);
}
async function listDownloads(rev) {
  let keys = await storeAudio('getAllKeys');
  if (rev !== revision) return;
  $('#downloaded').innerHTML =
    keys
      .map((key) => {
        const [r, ref] = key.split('|');
        return `<div class="row">${b('cached ' + key, 'Quran ' + ref + '<small>' + reciters[r] + '</small>', 'grow')}${icon('remove ' + key, 'trash-2', 'Remove audio')}</div>`;
      })
      .join('') ||
    '<p class="notice">In the Quran reader, tap the download arrow on a verse to save its audio.</p>';
}
views.downloads = () =>
  titlebar('Offline downloads') +
  `<div class="panel">All 114 surahs, both translations and 88 hadith are on this device.</div><h2>Audio</h2><div id="downloaded"></div>`;
Object.assign(act, {
  play: (ref) => play([ref]),
  surah: (u, v = 1) => play(Q[u - 1].verses.slice(v - 1).map(([n]) => u + ':' + n)),
  playlist: (k) => play(routines[k][1]),
  stop,
  track: (n) => start(at + +n),
  toggle: () => (sound.paused ? sound.play() : sound.pause()),
  timer: () =>
    modal(
      'Sleep timer',
      list(...[0, 5, 10, 15, 30, 60].map((n) => row('alarm ' + n, 'timer', n ? n + ' minutes' : 'Off'))),
    ),
  alarm: (n) => {
    clearTimeout(alarm);
    stopAt = n > 0 ? Date.now() + n * 60000 : 0;
    if (+n)
      alarm = setTimeout(() => {
        stop();
        if (screen === 'sleep') refresh();
      }, n * 60000);
    refresh();
  },
  cached: (key) => {
    let [r, ref] = key.split('|');
    put('rec', r);
    play([ref]);
  },
  remove: async (key) => {
    await storeAudio('delete', key);
    refresh();
  },
  download: async (ref) => {
    const r = rec(),
      url = Library.audio(r, ...split(ref));
    toast('Saving recitation…');
    try {
      const resp = await fetch(APP ? url.replace('https://everyayah.com/data/', 'saveaudio/') : url);
      if (!resp.ok) throw Error();
      let file = await resp.blob();
      if (file.size < 500 || file.size > 16e6 || file.type.includes('html')) throw Error();
      await storeAudio('put', r + '|' + ref, file);
      toast('Audio saved for offline listening');
    } catch {
      toast('Download failed. Check connection and storage.');
    }
  },
});

// On-device chat and reference comparison. Match literal text before ranking any candidates.
let chat = [],
  draft = '',
  scan = 0,
  query = '',
  match = null,
  scanLanguage = 'eng',
  matching = false;
function cite(ref) {
  const [u, v] = split(ref),
    item = verse(ref);
  return `<div class="quote"><div class="flex ref">${ic('book-open')} Quran ${ref}</div><p>${esc(item[2])}</p><small>Saheeh International</small><details><summary>Arabic &amp; translation</summary><div class="ar">${item[1]}</div>${langHtml(ref)}</details><hr><div class="between">${bookmark(ref)}${b('play ' + ref, ic('circle-play') + ' Listen', 'link')}${icon('share ' + ref, 'share-2', 'Share')}</div>${b('read ' + ref, 'Open in Quran →', 'link')} ${b('explain ' + ref, 'Explain verse', 'pill')}</div>`;
}
function renderReply(text) {
  let out = '';
  for (let p of text.split('\n\n')) {
    let code = p.match(/^\*\*Quran (\d+:\d+)/);
    if (code) {
      out += cite(code[1]);
      continue;
    }
    p = p.replace(/^### (?:Related sources|প্রাসঙ্গিক সূত্র)\n/, '');
    code = p.match(/^\*\*Quran (\d+:\d+)/);
    if (code) {
      out += cite(code[1]);
      continue;
    }
    if (p.startsWith('**Sahih')) {
      const lines = p.split('\n');
      out +=
        '<div class="quote"><b>' +
        esc(lines.shift().replaceAll('**', '')) +
        '</b>' +
        lines
          .map(
            (x) =>
              '<p ' +
              (/[\u0600-\u06ff]/.test(x) ? 'class="ar"' : '') +
              '>' +
              esc(x.replace(/^> /, '').replaceAll('*', '')) +
              '</p>',
          )
          .join('') +
        '</div>';
      continue;
    }
    out += '<p class="chattext">' + esc(p.replaceAll('**', '')) + '</p>';
  }
  return out;
}
views.chat =
  () => `<div class="chatwrap">${titlebar('Ask DeenGuide', false, icon('chatlog', 'history', 'Previous chats') + icon('newchat', 'pencil-line', 'New conversation'))}
<div class="actions">${btn('go quote', 'Check a quote', 'search', 'ghost')}${btn('scan', 'Scan text', 'scan-line', 'ghost')}</div><div class="notice">${b('assistant',busy?'Searching…':chatEnabled()?'Online chat · Options':'Offline search · Chat options','link')}</div>
${chat.length ? chat.map((t) => `<div class="chattext bubble">${esc(t.q)}</div><div class="flex">${ic('ask')} <b>DeenGuide</b></div><div>${renderReply(t.text)}</div>`).join('') : `<div class="center"><img class="seal" alt="" src="art/logo.png"><h2>What’s on your mind?</h2><p class="sub">Enter a topic, a feeling, or a verse number.<br>বাংলায়ও লিখতে পারেন।</p></div>`}
 <div class="chips">${b('sample 0', 'I feel anxious') + b('sample 1', 'Quran 13:28') + b('sample 2', 'Hadith about patience') + b('go duas', 'Show me a dua')}</div>
 <p class="notice">Answers show saved sources. Ask a qualified scholar about rulings.</p>
 ${busy?'<div id="pendingChat" class="notice" role="status">Finding related sources…</div>':''}
 <form id="compose"  class="compose">${icon('go feel', 'plus', 'Choose a feeling')}<input id="question" maxlength="750" autocomplete="off" placeholder="Ask a question…" value="${esc(draft)}">${icon('mic', 'mic', 'Voice input') + b('send', ic('send'), 'round', 'Send')}</form></div>`;
document.addEventListener('submit', (e) => e.preventDefault());
document.addEventListener('input', (e) => {
  if (e.target.id === 'question') draft = e.target.value;
  if (e.target.id === 'quoteInput') {
    query = e.target.value;
    match = null;
    $('#result').innerHTML = '';
  }
});
function dictated(text) {
  if (screen === 'chat') $('#question').value = draft = text.slice(0, 750);
}
let busy = false;
async function send(q) {
  q = (q || $('#question')?.value || '').trim();
  if (!q || busy) return;
  busy = true;
  draft = '';
  try {
    const data={question:q,private:get('private',true),thread_id:'session',transparency:get('trace',false),lang:get('lang','en')};
    if(screen==='chat')refresh();
    const notify=msg=>{if(screen==='chat'&&$('#pendingChat'))$('#pendingChat').textContent=msg.split('\n').slice(-1)[0]};
    const {text}=chatEnabled() ? await askOnline(data,notify) : await DG_LOCAL('/api/chat',{body:JSON.stringify(data)});
    chat.push({ q, text });
    chat = chat.slice(-16);
    if (get('keep', false)) put('history', [{ q, text }, ...get('history', [])].slice(0, 25));
  } finally {
    busy = false;
    if(screen==='chat')refresh();
  }
}
Object.assign(act, {
  send,
  newchat: () => {
    if(busy)return toast('Wait for the current answer to finish.');
    forgetConversation();
    chat = [];
    draft = '';
    refresh();
  },
  sample: (i) => send(['I’m feeling anxious about my future.', 'Quran 13:28', 'Hadith about patience'][i]),
  chatlog: () =>
    modal(
      'Chat history',
      row('keep', 'history', 'Save on this device', sw(get('keep', false)), false) +
        list(...get('history', []).map((x, i) => row('old ' + i, 'message-circle', esc(x.q.slice(0, 55))))) +
        '<p class="notice">History is opt-in and keeps the last 25 questions. Turning it off clears saved questions.</p>',
    ),
  keep: () => {
    put('keep', !get('keep', false));
    if (!get('keep')) put('history', []);
    act.chatlog();
  },
  old: (i) => {
    chat = [get('history')[i]];
    refresh();
  },
  scan: () => {
    scan = 1;
    go('quote');
  },
  mic: () => {
    if (!APP) return toast('Use the microphone on your phone keyboard.');
    modal(
      'Voice input',
      '<p>Your phone’s speech app may use its own network services. Review the text before sending.</p>' +
        btn('dictate', 'Open speech input', 'mic'),
    );
  },
  dictate: () => {
    closeSheet();
    APP.dictate(get('lang', 'en'));
  },
});
const clean = (t) =>
  t
    .normalize('NFKC')
    .toLowerCase()
    .replace(/[\u064b-\u065f\u0670\u06d6-\u06ed\u0640]/g, '')
    .replace(/[إأآٱ]/g, 'ا')
    .replace(/[^\p{L}\p{N}\p{M}]+/gu, ' ')
    .trim();
function checkText(input) {
  const lang = /[\u0600-\u06ff]/.test(input) ? 'ar' : /[\u0980-\u09ff]/.test(input) ? 'bn' : 'en';
  const raw = input.trim(),
    norm = clean(raw),
    words = new Set(norm.split(' '));
  if (!norm) return null;
  let best = null,
    score = 0;
  function test(text, ref) {
    if (!text) return;
    const t = clean(text);
    let value = 0;
    if (text.trim() === raw) value = 1;
    else if (norm === t) value = 0.99;
    else if (words.size >= 3) {
      if ((' ' + t + ' ').includes(' ' + norm + ' ')) value = 0.96;
      else {
        const pool = new Set(t.split(' '));
        let hit = 0;
        for (let w of words) if (pool.has(w)) hit++;
        if (hit >= 3 && hit / words.size >= 0.62) value = (2 * hit) / (pool.size + words.size);
      }
    }
    if (value >= 0.59 && value > score) {
      best = { ref, text, lang, exact: value === 1 };
      score = value;
    }
  }
  for (const c of Q)
    for (const [v, ar, en] of c.verses)
      test(lang === 'ar' ? ar : lang === 'bn' ? Bn[c.n]?.[v - 1]?.text : en, c.n + ':' + v);
  if (lang !== 'bn') H.forEach((h, i) => test(lang === 'ar' ? h.arabic : h.text, 'h' + i));
  return best;
}
function resultView() {
  if (!match)
    return match === false
      ? '<div class="result">No close match in this collection. This alone cannot establish authenticity.</div>'
      : '';
  const { ref, text, exact, lang } = match,
    h = ref[0] === 'h' ? H[+ref.slice(1)] : null;
  const name = h ? h.collection : Q[split(ref)[0] - 1].name;
  const source = h ? 'Hadith ' + h.number : 'Quran ' + ref;
  return `<article class="result"><span class="badge ${exact ? '' : 'amber'}">${ic(exact ? 'badge-check' : 'info')} ${exact ? 'Exact text match' : 'Similar wording'}</span><h1>${esc(name)}</h1><b>${esc(source)}</b><div><i>${h ? esc(h.grade) : { ar: 'Tanzil', bn: 'Dr. Abu Bakr Muhammad Zakaria', en: 'Saheeh International' }[lang]}</i></div>
 <details ${h ? 'open' : ''}><summary>Compare original text</summary><p dir="auto">${esc(text)}</p></details>${h ? '' : '<hr><div class="flex">' + bookmark(ref) + b('read ' + ref, 'Open in Quran →', 'link') + '</div>'}</article>`;
}
views.quote =
  () => `<div class="between">${icon('back', 'arrow-left', 'Back')}</div>${titlebar('Check a quote', false, icon('matchlog', 'history', 'Recent matches'))}
 <div class="banner find"><h2>Search your<br>verified collection</h2></div>${tabs(['Paste text', 'Scan image'], scan, 'scanmode')}
 ${
   scan
     ? `<p class="sub">Choose a cropped, clear screenshot. Review the scanned words before checking.</p><label>Text language<select id="ocrLang">${opt(
         [
           ['eng', 'English'],
           ['ara', 'Arabic'],
           ['ben', 'বাংলা'],
         ],
         scanLanguage,
       )}</select></label><input type="file" id="scan" accept="image/*"><p id="status" class="sub"></p>`
     : ''
 }
 <textarea rows="3" id="quoteInput" dir="auto" maxlength="2500" placeholder="Type or paste a quotation…">${esc(query)}</textarea><div class="stack">${btn('check', 'Check reference', 'search')}</div><div id="result">${resultView()}</div><p class="notice">Matches are limited to sources in DeenGuide. Bangla search covers the Quran.</p>`;
let recent = [];
Object.assign(act, {
  scanmode: (i) => {
    scan = +i;
    refresh();
  },
  check: async () => {
    if (matching) return;
    query = $('#quoteInput').value.trim();
    if (!query) return toast('Enter some text first.');
    const original = query;
    matching = true;
    $('#result').innerHTML = '<p class="notice">Checking the local collection…</p>';
    await new Promise((r) => setTimeout(r, 30));
    try {
      if (query !== original) return;
      match = checkText(query) || false;
      if (match) recent = [{ ...match, input: query }, ...recent].slice(0, 10);
      if (screen === 'quote') {
        $('#result').innerHTML = resultView();
        $('#result').scrollIntoView({ block: 'nearest' });
      }
    } finally {
      matching = false;
    }
  },
  matchlog: () =>
    modal(
      'Recent matches',
      recent.length
        ? list(...recent.map((m, i) => row('recent ' + i, 'history', esc(m.text.slice(0, 62)))))
        : '<p>Matches appear here during this session.</p>',
    ),
  recent: (i) => {
    match = recent[i];
    query = match.input;
    refresh();
  },
});
document.addEventListener('change', async (e) => {
  if (e.target.id !== 'scan' || !e.target.files[0]) return;
  const status = $('#status'),
    input = e.target,
    rev = revision;
  let worker;
  try {
    input.disabled = true;
    let file = input.files[0];
    if (file.size > 12e6) throw Error('size');
    scanLanguage = $('#ocrLang').value;
    status.textContent = 'Reading locally…';
    const img = await createImageBitmap(file),
      scale = Math.min(2, 1900 / Math.max(img.width, img.height)),
      canvas = document.createElement('canvas');
    canvas.width = img.width * scale;
    canvas.height = img.height * scale;
    let ctx = canvas.getContext('2d');
    ctx.fillStyle = 'white';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
    img.close();
    const root = new URL('ocr/', location.href).href;
    worker = await Tesseract.createWorker(scanLanguage, 1, {
      workerPath: root + 'worker.min.js',
      corePath: root + 'tesseract-core-lstm.wasm.js',
      langPath: root.slice(0, -1),
      workerBlobURL: false,
      cacheMethod: 'none',
      logger: (m) => {
        if (m.status === 'recognizing text')
          status.textContent = 'Reading… ' + Math.round(m.progress * 100) + '%';
      },
    });
    const out = await worker.recognize(canvas);
    if (rev !== revision) return;
    query = $('#quoteInput').value = out.data.text.trim().slice(0, 2500);
    match = null;
    $('#result').innerHTML = '';
    status.textContent = query
      ? 'Review and correct the text below.'
      : 'No text detected. Try a clearer crop.';
  } catch {
    status.textContent = 'Unable to read this image. Try a smaller image or paste the text.';
  } finally {
    worker?.terminate();
    input.disabled = false;
    input.value = '';
  }
});

// Profile, daily study, reading plan, reflections and study tools
function editProfile() {
  modal(
    'Edit profile',
    `<label>Your name<input id="nickname" maxlength="38" value="${esc(get('name', ''))}" placeholder="Enter your name"></label><label>Daily goal in verses<input id="goal" type="number" min="1" max="999" value="${get('goal', 20)}"></label>${btn('profileSave', 'Save changes')}`,
  );
}
function prefs() {
  return list(
    row('lang', 'languages', 'Chat language', get('lang', 'en') === 'bn' ? 'বাংলা' : 'English'),
    row('theme', 'moon', 'Dark mode', sw(get('theme') === 'dark'), false),
    row('alert all', 'bell', 'Prayer reminders', sw(alerts.size > 0), false),
  );
}
views.profile = () => {
  let name = get('name', 'Guest'),
    initials = name
      .split(/\s+/)
      .slice(0, 2)
      .map((x) => Array.from(x)[0])
      .join('')
      .toUpperCase(),
    count = getDay('reads').length,
    goal = get('goal', 20);
  return `<div class="profile">${brand}${titlebar('Profile', false, icon('go settings', 'settings', 'Settings'))}<div class="flex"><span class="avatar">${esc(initials)}</span><div class="grow"><h2>${esc(name)}</h2>${b('edit', ic('pencil-line') + ' Edit profile')}</div></div></div>
 ${b('edit', '<h2>Reading goal</h2><div>' + count + ' of ' + goal + ' verses</div><span class="track"><i style="width:' + Math.min(100, count / goal) + '%"></i></span>', 'banner gold')}
 <h2>My library</h2>${list(row('go saved', 'bookmark', 'Bookmarks'), row('memory ' + lr.s + ':' + lr.a, 'layers', 'Memorization'), row('go plan', 'calendar-days', 'Learning plans'), row('unlock', 'notebook-pen', 'Private journal ' + ic('lock-keyhole')), row('go downloads', 'download', 'Offline downloads'))}
 <h2>Preferences</h2>${prefs()}<div class="notice">${b('go settings', 'Settings & credits', 'link')}</div>`;
};
// Only the native updater can select a repository, download a file or invoke Android.
const releaseUI={installed:'3.1', enabled:false, unsupported:false, queued:null};
function updateSettings(){
  return '<h2>App updates</h2>'+list(
    row('checkVersion','refresh-cw','Check for updates','v'+esc(releaseUI.installed)),
    row('updateAlerts','bell','Update notifications',sw(releaseUI.enabled),false)
  );
}
function updateCommand(command){
  if(!APP?.updateAction||releaseUI.unsupported){
    toast('Updates are available in the signed Android app.');
    return;
  }
  APP.updateAction(command);
}
Object.assign(act,{
  checkVersion:()=>updateCommand('check'),
  updateAlerts:()=>updateCommand(releaseUI.enabled?'disable':'enable'),
  getVersion:()=>updateCommand('download'),
  approveInstall:()=>updateCommand('allow'),
  snoozeVersion:()=>{updateCommand('later');closeSheet();toast('Reminder postponed for 24 hours.');},
  cancelUpdate:()=>{updateCommand('cancel');closeSheet();},
  enableUpdates:()=>{closeSheet();updateCommand('enable');},
  skipUpdates:()=>{closeSheet();updateCommand('disable');}
});
function promptForUpdates(){
  if(!APP?.updateAction || releaseUI.unsupported || sheet.open || !get('welcome',0)
     || get('update_prompt',false) || !document.hasFocus() || screen==='journal')return;
  put('update_prompt',true);
  if(!releaseUI.enabled)modal('Update notifications',
    `<section class="updatePanel"><div class="updateMark">${ic('bell-ring')}</div><p>Get a notification when a new DeenGuide version is available. You choose when to download and install it.</p><div class="stack">${btn('enableUpdates','Enable notifications','bell')+btn('skipUpdates','Not now',null,'ghost')}</div></section>`);
}
function deferredUpdate(){
  if(sheet.open || document.hidden || screen==='journal')return;
  if(releaseUI.queued){
    const item=releaseUI.queued;releaseUI.queued=null;
    window.updateEvent(item);
  }else promptForUpdates();
}
sheet.addEventListener('close',()=>setTimeout(deferredUpdate,200));
document.addEventListener('visibilitychange',()=>{if(!document.hidden)setTimeout(deferredUpdate,350)});
window.updateEvent=(e)=>{
  if(!e || !e.state)return;
  releaseUI.installed=e.installed||releaseUI.installed;
  releaseUI.enabled=!!e.notifications;
  if(e.state==='unsupported')releaseUI.unsupported=true;
  const box=$('#updateControls');
  if(box)box.innerHTML=updateSettings();
  const info=$('#installedVersion');
  if(info)info.textContent=releaseUI.installed;
  const inside=sheet.open && !!$('#updatePanel');
  if(e.state==='settings'||e.state==='unsupported'){
    if(e.state==='settings')setTimeout(promptForUpdates,700);
    return;
  }
  if(e.state==='cancelled'){if(inside)closeSheet();return;}
  if(e.state==='automatic'&&(sheet.open||document.hidden||screen==='journal')){
    releaseUI.queued=e;return;
  }
  if(e.state==='progress'){
    const meter=$('#updateProgress');
    if(meter){meter.value=e.percent;$('#updatePercent').textContent=e.percent+'%';}
    return;
  }
  if((e.state==='verifying'||e.state==='current')&&!inside)return;
  const version=esc(e.version), size=(Number(e.size||0)/1048576).toFixed(1);
  const show=(title,body)=>modal(title,`<section id="updatePanel" class="updatePanel" aria-live="polite">${body}</section>`);
  const stack=(...actions)=>'<div class="stack">'+actions.join('')+'</div>';
  const done=btn('close','Close',null,'ghost');
  const mark=name=>'<div class="updateMark">'+ic(name)+'</div>';
  switch(e.state){
    case 'checking':
      show('Checking for updates',mark('refresh-cw')+'<p>Checking GitHub for the latest release…</p>');break;
    case 'current':
      show('You’re up to date',mark('circle-check')+'<p>DeenGuide '+esc(releaseUI.installed)+' is the latest version.</p>'+stack(done));break;
    case 'available':case 'automatic':
      releaseUI.queued=null;
      show('Update available',`<div class="updateHero"><div class="cap">DeenGuide Plus</div><h2>Version ${version}</h2><div>${size} MB · Installed ${esc(releaseUI.installed)}</div></div>
        <h3>What’s new</h3><div class="updateNotes">${esc(e.notes||'A new version of DeenGuide is ready.')}</div>
        <div class="updateTrust">${ic('shield-check')}<span>We’ll verify the app signature before Android asks you to install.</span></div>
        ${stack(btn('getVersion','Update now','download'),btn('snoozeVersion','Remind me later',null,'ghost'))}`);break;
    case 'downloading':
      show('Downloading update',`<div class="between"><b>Version ${version}</b><b id="updatePercent">0%</b></div><progress id="updateProgress" max="100" value="0"></progress><small>${size} MB · Keep DeenGuide open.</small>${stack(btn('cancelUpdate','Cancel download',null,'ghost'))}`);break;
    case 'verifying':
      show('Verifying update',mark('shield-check')+'<p>Checking the package, version and signing certificate…</p>');break;
    case 'permission':
      show('Allow installation',mark('shield-check')+'<p>Android needs permission to install this verified update. Turn on “Allow from this source” for DeenGuide, then come back to confirm.</p>'+stack(btn('approveInstall','Open Android settings','settings'),done));break;
    case 'ready':
      show('Ready to install',mark('shield-check')+`<p>Version ${version} passed verification. Choose Update in the Android installer. Your existing app data stays in place.</p>`+stack(btn('getVersion','Open installer','download'),done));break;
    case 'error':
      show('Update unavailable',mark('triangle-alert')+'<p>'+esc(e.message)+'</p>'+stack(btn('checkVersion','Check again','refresh-cw'),done));break;
  }
};

views.settings = () =>
  titlebar('Settings') +
  brand +
  '<h2>Preferences</h2>' +
  prefs() +
  '<section id="updateControls">'+updateSettings()+'</section>' +
  '<h2>Reading & privacy</h2>' +
  list(
    row('reading', 'book-open', 'Reading preferences'),
    row('place', 'map-pin', 'Prayer settings', esc(locationPref.city)),
    row('chatlog', 'history', 'Chat history', get('keep', false) ? 'On' : 'Off'),
    row('reminders','bell','Daily reminders'),
    row('assistant','ask','Chat options',chatEnabled()?'Online':'Offline'),
    row('about','info','Before you begin'),
    row('go legal', 'file-text', 'Sources & licences'),
  ) +
  '<p class="notice">DeenGuide Plus <span id="installedVersion">'+esc(releaseUI.installed)+'</span> · Local source search<br>No paid provider or account required.</p>';
views.legal = () =>
  titlebar('Sources') +
  `<div class="stack"><article class="panel">Arabic text © Tanzil Project, simple script. <a href="https://tanzil.net/">tanzil.net</a> · English translation by Saheeh International. Bangla by Dr. Abu Bakr Muhammad Zakaria, <a href="https://quranenc.com/en/browse/bengali_zakaria">QuranEnc</a> 1.1.1. Bangla pronunciation adapted from Khalid Hassan’s al_quran. Approximate reading aid, checked for coverage and edited for alignment. Audio from EveryAyah. Prayer calculations by Batoul Apps.</article>
${list(...['legal/THIRD_PARTY_NOTICES.md', 'legal/LICENSE', 'SOURCES.txt', 'Adhan-LICENSE.txt', 'QuranJSON-LICENSE.txt', 'legal/lucide-static.txt', 'legal/tesseract.txt', 'legal/tesseract.js-core.txt', 'legal/inter.txt', 'legal/source-serif-4.txt', 'legal/al_quran-MIT.txt', 'legal/NOTICE.txt'].map((x) => row('notice ' + x, 'file-text', x.split('/').pop())))}</div>`;
Object.assign(act, {
  edit: editProfile,
  profileSave: () => {
    let g = Number($('#goal').value);
    if (!Number.isInteger(g) || g < 1 || g > 999) {
      $('#goal').focus();
      return;
    }
    put('goal', g);
    put('name', $('#nickname').value.trim() || 'Guest');
    refresh();
  },
  lang: () =>
    modal(
      'Chat language',
      list(row('language en', 'languages', 'English'), row('language bn', 'languages', 'বাংলা')) +
        '<p class="sub">Changes chat introductions and study notes. Choose Quran translations in Reading preferences.</p>',
    ),
  language: (v) => {
    put('lang', v);
    refresh();
  },
  unlock: () => {
    reflectionSource=null;
    if (APP) APP.unlock();
    else go('journal');
  },
  notice: async (path) => {
    let text = await (await fetch(path)).text();
    modal('Credits & terms', '<div class="scroll sub">' + esc(text) + '</div>');
  },
});
let reflectionSource=null;
views.journal = () =>
  titlebar('Private journal') +
  `<p class="sub">Stored in this app on this device. Uninstalling clears your entries.</p>${reflectionSource?'<blockquote>'+esc(reflectionSource.title)+'<p>'+esc(reflectionSource.en)+'</p></blockquote>':''}<label>Mood<select id="journalMood">${opt([['','Optional'],...moods.map(v=>[v,v])],'')}</select></label><textarea rows="4" maxlength="6000" id="entry"  placeholder="What’s on your mind?"></textarea>${btn('journalSave', 'Save reflection', 'notebook-pen')}<div class="stack">${get(
    'journal',
    [],
  )
    .map(
      (note) =>
        `<article class="panel"><div class="between"><small>${esc(note.at)}</small>${icon('deleteNote ' + note.id, 'trash-2', 'Delete entry')}</div><b>${esc(note.m)}</b>${note.r?'<blockquote>'+esc(note.r.title)+'<br>'+esc(note.r.en)+'</blockquote>':''}<p class="scroll">${esc(note.t)}</p></article>`,
    )
    .join('')}</div>`;
Object.assign(act, {
  journalSave: () => {
    let text = $('#entry').value.trim();
    if (!text) return toast('Write a reflection first.');
    put('journal', [{ id: Date.now(), at: new Date().toLocaleDateString(), t: text, m:$('#journalMood').value, r:reflectionSource }, ...get('journal', [])]);
    reflectionSource=null;
    refresh();
  },
  deleteNote: (id) => modal('Delete this reflection?', btn('deleteYes ' + id, 'Delete', 'trash-2')),
  deleteYes: (id) => {
    put(
      'journal',
      get('journal', []).filter((x) => x.id != id),
    );
    refresh();
  },
});
views.plan = () =>
  titlebar('Learning plans') +
  list(
    row('go stories', 'book-open', 'Quran & Hadith stories', '125'),
    row('go quiz', 'trophy', 'Practice quiz'),
    row('memory ' + lr.s + ':' + lr.a, 'layers', 'Memorization'),
  ) +
  '<h2>Seven days of reflection</h2><p class="sub">Read one passage each day. Mark it when you finish.</p>' +
  list(
    ...['1:1', '2:152', '13:28', '2:153', '94:5', '14:7', '39:53'].map((ref, i) =>
      row(
        'read ' + ref,
        get('learned', []).includes(ref) ? 'bookmark-check' : 'book-open',
        'Day ' + (i + 1),
        'Quran ' + ref,
      ),
    ),
  );
const LIFE_CHAPTERS={
  "life_nuh": [
    {
      "title": "A call that lasted generations",
      "refs": [
        "29:14-15"
      ],
      "body": "Nuh lived among his people for a thousand years less fifty. The Quran tells us how long he stayed with them. To understand what those years were like, listen to the account he gave his Lord."
    },
    {
      "title": "In public and in private",
      "refs": [
        "71:1-28"
      ],
      "body": "Nuh called his people by night and by day. Some put their fingers in their ears and wrapped themselves in their clothes. He tried speaking openly and then quietly, one to one. He urged them to seek forgiveness and to consider the rain, the gardens and the stages of their own creation. Still, their leaders urged them to hold on to their idols."
    },
    {
      "title": "The ship on dry land",
      "refs": [
        "11:25-48"
      ],
      "body": "The leaders looked down on the people who believed. Nuh refused to drive those believers away. When Allah told him that no more would believe, He instructed him to build a ship under His care. The leaders passed by and mocked him as he worked. Then the water came, and Nuh took aboard the believers and those of his family whom Allah had spared."
    },
    {
      "title": "A father calls across the waves",
      "refs": [
        "11:25-48"
      ],
      "body": "Nuh called to his son to come aboard. His son thought a mountain would shelter him. A wave came between them, and he drowned. When the ship came to rest on Judi, Nuh asked his Lord about his son. Allah corrected him, and Nuh sought refuge from asking about what he did not know. He was told to leave the ship in peace, with blessings for him and for communities that would come after him."
    }
  ],
  "life_yusuf": [
    {
      "title": "A dream and a well",
      "refs": [
        "12:4-20"
      ],
      "body": "Yusuf told his father about eleven stars, the sun and the moon bowing before him. Yaqub warned him to keep the dream from his brothers. They resented the love their father showed him and left him in a well. That evening they brought home a shirt stained with false blood. A passing caravan found Yusuf, and he was sold for a small price."
    },
    {
      "title": "A choice behind closed doors",
      "refs": [
        "12:21-35"
      ],
      "body": "In Egypt, the man who bought Yusuf asked his wife to treat him well. Years later she locked the doors and tried to seduce him. Yusuf sought Allah’s protection and raced for the door. His shirt tore from behind, evidence that he had been running away. Under continued pressure, he prayed that he would prefer prison to what they were asking of him."
    },
    {
      "title": "The prisoner who could plan for a famine",
      "refs": [
        "12:36-57"
      ],
      "body": "Two prisoners brought Yusuf their dreams. He spoke to them about worshipping Allah alone and explained what each dream meant. Years later, the prisoner who had gone free remembered him when the king needed a dream explained. Yusuf described seven productive years followed by seven hard ones. He advised leaving most of the grain in its ears to preserve it."
    },
    {
      "title": "His name is cleared",
      "refs": [
        "12:36-57"
      ],
      "body": "When the king sent for him, Yusuf first asked for an inquiry into what had happened with the women. The wife of his former master acknowledged the truth. The king offered Yusuf a position of trust, and Yusuf asked to oversee the storehouses of the land."
    },
    {
      "title": "His brothers at his door",
      "refs": [
        "12:58-93"
      ],
      "body": "The brothers came for provisions. Yusuf knew them, but they did not recognise him. On their next visit he drew his brother close and told him who he was. When a royal cup was found in that brother’s bag, he stayed behind. Back home, Yaqub grieved deeply, yet he sent his sons out again and urged them never to lose hope in Allah’s mercy."
    },
    {
      "title": "The meaning of the dream",
      "refs": [
        "12:58-93",
        "12:94-101"
      ],
      "body": "On their return, Yusuf finally revealed who he was. His brothers admitted their wrong, and he offered forgiveness. He sent his shirt to his father, whose sight returned. When the family gathered in Egypt and bowed before Yusuf, he recognised the dream of his childhood. His prayer turned from what he had been given to how he hoped to leave this world, in submission to Allah and in the company of the righteous."
    }
  ],
  "life_dawud": [
    {
      "title": "The battle that changed his life",
      "refs": [
        "2:246-251"
      ],
      "body": "The Children of Israel asked their prophet for a king to lead them. Many questioned the choice of Talut, and a test at a river thinned the army. Those who stood firm asked Allah for patience and steady feet. In the battle Dawud killed Jalut. Allah gave Dawud kingship and wisdom and taught him what He willed."
    },
    {
      "title": "A king at worship",
      "refs": [
        "38:17-20",
        "17:55"
      ],
      "body": "Dawud often turned back to Allah. In the evening and at sunrise the mountains joined him in glorifying their Lord, and the birds gathered too. Allah gave him the Zabur, strengthened his kingdom and granted him wisdom and the ability to speak decisively."
    },
    {
      "title": "The work of his hands",
      "refs": [
        "34:10-11"
      ],
      "body": "Allah softened iron for Dawud and instructed him to make full coats of armour, carefully measuring the links. The account moves from the mountains and birds to the small details of a craft, and ends with a command to do good."
    },
    {
      "title": "Two men climb the wall",
      "refs": [
        "38:21-26"
      ],
      "body": "Dawud was alarmed when two disputants entered his sanctuary over the wall. One said that his companion owned ninety-nine ewes and wanted his only ewe as well. Dawud spoke against the demand. Then he recognised a test, sought forgiveness and bowed down. Allah forgave him and charged him to judge people fairly, guarding against personal desire."
    },
    {
      "title": "Father and son hear a case",
      "refs": [
        "21:78-79"
      ],
      "body": "Sheep had strayed into a field at night. Dawud and his son Sulaiman both considered the case. Allah granted Sulaiman understanding of this particular dispute and honoured both father and son with judgement and knowledge."
    }
  ],
  "life_sulaiman": [
    {
      "title": "Learning beside Dawud",
      "refs": [
        "21:78-79",
        "27:15-19"
      ],
      "body": "Sulaiman and his father Dawud heard a dispute about sheep that had entered a field at night. Allah granted Sulaiman insight into the case. Both had received knowledge, and both thanked Allah. Sulaiman succeeded Dawud and spoke of the remarkable gift of understanding the speech of birds."
    },
    {
      "title": "A voice in the valley",
      "refs": [
        "27:15-19"
      ],
      "body": "As the armies of jinn, people and birds approached a valley, an ant warned the others to enter their homes before the army unwittingly crushed them. Sulaiman smiled at what he heard. He asked Allah to help him be grateful for the blessings given to him and his parents, and to do deeds pleasing to Him."
    },
    {
      "title": "The missing hoopoe",
      "refs": [
        "27:20-44"
      ],
      "body": "While inspecting the birds, Sulaiman noticed that the hoopoe was absent. It returned with news of a woman ruling Saba, a magnificent throne and a people who worshipped the sun. Sulaiman sent a letter to test the report. The queen consulted her advisers and sent a gift. Sulaiman declined it, explaining that what Allah had given him was better."
    },
    {
      "title": "The queen arrives",
      "refs": [
        "27:20-44"
      ],
      "body": "Before the queen arrived, her throne was brought to Sulaiman. He saw this as a test of gratitude. The throne was altered, and the queen was asked whether hers looked like it. Later she mistook a smooth glass floor for water. On learning what it was, she acknowledged her wrong and submitted with Sulaiman to Allah, Lord of all worlds."
    },
    {
      "title": "A prayer and a kingdom",
      "refs": [
        "38:30-40",
        "34:12-14"
      ],
      "body": "The Quran describes a test after which Sulaiman turned back to Allah. He asked for forgiveness and a kingdom unlike any that would follow. By Allah’s permission the wind travelled at his command and the jinn made great structures, basins and cooking pots. The family of Dawud was called to show gratitude through its work."
    },
    {
      "title": "The staff gives way",
      "refs": [
        "34:12-14"
      ],
      "body": "When Sulaiman died, the jinn continued their labour. A creature of the earth ate away at his staff. Only when he fell did they realise what had happened. Had they known the unseen, they would never have continued in that exhausting work."
    }
  ]
};
let storyFilterIndex = 0, storyQuery = '', storyData;
const groups = ['All', 'Life stories', 'Prophets', 'Quranic narratives', 'Hadith stories'];
function storyRows() {
  const rows = [];
  stories.forEach((st,i) => {
    if (storyFilterIndex && (storyFilterIndex === 1 ? !st.id.startsWith('life_') : st.group !== groups[storyFilterIndex])) return;
    if (![st.title, st.summary, ...(st.themes||[])].join(' ').toLowerCase().includes(storyQuery.toLowerCase().trim())) return;
    rows.push(row('story '+i,'book-open',esc(st.title)));
  });
  return rows.length ? '<p class="sub">'+rows.length+' '+(rows.length===1?'story':'stories')+'</p>'+list(...rows) : '<p>No matching stories. Try a different search or filter.</p>';
}
views.stories = () => titlebar('Stories') +
  '<div class="chips">'+groups.map((g,i)=>b('group '+i,g,i===storyFilterIndex?'on':'')).join('')+'</div>'+
  '<input type="search" id="storyFilter" value="'+esc(storyQuery)+'" placeholder="Search stories or themes…"><section id="storyResults">'+storyRows()+'</section>';
act.group = i => {storyFilterIndex=+i;change('stories')};
document.addEventListener('input', e=>{
  if(e.target.id==='storyFilter'){storyQuery=e.target.value;$('#storyResults').innerHTML=storyRows()}
});
act.story = async i => {
  storyData = await DG_LOCAL('/api/story/'+encodeURIComponent(stories[i].id));
  go('story');
};
views.story = () => titlebar('Story') + `<h2>${esc(storyData.title)}</h2><p class="sub">${storyData.themes.map(esc).join(' · ')}</p><article class="panel scroll">${esc(storyData.summary)}</article>` +
  (LIFE_CHAPTERS[storyData.id]||[]).map(c=>`<h2>${esc(c.title)}</h2><p>${esc(c.body)}</p><div class="chips">${c.refs.map(ref=>b('read '+ref.split('-')[0],'Quran '+esc(ref))).join('')}</div>`).join('') +
  '<h2>Sources</h2><div class="stack">'+ storyData.passages.map(p=>`<article class="panel">${row('read '+p.quran.split('-')[0],'book-open',esc(p.title),esc(p.quran))}<details><summary>Read passage</summary>${p.verses.map(v=>`<div class="between"><b>${p.quran.split(':')[0]}:${v.a}</b>${icon('play '+p.quran.split(':')[0]+':'+v.a,'circle-play','Listen')}</div><div class="ar">${esc(v.ar)}</div><p>${esc(v.en)}</p>`).join('')}</details></article>`).join('') +
  storyData.hadith.map(h=>`<article class="panel"><b>${esc(h.title)}</b><div class="ar">${esc(h.arabic)}</div><p>${esc(h.en)}</p></article>`).join('')+'</div>';

let quiz=[], qi=0, score=0, answer=null, attempts=[], category='mixed', loadingQuiz=false;
const quizTypes={mixed:'Mixed',quran:'Quran',hadith:'Hadith',basics:'Islamic basics'};
const lengths=[5,10,15];
const quizLength=()=>get('quiz_length',10);
const quizHome=()=>{
  const history=get('quiz',[]);
  const best=Math.round(100*history.reduce((best,r)=>Math.max(best,r.s/r.t),0));
  return titlebar('Quiz',stack.length>0,icon('results','history','Quiz history'))+
    `<section class="quizHero"><div class="cap">Practice quiz</div><h2>${history.length?'Best score · '+best+'%':'Test your knowledge'}</h2><div>${history.length?history.length+' completed · Last score '+history[history.length-1].s+'/'+history[history.length-1].t:'Get feedback after each answer.'}</div></section>
    <h2>Questions</h2>${tabs(lengths,lengths.indexOf(quizLength()),'qlen')}
    <h2>Choose a topic</h2>`+
    list(...Object.keys(quizTypes).map((k,i)=>row('quiz '+k,['trophy','book-open','message-circle','layers'][i],quizTypes[k])));
};
views.quiz=()=>{
  if(!quiz.length)return quizHome();
  const header=titlebar(quizTypes[category],false,icon('quitQuiz','x','Leave quiz'));
  if(qi===quiz.length){
    return header+`<div class="quizHero"><div class="cap">Quiz complete</div><h2>Score · ${score} / ${qi}</h2>${score===qi?'Every answer correct!':'Review the answers below.'}</div>
      <div class="actions">${btn('quiz '+category,'Play again','repeat')+btn('resetQuiz','All topics',null,'ghost')}</div>`+
      quiz.map((q,i)=>q.answer===attempts[i]?'':`<article class="panel"><b>${i+1}. ${esc(q.prompt)}</b><p>${esc(q.body)}</p><p>Your answer · ${esc(q.choices[attempts[i]])}</p><b>Correct · ${esc(q.choices[q.answer])}</b><p>${esc(q.explanation)}</p></article>`).join('');
  }
  const q=quiz[qi];
  const done=answer!==null;
  return header+`<div class="between"><span>Question ${qi+1} / ${quiz.length}</span><span>Score · ${score}</span></div>
    <div class="track"><i style="width:${100*(qi+Number(done))/quiz.length}%"></i></div>
    <h2>${esc(q.prompt)}</h2>${q.arabic?'<div class="ar">'+esc(q.arabic)+'</div>':''}${q.body?'<p>'+esc(q.body)+'</p>':''}
    <div class="stack">${q.choices.map((v,j)=>`<button type="button" class="panel choice ${!done?'':j===q.answer?'correct':answer===j?'wrong':''}" data-act="answer ${j}" ${done?'disabled':''}><b>${done&&j===q.answer?'✓':done&&j===answer?'✕':'ABCD'[j]}</b><span>${esc(v)}</span></button>`).join('')}
    ${done?`<article id="why" aria-live="polite" class="panel"><b>${answer===q.answer?'Correct!':'Correct answer · '+esc(q.choices[q.answer])}</b><p>${esc(q.explanation)}</p>${btn('next',qi+1===quiz.length?'See score':'Next question','arrow-right')}</article>`:''}</div>`;
};
Object.assign(act,{
  results:()=>modal('Quiz history',get('quiz',[]).length?get('quiz',[]).reverse().map(x=>`<div class="row"><span class="grow">${esc(quizTypes[x.kind]||'Practice')}<small>${esc(x.d)}</small></span><b>${x.s} / ${x.t}</b></div>`).join(''):'Complete a quiz to see your scores here.'),
  qlen:i=>{put('quiz_length',lengths[i]);refresh()},
  quiz:async kind=>{
    if(loadingQuiz)return;
    loadingQuiz=true;
    try{
      const round=await DG_LOCAL('/api/quiz?category='+kind+'&n='+quizLength());
      if(!round.length)return toast('No questions available.');
      quiz=round;category=kind;qi=score=0;answer=null;attempts=[];
      if(screen==='quiz')change('quiz');
    }finally{loadingQuiz=false}
  },
  answer:j=>{
    if(answer!==null||!quiz[qi])return;
    answer=+j;attempts.push(answer);
    if(answer===quiz[qi].answer)score++;
    refresh();$('#why').scrollIntoView({block:'nearest'});
  },
  next:()=>{
    if(answer===null||!quiz[qi])return;
    qi++;answer=null;
    if(qi===quiz.length)put('quiz',[...get('quiz',[]),{s:score,t:qi,d:dateKey(),kind:category}].slice(-100));
    change('quiz');
  },
  quitQuiz:()=>qi===quiz.length?act.resetQuiz():modal('Leave this quiz?',btn('resetQuiz','Discard this round')+btn('close','Keep playing',null,'ghost')),
  resetQuiz:()=>{quiz=[];qi=score=0;attempts=[];answer=null;change('quiz')}
});
const moods = ['Calm', 'Anxious', 'Sad', 'Grateful', 'Lonely', 'Hopeful'],
  moodRefs = ['13:28', '13:28', '12:86', '14:7', '2:186', '39:53'];
views.feel = () =>
  titlebar('How are you feeling?') +
  `<p>Choose a feeling for a reflection.</p><div class="moods">${moods.map((m, i) => b('mood ' + i, ic(['smile', 'meh', 'frown', 'sun', 'wind', 'heart'][i]) + m, i === chosen ? 'on' : '')).join('')}</div>
 ${b('read ' + moodRefs[chosen], '<div><h1>' + ['Finding calm', 'Finding calm', 'In sadness', 'Gratitude', 'Connection', 'Hope'][chosen] + '</h1>Quran ' + moodRefs[chosen] + '</div><span class="round">' + ic('arrow-right') + '</span>', 'banner scenic')}
 ${list(row('explore', 'book-open', 'Explore verses'), row('go duas', 'heart', 'Read a dua'), row('unlock', 'notebook-pen', 'Write privately', ic('lock-keyhole')))}<p class="notice">Your journal stays on this device.</p>`;
act.mood = (i) => {
  chosen = +i;
  refresh();
};
act.explore = () => {
  go('chat');
  send(['13:28', 'I feel anxious', 'I feel sad', 'I feel grateful', 'I am lonely', '39:53'][chosen]);
};
views.today = () => {
  const times = timetable(prayerDay());
  let i = times.findIndex((t) => t > Date.now());
  let time = i < 0 ? timetable(prayerDay(1))[0] : times[i];
  if (i < 0) i = 0;
  return `<div class="between">${brand}${icon('go times', 'bell', 'Prayer times')}</div><h2>Assalamu Alaikum${get('name', 'Guest') === 'Guest' ? '' : ', ' + esc(get('name').split(' ')[0])}</h2><p class="sub">${ic('map-pin')} ${esc(locationPref.city)}</p>
 ${b('go times', '<div class="cap">Next prayer</div><h1>' + prayerNames[i] + '</h1><h2>' + clock(time) + '</h2><hr><div class="between tiny">' + prayerNames.map((x, j) => '<span>' + x + '<br>' + clock(times[j]) + '</span>').join('') + '</div>', 'banner hero')}
 <h2>Continue reading</h2>${resume()}<h2>How are you feeling?</h2><div class="moods" style="grid-template-columns:repeat(4,1fr)">${moods
   .slice(0, 4)
   .map((m, j) => b('feeling ' + j, ic(['smile', 'meh', 'frown', 'sun'][j]) + m))
   .join('')}</div><div id="daily"></div>`;
};
act.feeling = (i) => {
  chosen = +i;
  go('feel');
};
act.reflect=async kind=>{
  const dailyData=await DG_LOCAL('/api/daily');
  const {title,en}=dailyData[kind];
  reflectionSource={title,en};
  if(APP)APP.unlock();else go('journal');
};
async function daily(rev) {
  const x = await DG_LOCAL('/api/daily');
  if (rev === revision)
    $('#daily').innerHTML =
      '<h2>Daily reflection</h2>' +
      cite(Library.directRefs(x.ayah.title)[0]) +
      '<article class="panel"><b>' +
      esc(x.hadith.title) +
      '</b><p>' +
      esc(x.hadith.en) +
      '</p></article><p>' +
      esc(x.prompt) +
      '</p>' +
      '<div class="chips">'+b('reflect ayah','Reflect on verse')+b('reflect hadith','Reflect on hadith')+'</div>'+
      btn('unlock', 'Write privately', 'notebook-pen', 'ghost');
}
async function boot() {
  applyReadingStyle();
  const [book, had, bn, st, readings] = await Promise.all([
    Library.quran(),
    Library.hadith(),
    fetch('bengali_zakaria.json').then((r) => r.json()),
    Library.load('stories'),
    Library.load('bn_pronunciation'),
  ]);
  Q = book.surahs;
  H = had;
  Bn = bn;
  pronunciation = readings;
  basmala = book.basmala;
  stories = st;
  window.ready = true;
  change('worship');
  if(window.openSchedule)openReminder(window.openSchedule);
  else if(APP&&!get('welcome',0))act.about();
  APP?.updateAction?.('ready');
  if(get('rem',null))updateDailyAlerts();
  if (alerts.size) syncPrayers();
  let today = day();
  setInterval(() => {
    if (screen === 'today' && !sheet.open) refresh();
    if (day() !== today) {
      today = day();
      if (['today', 'times', 'worship', 'profile', ...Object.keys(routines)].includes(screen)) refresh();
    }
  }, 30000);
}
boot().catch((e) => {
  console.error(e);
  main.innerHTML = '<p>Could not open the local library. Please restart DeenGuide.</p>';
});

// Optional free verse explanation. Use the bundled router or a short-lived session. The request takes
// a library reference, never the search box, question, history, OCR text, photos or journal.
(() => {
  let key = '',
    controller = null,
    timer;
  const endpoint = 'https://openrouter.ai/api/v1/chat/completions';
  function clear() {
    key = '';
    controller?.abort();
    clearTimeout(timer);
  }
  window.addEventListener('pagehide', clear);
  sheet.addEventListener('close', () => {
    if (!sheet.open) {
      controller?.abort();
      sheet.innerHTML = '';
    }
  });
  act.forgetKey = () => {
    clear();
    closeSheet();
    toast('Session key cleared');
  };
  act.explain = (ref) => {
    const source = verse(ref);
    if (!source) return;
    modal(
      'Explain Quran ' + esc(ref),
      `<div id="explanation"><p>${esc(source[2])}</p><small>Saheeh International</small><hr><p>Optional AI study note</p>
  <p class="sub">Only this verse reference, its translation and the language preference go to OpenRouter and a free model provider. Providers may retain requests. No chat history or private questions are sent.</p>
  ${DG_SESSION.bundled ? '' : key ? b('forgetKey', 'Clear session key', 'pill') : `<label>OpenRouter API key<input type="password" id="sessionKey" autocomplete="off" placeholder="Optional · never saved to disk"></label>`}
  <p class="sub">Uses openrouter/free only. ${DG_SESSION.bundled ? '': 'The session key expires after 15 minutes of inactivity. '}Verify any explanation against the original text.</p><div class="stack">${btn('requestNote ' + ref, 'Request free note', 'ask')}${btn('close', 'Stay offline', '', 'ghost')}</div></div>`,
    );
  };
  act.requestNote = async (ref) => {
    const field = $('#sessionKey'),
      box = $('#explanation');
    if (field) {
      key = field.value.trim();
      field.value = '';
    }
    const credential = DG_SESSION.bundled ? DG_SESSION.openrouter : key;
    if (!credential) {
      field?.focus();
      return;
    }
    clearTimeout(timer);
    if (!DG_SESSION.bundled) timer = setTimeout(clear, 900000);
    const v = verse(ref);
    const message = {
      model: 'openrouter/free',
      messages: [
        {
          role: 'system',
          content:
            'Return a JSON object with two string fields ref and explanation. Use exactly the supplied reference. Give a short neutral study note in ' +
            (get('lang', 'en') === 'bn' ? 'Bangla' : 'English') +
            ' limited to the meaning of the supplied translation. Do not quote, add facts, claim authority, draw rulings or give additional references. If unclear return an empty explanation.',
        },
        { role: 'user', content: JSON.stringify({ ref, translation: v[2] }) },
      ],
      temperature: 0,
      max_tokens: 350,
      response_format: { type: 'json_object' },
    };
    controller?.abort();
    const local = (controller = new AbortController()),
      deadline = setTimeout(() => local.abort(), 22000);
    box.innerHTML = '<p>Preparing a study note…</p>';
    try {
      const response = await fetch(endpoint, {
        method: 'POST',
        redirect: 'error',
        credentials: 'omit',
        referrerPolicy: 'no-referrer',
        headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + credential },
        signal: local.signal,
        body: JSON.stringify(message),
      });
      if (!response.ok) throw Error();
      const choice = (await response.json()).choices[0];
      if (choice.finish_reason !== 'stop' || choice.message.refusal) throw Error();
      const note = JSON.parse(choice.message.content);
      if (
        note.ref !== ref ||
        typeof note.explanation !== 'string' ||
        !note.explanation.trim() ||
        note.explanation.length > 1300 ||
        Library.directRefs(note.explanation).length ||
        /https?:|fatwa|[“”"]|halal|haram|ফতোয়া|হালাল|হারাম/i.test(note.explanation)
      )
        throw Error();
      box.innerHTML = `<p class="badge">AI study note · unreviewed</p><p>${esc(note.explanation)}</p><hr><p>${esc(v[2])}</p><small>Saheeh International · Quran ${esc(ref)}</small><p class="sub">Check the original passage. Ask a qualified scholar about rulings.</p>${DG_SESSION.bundled?'':b('forgetKey', 'Clear session key', 'link')}`;
    } catch {
      clear();
      box.innerHTML = `<p>Free explanation unavailable or could not be verified.${DG_SESSION.bundled?'':' Your session key was cleared.'}</p><div class="quote">${esc(v[2])}<small>Quran ${esc(ref)} · Saheeh International</small></div>${btn('close', 'Continue offline')}`;
    } finally {
      clearTimeout(deadline);
    }
  };
})();
