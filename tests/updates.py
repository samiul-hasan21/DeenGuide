"""Smoke test the Android bridge UI with simulated native events. No real installer or network."""
from screen import *
import os

errors=[]
page.on("pageerror",lambda e:errors.append(str(e)))
page.add_init_script("""window.calls=[];window.DeenGuideApp={
 dark:()=>{},canNotify:()=>false,compass:()=>{},setPrayerSchedule:()=>{},
 updateAction:x=>window.calls.push(x)
};""")
page.reload()
page.wait_for_selector("nav button")
assert ev("calls.includes('ready')")
def event(state,**kwargs):
    data=dict(installed="3.1",version="3.2",size=12700000,notifications=True,
              notes="• New reading controls\\n• More practice options".replace("\\n","\n"),state=state)
    data.update(kwargs)
    page.evaluate("e=>window.updateEvent(e)",data)
def photo(name):
    if os.getenv("UPDATE_SHOTS"):
        page.screenshot(path=os.path.join(os.environ["UPDATE_SHOTS"],name+".png"))
event('settings',notifications=False)
click('acknowledge')
page.wait_for_selector('[data-act="enableUpdates"]', timeout=3000)
click("enableUpdates")
assert ev("calls.includes('enable')")
event("settings")
click("tab profile");click("go settings")
photo("Preferences")
click('checkVersion')
assert ev("calls.at(-1)==='check'")
event("checking");event("current")
assert ev("sheet.innerText.includes('up to date')")
click("close")
event("automatic",notes="<img src=x onerror=alert()>")
assert ev("!sheet.querySelector('img') && sheet.innerText.includes('<img')")
click("snoozeVersion")
assert ev("calls.at(-1)==='later'")
click("tab worship")
if os.getenv("UPDATE_SHOTS"): page.wait_for_timeout(3500)
event("automatic",notes="• More reading options\\n• Improvements to prayer reminders\\n• Faster verse search".replace("\\n","\n"))
photo("Offer")
click("getVersion")
assert ev("calls.at(-1)==='download'")
event("downloading");event("progress",percent=63)
assert ev("$('#updateProgress').value===63")
photo("Downloading")
click("cancelUpdate");assert ev("calls.at(-1)==='cancel'")
event("cancelled")
event("available");click("getVersion");event("downloading");event("verifying")
event("permission");click("approveInstall")
assert ev("calls.at(-1)==='allow'")
event("ready");click("getVersion")
assert ev("calls.at(-1)==='download'")
event("error",message="Verification failed")
assert ev("sheet.innerText.includes('Verification failed')")
click("checkVersion");click("close");click("tab profile");click("theme")
for width in [320,390,465]:
    page.set_viewport_size({"width":width,"height":690})
    event("available",notes="• Release notes\n"+"A"*1200)
    assert ev("sheet.scrollWidth<=sheet.clientWidth+1")
    click("close")
assert not errors,errors
print("Welcome, opt-in, manual and automatic prompts, escaping, progress, retry, permissions and dark UI passed.")
b.close()
