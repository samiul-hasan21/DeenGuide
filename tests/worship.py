"""Exercise the worship lists, legacy daily marks and Khatam plan after syncing."""
from screen import *

errors = []
page.on('pageerror', lambda e: errors.append(str(e)))

def check(expr):
    assert ev(expr), expr

check("!views.qibla && !document.querySelector('[data-act=\"go qibla\"]')")
refs = ev("['duas','adhkar','ramadan','evening'].flatMap(k=>routines[k][1])")
assert len(refs) == len(set(refs)) == 41
check("Object.values(routines).every(([,rs])=>rs.every(r=>verse(r)?.[1]))")
ev("""() => {
    setDay('markduas',['2:286','3:8']);
    play = arr => {window.heard = arr.slice()};
}""")
check("marks('duas').join()==='3:8'")
for key, count in [('duas', 7), ('adhkar', 5), ('ramadan', 2), ('evening', 3), ('sleep', 4)]:
    click('go ' + key)
    labels = page.locator('.passageHead b').all_text_contents()
    assert len(labels) == len(set(labels)) == count, labels
    if key == 'evening':
        assert page.locator('.passageHead small').first.inner_text() == '2:255, 285–286'
    if key == 'sleep':
        assert page.locator('[data-act="timer"]').count()
    click('playlist ' + key)
    check("heard.join()===routines[screen][1].join()")
    click('back')

click('go ramadan')
click('expandPassage 2')
click('tick 2:183')
check("document.querySelector('.wCheck').getAttribute('aria-checked')==='mixed'")
click('playPassage 2')
check("heard.join()==='2:183,2:184,2:185,2:186,2:187'")
click('tickPassage 2')
check("marks('ramadan').length===5")
click('tickPassage 2')
check("!marks('ramadan').length")
click('read 2:184')
check("screen==='reader' && refNow()==='2:184'")
click('back')
click('back')

click('go khatam')
click('pace 15')
click('startKhatam')
check("document.querySelectorAll('.juzChecklist .row').length===30")
check("document.querySelector('.khatamTarget').innerText==='Juz 1, 2'")
click('finishJuz 1')
page.reload()
page.wait_for_selector('nav button')
click('go khatam')
check("get('khatamPlan').done.join()==='1'")
ev("()=>{let plan=get('khatamPlan');plan.start--;put('khatamPlan',plan);refresh()}")
check("document.querySelector('.khatamTarget').innerText==='Juz 2, 3, 4'")
ev("()=>{lr={s:2,a:190}}")
click('resumeJuz 2')
check("refNow()==='2:190'")
click('back')
click('readJuz 2')
check("refNow()==='2:142'")
click('back')
click('resetPlan')
click('close')
check("!!get('khatamPlan')")
ev("()=>{let plan=get('khatamPlan');plan.done=Array.from({length:29},(_,i)=>i+1);put('khatamPlan',plan);refresh()}")
click('finishJuz 30')
check("document.querySelector('.khatamTarget').innerText==='All 30 Juz complete'")
click('resetPlan')
click('clearPlan')
check("!get('khatamPlan',null) && marks('duas').join()==='3:8'")
click('back')
ev("act.setInterface('bn')")
page.set_viewport_size({'width':320,'height':700})
click('tab worship')
click('go khatam')
click('pace 10')
click('startKhatam')
check("document.querySelector('.khatamTarget').innerText==='পারা ১, ২, ৩'")
check("main.scrollWidth<=main.clientWidth")
click('back')
click('go adhkar')
click('go evening')
click('expandPassage 2')
check("main.scrollWidth<=main.clientWidth")
check("document.querySelector('.passageHead small').innerText==='২:২৫৫, ২৮৫–২৮৬'")
assert not errors, errors
b.close()
print('Worship and Khatam checks passed')
