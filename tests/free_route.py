from screen import *
import json
sent=[]
def router(route):
 payload=route.request.post_data_json
 sent.append(payload)
 ref=json.loads(payload['messages'][1]['content'])['ref']
 if len(sent)==1:
  route.fulfill(status=200,json={'choices':[{'finish_reason':'stop','message':{'content':json.dumps({'ref':ref,'explanation':'A test study note.'})}}]})
 elif len(sent)==2:
  route.fulfill(status=200,json={'choices':[{'finish_reason':'stop','message':{'content':json.dumps({'ref':'99:200','explanation':'wrong reference'})}}]})
 else:
  route.fulfill(status=429,json={})
page.route('https://openrouter.ai/**', router)
click('tab chat');page.fill('#question','My private question 13:28');click('send');page.wait_for_timeout(500)
for i in range(3):
 click('explain 13:28')
 if i!=1:page.fill('#sessionKey','unit-test')
 click('requestNote 13:28')
 page.wait_for_timeout(350)
 print(ev("$('#sheet').innerText.slice(0,80)"))
 assert ('A test study note' if i==0 else 'Free explanation unavailable') in ev("$('#sheet').innerText")
 click('close')
assert len(sent)==3 and all(x['model']=='openrouter/free' and 'private question' not in str(x) for x in sent)
assert 'unit-test' not in ev('JSON.stringify(localStorage)')
print('Only free requests. No chat input in payload, key absent from local storage.')
print(ev("""async()=>{let result=[];for(let q of ['is it haram to do this?','what is patience','I feel anxious','999:777','I want to hurt myself']){let x=await DG_LOCAL('/api/chat',{body:JSON.stringify({question:q,private:true})});result.push(x.text.slice(0,40)+' --- '+x.text.slice(-65))}return result}"""))
b.close()
