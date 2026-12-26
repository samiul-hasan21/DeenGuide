from screen import *
import json
errors=[]
page.on('pageerror',lambda x:errors.append(str(x)))
def check(expr):
 assert ev(expr), expr
click('tab library')
check("$('#reciterPicker').options.length===11")
check("new Set(Object.keys(reciters).map(id=>Library.audio(id,1,1))).size===11")
for v in ev('Object.keys(reciters)'):
 page.select_option('#reciterPicker',v)
 assert ev("rec()") == v
 assert ev("$('#reciterName').innerText===reciters[rec()]")
click('read 1:1')
check("$('#reciterPicker').value==='yasser'")
click('recall')
check("$('#v1 .ar').offsetHeight===0")
click('revealVerse 1')
check("$('#v1 .ar').offsetHeight>0")
click('knowVerse 1:1')
click('showAll')
check("$('#v7 .ar').offsetHeight>0 && memorized().includes('1:1')")
click('maskAll')
check("$('#v7 .ar').offsetHeight===0")
click('recall')
ev("read('2:255')")
check("$('#v255').getBoundingClientRect().top>=$('.reciterBox').getBoundingClientRect().bottom")
for width in [320,390,465]:
 page.set_viewport_size({'width':width,'height':720})
 check("main.clientWidth===main.scrollWidth && $('.reciterBox').getBoundingClientRect().top>=0")
click('tab library');click('go stories');click('group 1')
check("$('#storyResults .list').children.length===25")
page.fill('#storyFilter','Nuh')
click('story '+str(ev("stories.findIndex(x=>x.id==='life_nuh')")))
check("main.innerText.includes('A call that lasted generations')")
click('back')
check("$('#storyFilter').value==='Nuh'")
check("""async()=>{for (const st of stories){const item=await DG_LOCAL('/api/story/'+st.id);if(!item.title||item.passages.some(p=>!p.verses.length))return false}return stories.length===125}""")
click('tab quiz')
for category in ['quran','hadith','basics','mixed']:
 for n in [5,10,15]:
  assert ev("async()=>{const x=await DG_LOCAL('/api/quiz?category="+category+"&n="+str(n)+"');return x.length==="+str(n)+" && x.every(q=>q.choices.length===4 && q.choices[q.answer])}")
click('quiz quran')
for i in range(10):
 click('answer '+str(ev('quiz[qi].answer')))
 ev('act.answer(0)')
 click('next')
check("score===10 && get('quiz').length===1 && get('quiz')[0].s===10")
click('resetQuiz');click('results');click('close')
click('tab profile');click('go settings');click('reminders')
page.check('#on-quran');click('saveReminders')
check("get('rem').quran.on")
click('about');click('acknowledge')
page.reload();page.wait_for_selector('nav button')
check("get('welcome')===1 && rec()==='yasser' && memorized().includes('1:1') && get('quiz')[0].s===10")
print('Reciters, resume, memorization, stories, quiz, settings and persistence passed.')
calls=[]
def handle(route):
 req=route.request
 if 'googleapis' in req.url:
  assert 'gemini-3.5-flash' in req.url and req.headers.get('x-goog-api-key')=='fake-gemini'
  calls.append('gemini')
  return route.fulfill(status=429,json={})
 assert 'x-goog-api-key' not in req.headers and req.headers.get('authorization')=='Bearer fake-router'
 model=req.post_data_json['model']
 calls.append(model)
 if model=='openrouter/free': return route.fulfill(status=503,json={})
 data={'explanation':'Simulated explanation for testing.','used_evidence_ids':['quran:13:28']}
 route.fulfill(status=200,json={'choices':[{'finish_reason':'stop','message':{'content':json.dumps(data)}}]})
page.route('https://generativelanguage.googleapis.com/**',handle)
page.route('https://openrouter.ai/**',handle)
click('tab chat');click('assistant')
page.fill('#geminiKey','fake-gemini');page.fill('#routerKey','fake-router')
click('setChat')
ev("send('Explain Quran 13:28')")
assert calls==['gemini','openrouter/free'],calls
check("chat[0].text.includes('Quran 13:28')")
click('assistant');page.check('#paid');click('setChat')
ev("send('Explain Quran 13:28')")
assert calls[2:]==['gemini','openrouter/free','openai/gpt-4o-mini'],calls
check("chat[1].text.includes('Simulated explanation') && !JSON.stringify(localStorage).includes('fake-')")
click('assistant');click('clearChatKeys')
check("!DG_SESSION.gemini && !DG_SESSION.openrouter")
print('Simulated availability errors, fallback ordering and key clearing passed.')
assert not errors,errors
b.close()
