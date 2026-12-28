"""Browser checks for dashboard, language, planner, native events and persistence."""
from screen import *
errors=[]
page.on('pageerror',lambda e:errors.append(str(e)))
def photo(name):
    path=os.getenv('DG_SHOTS')
    if path:page.screenshot(path=path+'/'+name+'.png')
def check(script):
    assert ev(script),script

photo('Home')
click('go journey')
for focus in ['prayer','quran','hifz','faith','learn']:
    for duration in [5,10,15]:
        ev("put('journey',{goal:'%s',minutes:%d})"%(focus,duration))
        check("planForToday().length===%d && planForToday().every(x=>focusLabels[x.task])"%(duration//5))
ev("put('journey',null)")
page.check('[name=path][value=learn]')
page.check('[name=duration][value="15"]')
click('saveJourney')
click('stepDone 0')
check('planForToday().length===3 && planForToday()[0].done')
photo('Journey')
click('stepOpen 0')
check("screen==='stories'")
click('back')
click('tab worship')
click('editHome')
click('moveHome 1 -1')
click('homeShow routines')
click('homeDone')
check("!main.querySelector('.routine') && main.querySelector('.journeyCard').nextElementSibling.className==='dashRead'")
click('tab profile');click('go settings');click('interface');click('setInterface bn')
photo('Settings')
check("bangla() && main.innerText.includes('অ্যাপের ভাষা') && get('lang','en')==='en' && get('read_language','en')==='en'")
page.reload()
page.wait_for_selector('nav button')
check("bangla() && main.innerText.includes('ইবাদত') && planForToday()[0].done && !main.querySelector('.routine')")
photo('Bangla')
click('go journey')
photo('BanglaJourney')
click('tab library');photo('LibraryBN')
click('read 1:1');photo('ReaderBN')
check("main.innerText.includes('আল-ফাতিহা') && main.innerText.includes(verse('1:1')[2])")
click('tab profile');click('unlock')
check("$('#entry').placeholder==='কী ভাবছেন?'")
page.fill('#entry','Reading goal');click('journalSave')
check("main.innerText.includes('Reading goal')")
click('tab profile');click('go settings');click('theme')
click('tab worship')
photo('Night')
click('tab profile');click('go settings');click('theme')
click('interface');click('setInterface en')
check("!bangla() && main.innerText.includes('App language')")
click('tab worship');click('editHome');click('homeReset')
check("main.querySelector('.routine') && !homeHidden().length")
for lang in ['bn','en']:
    ev("act.setInterface('"+lang+"')")
    for w in [320,390,465]:
        page.set_viewport_size({'width':w,'height':740})
        overflow=ev("""()=>Object.keys(views).filter(k=>k!=='story').filter(k=>{
            change(k);return main.scrollWidth>main.clientWidth+2})""")
        assert not overflow,(lang,w,overflow)
page.add_init_script("""window.calls=[]; window.DeenGuideApp={
  dark(){},compass(){},canNotify:()=>true,setPrayerSchedule(){},
  widgetData:x=>window.widget=JSON.parse(x),pinWidget:x=>{calls.push(x);return true},
  audioCached:()=>false,audioChunk:(key,offset,data,last)=>{calls.push(['chunk',key,offset,last]);return true},
  audioCommand:(cmd,n)=>calls.push([cmd,n]),audioStart:q=>window.playlist=JSON.parse(q)
};""")
ev("put('welcome',1)")
page.reload();page.wait_for_selector("nav button")
check("widget.times.length===1850 && widget.bn===false")
click('tab library');click('read 1:1');click('mark 1:3')
check("widget.ref==='1:3'")
ev("storeAudio('put',rec()+'|1:3',new Blob([new Uint8Array(26000)]))")
click('surah 1 3')

page.wait_for_function("window.playlist?.tracks?.length===5")
check("calls.some(c=>c[0]==='chunk'&&c[2]===24576&&c[3])")
check("playlist.tracks[0].url.endsWith('001003.mp3')")
ev("mediaEvent({ref:'1:1',playing:true,progress:250})")
click('toggle');click('track 1')
check("calls.some(c=>c[0]==='toggle') && calls.some(c=>c[0]==='track'&&c[1]===1)")
ev("mediaEvent({})")
check("player.hidden")
ev("openWidget('prayer')");check("screen==='times'")
ev("openWidget('reading')");check("screen==='reader'&&a===3")
assert not errors,errors
print('Dashboard order, plan tracking, interface switching, content protection, widths, widget snapshots and media commands passed.')
b.close()
