'use strict';
// Only mirror downloaded files needed for this playlist. IndexedDB remains authoritative.
const nativeCache = async (key,token) => {
  if(APP.audioCached(key))return;
  const blob=await storeAudio('get',key);
  if(!blob||blob.size>16000000)return;
  const data=new Uint8Array(await blob.arrayBuffer());
  for(let i=0;i<data.length;i+=24576){
    if(token!==mediaID)throw Error();
    const part=data.subarray(i,i+24576);
    if(!APP.audioChunk(key,i,btoa(String.fromCharCode(...part)),i+part.length===data.length))throw Error();
    if(i%245760===0)await new Promise(resolve=>setTimeout(resolve,0));
  }
};
async function nativePlay(arr){
  if(!arr.length)return;
  const token=++mediaID, r=rec();
  if(!player.hidden)APP.audioCommand('stop',0);
  try{
    const keys=new Set(await storeAudio('getAllKeys').catch(()=>[]));
    for(const ref of new Set(arr)){
      const key=r+'|'+ref;
      if(keys.has(key))await nativeCache(key,token);
    }
    if(token!==mediaID)return;
    APP.audioStart(JSON.stringify({
      tracks:arr.map(ref=>({key:r+'|'+ref,url:Library.audio(r,...split(ref)),name:surahName(split(ref)[0])})),
      reciter:ui(reciters[r]),until:stopAt
    }));
  }catch(e){if(token===mediaID)toast('Cannot prepare offline audio. Check your storage.')}
}
let currentTrack='';
window.mediaEvent=e=>{
  if(e.error)toast('Audio unavailable. Check internet or try another reciter.');
  if(!e.ref){currentTrack='';player.hidden=true;queue=[];return}
  const ref=e.ref;
  if(!/^\d{1,3}:\d{1,3}$/.test(ref))return;
  if(currentTrack!==ref||player.hidden){
    currentTrack=ref;
    player.hidden=false;
    player.innerHTML=`<div class="between"><div class="grow">${b('read '+ref,'<b>'+surahName(split(ref)[0])+' '+ref+'</b>')}<input aria-label="Seek" type="range" id="seek" min="0" max="1000" value="0"></div>${icon('track -1','skip-back','Previous')}<button id="toggle" data-act="toggle" class="round" aria-label="Play or pause"></button>${icon('track 1','skip-forward','Next')}${icon('stop','x','Close player')}</div>`;
    $('#seek').onchange=event=>APP.audioCommand('seek',+event.target.value);
  }
  const toggle=$('#toggle'),glyph=e.playing?'pause':'play';
  if(toggle.dataset.glyph!==glyph){
    toggle.dataset.glyph=glyph;
    toggle.innerHTML=ic(glyph);
  }
  if(!$('#seek').matches(':active'))$('#seek').value=e.progress;
  player.querySelector('[data-act="track -1"]').disabled=e.first;
  player.querySelector('[data-act="track 1"]').disabled=e.last;
  stopAt=e.until||0;
};
if(APP?.audioStart){
  act.track=n=>APP.audioCommand('track',+n);
  act.toggle=()=>APP.audioCommand('toggle',0);
}

boot().catch((e) => {
  console.error(e);
  main.innerHTML = '<p>Could not open the local library. Please restart DeenGuide.</p>';
});
