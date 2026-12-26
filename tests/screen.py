import http.server,threading,functools
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(http.server.SimpleHTTPRequestHandler,directory='android/app/src/main/assets/www'))
threading.Thread(target=server.serve_forever,daemon=True).start()
from playwright.sync_api import sync_playwright
from pathlib import Path
p=sync_playwright().start()
import os
b=p.chromium.launch(executable_path=os.getenv("CHROMIUM"),args=['--no-sandbox'])
page=b.new_page(viewport={'width':390,'height':802}, is_mobile=True, has_touch=True,timezone_id='Asia/Dhaka')
page.on('console',lambda m:print('console',m.text[:350]) if m.type in ['error','warning'] else None)
page.on('pageerror',lambda e:print('error',e))
page.goto(f"http://127.0.0.1:{server.server_port}")
page.wait_for_selector('nav button',timeout=5000)
page.evaluate('document.fonts.ready')
ev=page.evaluate
def click(act):
 page.locator('[data-act="'+act+'"]').first.click(timeout=1800)
 page.wait_for_timeout(80)
def shot(name):
 pass  # Keep test runs free of user screenshots.
if __name__=='__main__':
 print(ev('[Q.length,H.length,Q.map(x=>x.verses.length).reduce((a,b)=>a+b,0),main.scrollHeight,main.clientHeight]'))
 click('log Fajr');click('log Dhuhr')
 shot('Worship')
 click('tab profile');click('edit');page.fill('#nickname','Samiul Hasan');click('profileSave')
 shot('Profile')
 click('tab chat');click('go quote');page.fill('#quoteInput','For indeed, with hardship comes ease.');click('check');page.wait_for_timeout(300)
 shot('Quote')
 print(ev('match'))
 click('tab chat');click('sample 0');page.wait_for_timeout(400);shot('Chat');print(ev('chat[0].text.slice(0,160)'))
 click('tab library');shot('Library')
 click('tab profile');click('theme');click('tab worship');click('go sleep');shot('Sleep')
 b.close()
