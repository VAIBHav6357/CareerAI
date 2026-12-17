'use strict';
(() => {
  const el = id => document.getElementById(id);
  const config = document.body.dataset;
  const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
  const synth = window.speechSynthesis;
  const tickets = new Map();
  let index=0, stage='setup', paused=false, busy=false, started=0, elapsed=0;
  let cloud=false, sound=!!(synth && window.SpeechSynthesisUtterance), stream=null, mic=null;
  let cameraWanted=false, cameraEpoch=0, playback=0, pendingFollowup='', mainQuestion='';
  let clearing=false, sessionDone=false;
  const answer=el('answer');
  function notice(text, warn=false) {
    el('notice').textContent=text;
    el('notice').classList.toggle('warn',warn);
  }
  function label(id,icon,text,pressed) {
    const button=el(id);
    button.querySelector('i').className='icon-'+icon;
    button.querySelector('span').textContent=text;
    if(pressed!==undefined) button.setAttribute('aria-pressed',String(pressed));
  }
  function seconds() {
    return Math.floor((elapsed+(started ? performance.now()-started : 0))/1000);
  }
  function tick() {
    const n=seconds();
    document.querySelector('time').textContent=[Math.floor(n/60),n%60].map(v=>String(v).padStart(2,'0')).join(':');
  }
  function clock(on) {
    if(started) elapsed+=performance.now()-started;
    started=on ? performance.now() : 0;
    tick();
  }
  setInterval(tick,1000);
  function stopVoice() {
    playback++;
    if(synth) synth.cancel();
    el('bot').classList.remove('speaking');
    el('talk').textContent=paused?'Paused':stage==='setup'?'Ready when you are':'Ready';
  }
  function say(text) {
    stopVoice();
    if(!sound || paused || mic) return;
    const seq=playback;
    const sentence=new SpeechSynthesisUtterance(text);
    sentence.lang=el('accent').value;
    sentence.rate=.96;
    sentence.onstart=()=>{
      if(seq!==playback) return;
      el('bot').classList.add('speaking'); el('talk').textContent='Speaking';
    };
    sentence.onend=sentence.onerror=event=>{
      if(seq!==playback) return;
      el('bot').classList.remove('speaking');el('talk').textContent='Ready';
      if(event.error) notice('Voice playback unavailable. Read the question above or try Replay.'+(!Speech?' Type your answer below.':''),true);
    };
    try {synth.speak(sentence);} catch(_) {notice('Voice playback is unavailable. Read the question above.',true);}
  }
  function releaseCamera() {
    cameraEpoch++;
    cameraWanted=false;
    if(stream) stream.getTracks().forEach(track=>track.stop());
    stream=null;
    el('preview').srcObject=null;
    el('preview').hidden=true;el('placeholder').hidden=false;
    el('cameraStatus').textContent='Camera off';
    label('camera','video-off','Camera off',false);
  }
  el('camera').onclick=async()=>{
    if(stream || cameraWanted){releaseCamera();return;}
    const seq=++cameraEpoch;
    cameraWanted=true;
    el('cameraStatus').textContent='Waiting for permission';
    try {
      const media=await navigator.mediaDevices.getUserMedia({video:{facingMode:'user'},audio:false});
      if(seq!==cameraEpoch){media.getTracks().forEach(t=>t.stop());return;}
      stream=media;
      el('preview').srcObject=media;el('preview').hidden=false;el('placeholder').hidden=true;
      label('camera','video','Camera on',true);
      media.getVideoTracks()[0].onended=()=>{if(stream===media) releaseCamera();};
    } catch(_) {
      if(seq!==cameraEpoch)return;
      releaseCamera();notice('Camera unavailable. You can continue without video. Check permission and use HTTPS or localhost.',true);
    }
  };
  function resetMic() {
    mic=null;
    answer.readOnly=false;
    label('mic','mic-off','Speak',false);
    el('selfMic').className='icon-mic-off';
    el('talk').textContent=paused?'Paused':'Ready';
    sync();
  }
  function abortMic() {
    const current=mic;
    if(!current)return;
    resetMic();
    try {current.abort();} catch(_) {}
  }
  function sync() {
    const setup=stage==='setup', responding=stage==='main' || stage==='follow', reading=stage==='review';
    const locked=busy||paused;
    el('setup').hidden=!setup;
    if(el('consent'))el('consent').hidden=!setup;
    ['role','level','accent','start','cloud'].forEach(id=>{if(el(id))el(id).disabled=busy;});
    el('response').hidden=!responding;
    el('review').hidden=!reading;
    el('pause').hidden=el('end').hidden=setup;
    el('repeat').hidden=setup||!sound;
    el('repeat').disabled=locked||!!mic;
    el('mic').disabled=!Speech||locked||!responding;
    el('sound').disabled=!(synth && window.SpeechSynthesisUtterance)||!!mic||locked;
    el('pause').disabled=el('end').disabled=busy;
    el('camera').disabled=paused;
    answer.disabled=locked;
    el('send').disabled=locked||!!mic||!answer.value.trim();
    el('skip').hidden=stage!=='follow';
    el('skip').disabled=locked||!!mic;
    el('read').hidden=!sound;
    el('read').disabled=el('next').disabled=locked;
    el('count').textContent=answer.value.length+' / 4000';
    el('progress').textContent=stage==='follow'?'Optional follow-up':'Question '+(index+1)+' of 5';
    el('state').textContent=busy?'Working…':paused?'Paused':setup?'Setup':mic?'Listening':'In session';
    el('state').classList.toggle('live',!setup&&!paused);
    label('pause',paused?'play':'pause',paused?'Resume':'Pause');
    label('sound',sound?'volume-2':'volume-x',sound?'Voice on':'Voice off',sound);
    document.querySelectorAll('#track i').forEach((bar,i)=>{
      bar.className=tickets.has(i)?'complete':i===index&&!setup?'current':'';
    });
  }
  el('mic').onclick=()=>{
    if(mic){
      const current=mic;
      try {current.stop();}catch(_){abortMic();}
      if(mic===current)setTimeout(()=>{if(mic===current)abortMic();},2500);
      return;
    }
    stopVoice();
    let current;
    try{current=new Speech();}catch(_){notice('Speech input unavailable. Type your answer instead.',true);return;}
    mic=current;
    const base=answer.value.trim();
    current.lang=el('accent').value;current.interimResults=true;current.continuous=true;
    let failed=false;
    answer.readOnly=true;
    label('mic','mic','Stop mic',true);
    el('talk').textContent='Waiting for mic';
    sync();
    current.onstart=()=>{
      if(mic!==current)return;
      el('talk').textContent='Listening';el('selfMic').className='icon-mic';
      notice('Listening. Select Stop mic to check your transcript before submitting.');
    };
    current.onresult=event=>{
      if(mic!==current)return;
      const parts=Array.from(event.results,r=>r[0].transcript.trim());
      const text=[base,...parts].filter(Boolean).join(' ');
      answer.value=text.slice(0,4000);
      answer.scrollTop=answer.scrollHeight;
      if(text.length>4000){failed=true;notice('Transcript limited to 4,000 characters. Review it before sending.',true);current.stop();}
      sync();
    };
    current.onerror=event=>{
      if(mic!==current)return;
      failed=true;
      const messages={'not-allowed':'Microphone access was denied.','no-speech':'No speech detected.',network:'The speech service could not connect.','audio-capture':'No microphone was detected.'};
      notice((messages[event.error]||'Speech recognition stopped.')+' Retry or type your answer.',true);
      resetMic();
    };
    current.onend=()=>{
      if(mic!==current)return;
      resetMic();
      if(!failed)notice('Check the transcript. Edit it, speak more or submit your answer.');
    };
    try{current.start();}catch(_){resetMic();notice('Speech input unavailable. Type your answer instead.',true);}
  };
  el('sound').onclick=()=>{sound=!sound;stopVoice();sync();if(sound && stage!=='setup')say(el('prompt').textContent);};
  el('repeat').onclick=()=>say(el('prompt').textContent);
  el('read').onclick=()=>say(el('feedback').textContent);
  function log(who,text) {
    const row=document.createElement('p'),name=document.createElement('b');
    name.textContent=who+'  ';row.append(name,document.createTextNode(text));
    el('log').append(row);el('transcript').hidden=false;
  }
  async function post(path, data) {
    const controller=new AbortController();
    const timeout=setTimeout(()=>controller.abort(),23000);
    try {
      const res=await fetch(path,{method:'POST',signal:controller.signal,body:new URLSearchParams({
        csrf_token:config.csrf,run:config.run,role:el('role').value,level:el('level').value,index:String(index),...data
      })});
      if(!res.ok)throw new Error(res.status===400?'The session expired. Reload to begin a new interview.':'Unable to process your answer. Try again.');
      return await res.json();
    } finally {clearTimeout(timeout);}
  }
  async function run(fn) {
    if(busy)return;
    busy=true;stopVoice();sync();
    try{await fn();}
    catch(e){notice(e.name==='AbortError'?'The request took too long. Please retry.':e.message||'Connection failed. Please retry.',true);}
    finally{busy=false;sync();}
  }
  function ask(text,follow=false) {
    stage=follow?'follow':'main';answer.value='';
    el('kind').textContent=follow?'Follow-up':el('role').value;
    el('which').textContent=(index+1)+' of 5 · '+el('level').value;
    el('prompt').textContent=text;
    log('Mira',text);
    notice(Speech?'Choose Speak to answer by voice, or type below.':'Speech input is unavailable in this browser. Type your answer below.',!Speech);
    sync();say(text);
    if(window.innerWidth<800)el('prompt').scrollIntoView({block:'nearest'});
  }
  async function startQuestion(pos) {
    const out=await post(config.turn,{action:'prompt',index:String(pos)});
    if(stage==='setup'){
      clock(true);cloud=!!el('cloud')?.checked;
      el('engine').textContent=cloud?'Gemini':'Guided';
      document.querySelector('.trail').textContent=el('role').value+' · '+el('level').value;
    }
    index=pos;mainQuestion=out.prompt;pendingFollowup='';
    ask(mainQuestion);
  }
  el('start').onclick=()=>run(()=>startQuestion(0));
  answer.addEventListener('input',sync);
  el('send').onclick=()=>run(async()=>{
    const text=answer.value.trim(), follow=stage==='follow';
    notice('Reviewing your answer…');
    const data=await post(config.turn,{answer:text,cloud:cloud?'yes':'no',previous:follow?tickets.get(index):''});
    log('You',text);
    tickets.set(index,data.ticket);pendingFollowup=data.followup;
    el('feedback').textContent=data.feedback;
    el('reviewTitle').textContent=data.engine+' feedback';
    el('engine').textContent=data.engine;
    el('next').textContent=pendingFollowup?'Continue to follow-up →':index===4?'View final review →':'Next question →';
    stage='review';answer.value='';
    notice(cloud&&data.engine!=='Gemini'?'Gemini is unavailable or the call limit was reached. Guided feedback was used.':'Your answer was reviewed. You can read the feedback aloud or continue.', cloud&&data.engine!=='Gemini');
    sync();
  });
  function finish(){
    return run(async()=>{
      const data={duration:String(seconds())};
      tickets.forEach((ticket,n)=>data['review_'+n]=ticket);
      const result=await post(config.finish,data);
      sessionDone=true;releaseCamera();location.assign(result.url);
    });
  }
  function advance(){if(index===4)return finish();return run(()=>startQuestion(index+1));}
  el('next').onclick=()=>{if(pendingFollowup)ask(pendingFollowup,true);else advance();};
  el('skip').onclick=()=>{if(!answer.value.trim()||confirm('Skip this follow-up and discard the draft?'))advance();};
  el('pause').onclick=()=>{
    paused=!paused;clock(!paused);
    if(paused){abortMic();releaseCamera();stopVoice();notice('Paused. Camera and microphone are off.');}
    else{el('talk').textContent='Ready';notice('Session resumed. You can turn the camera and microphone back on.');}
    sync();
  };
  function confirmFinish(discard){
    abortMic();stopVoice();clearing=discard||tickets.size===0;
    el('confirmText').textContent=clearing?'Leave without saving this interview? All drafts and this session transcript will be cleared.':
      'Save feedback for '+tickets.size+' submitted question(s)? Unsent text and the local transcript will be cleared.';
    el('finish').textContent=clearing?'Leave interview':'Save & review';
    el('confirm').showModal();
  }
  el('end').onclick=()=>confirmFinish(false);
  el('leave').onclick=e=>{if(stage!=='setup'&&!busy){e.preventDefault();confirmFinish(true);}else if(busy)e.preventDefault();};
  el('stay').onclick=()=>el('confirm').close();
  el('finish').onclick=()=>{
    el('confirm').close();
    if(clearing){sessionDone=true;releaseCamera();location.assign(el('leave').href);}
    else finish();
  };
  window.addEventListener('pagehide',()=>{abortMic();releaseCamera();stopVoice();answer.value='';el('log').replaceChildren();});
  window.addEventListener('pageshow',e=>{if(e.persisted||sessionDone) location.reload();});
  sync();
})();
