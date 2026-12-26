from screen import *
errors=[]
page.on('pageerror',lambda e:errors.append(str(e)))
def check(c):assert ev(c),c
def wait(t=150):page.wait_for_timeout(t)
for w,h in [(320,620),(390,803),(465,900)]:
 page.set_viewport_size({'width':w,'height':h})
 print(w,ev("""()=>Object.keys(views).filter(k=>k!=='story').map(k=>{try{change(k);return main.scrollWidth>main.clientWidth+1?k+' too wide '+main.scrollWidth:null}catch(e){return k+e.message}}).filter(Boolean)"""))
page.set_viewport_size({'width':390,'height':802})
ev("change('worship')")
click('go times');click('place');page.select_option('#city','Chandpur');click('saveplace')
check("locationPref.city==='Chandpur'")
click('back');click('go qibla');check('bearing>260&&bearing<310');click('back');click('go tasbih');click('count');click('count');check("get('count',0)===2")
click('tab library');click('shelf 1');print('juz count',ev("main.querySelectorAll('.row').length"));click('shelf 0');click('read 1:1');click('mark 1:2');click('save 1:2');click('reading');page.select_option('#translation','both');click('saveReading');check("document.querySelector('#v1 .bn').textContent.includes('রহমান')")
click('memory 1:2');click('hide');click('reps 1');click('practice');click('close')
click('tab profile');click('unlock');page.fill('#entry','<h1>test</h1>');click('journalSave');check("main.innerText.includes('<h1>test</h1>')")
click('tab profile');click('go plan');click('go stories');click('story 0');check("screen==='story'");click('back');click('back');click('go quiz');click('qlen 0');click('quiz mixed');check('quiz.length===5')
for j in range(5): click('answer 0');click('next')
click('tab worship');click('go today');wait(250);shot('Today');click('feeling 1');shot('Feel');click('explore');wait(350)
click('tab chat');click('newchat');page.fill('#question','১৩:২৮');click('send');wait(250);check("chat[0].text.includes('Quran 13:28')")
click('go quote')
for txt,ref in [('For indeed, with hardship [will be] ease','94:5'),('not a real phrase for deenguide xyz',''),('إِنَّ مَعَ الْعُسْرِ يُسْرًا','94:6')]:
 page.fill('#quoteInput',txt);click('check');wait(450);print('match:',ev('match&&match.ref'));check('match.ref==="'+ref+'"' if ref else '!match')
click('scanmode 1')
page.locator('#scan').set_input_files('tests/ocr-test.png')
for j in range(100):
 wait(200)
 if ev("!$('#scan').disabled"):break
print('OCR',ev("[$('#status').textContent,query]"));shot('Ocr')
check("query.toLowerCase().includes('hardship')")
page.reload();page.wait_for_selector('nav button');check("get('lr').a===2&&get('count')===2&&get('saved').includes('1:2')")
assert not errors, errors;print('No page errors')
b.close()
