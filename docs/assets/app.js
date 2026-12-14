/* Local replay only. Frame times are seconds, shaft coordinates are crop pixels. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const D = window.INK_DATA;
  const mint = '#8bf2d4', sand = '#ffbd85', muted = '#87999e';
  const modes = [...document.querySelectorAll('[data-mode]')];
  const speedSteps = [0.5, 1, 2, 4];
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const [first,second] = D.starts;
  const video = $('recording');
  const state = {mode:3, time:0, overview:true, speed:1, playing:false, silentFallback:false};
  const times = D.frames.map(f => f[0]);
  const pts = D.frames.flatMap(f => f[1] ? [f[1].slice(-2)] : []);
  const extent = [0,1].map(j => {
    const axis = pts.map(p => p[j]);
    return [Math.min(...axis), Math.max(...axis)];
  });
  // Time -> source frame, never extrapolate through the unavailable tail.
  function frameAt(t) {
    let a=0, b=times.length;
    while (a+1<b) {
      const m=(a+b)>>1;
      if (times[m]<=t) a=m;
      else b=m;
    }
    return a;
  }

  const surfaces = {};
  function resize() {
    for (const id of ['ink','wave']) {
      const el = $(id), w=el.clientWidth, h=el.clientHeight;
      const pixel = Math.min(devicePixelRatio || 1, 2.5);
      el.width=Math.round(w*pixel); el.height=Math.round(h*pixel);
      const ctx=el.getContext('2d');
      ctx.scale(pixel,pixel);
      surfaces[id]={ctx,w,h};
    }
    paint();
  }
  function line(ctx,a,b,color,width=1) {
    ctx.beginPath(); ctx.moveTo(...a); ctx.lineTo(...b);
    ctx.strokeStyle=color; ctx.lineWidth=width; ctx.stroke();
  }
  function circle(ctx,x,y,r,color) {
    ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fillStyle=color;ctx.fill();
  }
  function grid(ctx,w,h,step) {
    ctx.fillStyle='#84c2bc25';
    for(let x=w/2%step; x<w; x+=step) {
      for(let y=h/2%step; y<h; y+=step) ctx.fillRect(x,y,1.35,1.35);
    }
    const pad=16;
    for(const x of [pad,w-pad]) for(const y of [53,h-45]) {
      line(ctx,[x-4,y],[x+4,y],'#68848277');
      line(ctx,[x,y-4],[x,y+4],'#68848277');
    }
  }
  function shaft(index) {
    const pose=D.frames[index][1];
    $('frame').textContent='F '+String(index+1).padStart(3,'0');
    $('slope').textContent=pose ? (-Math.atan(pose[2])*180/Math.PI).toFixed(1)+'°' : '失去观测';
  }

  // Each entry contains one source interval and five PCHIP display samples.
  function geometry() {
    const {w,h}=surfaces.ink;
    const [u,v]=extent;
    const scale=Math.min((w-50)/(u[1]-u[0]),(h-111)/(v[1]-v[0]));
    const map=(x,y)=>[w/2+(x-(u[0]+u[1])/2)*scale,h/2+3+(y-(v[0]+v[1])/2)*scale];
    return {map, width:clamp(scale*1.4,1.85,4.2)};
  }
  function visiblePaths(map) {
    const result=[];
    const until=state.overview ? D.end : state.time;
    for(const [i,kind,xy] of D.modes[state.mode]) {
      if (times[i]>=until) break;
      const amount=clamp((until-times[i])/(times[i+1]-times[i]),0,1)*4;
      const color=state.mode===0 ? '#acd4fd' : kind===1 ? sand : mint;
      const previous=result.at(-1);
      if(!previous || previous.end!==i || color!==previous.color) {
        result.push({color,points:[map(xy[0],xy[1])]});
      }
      const path=result.at(-1);
      path.end=i+1;
      for(let j=1;j<=Math.ceil(amount);j++) {
        const t=Math.min(1,amount-j+1), k=2*j;
        path.points.push(map(xy[k-2]*(1-t)+xy[k]*t,xy[k-1]*(1-t)+xy[k+1]*t));
      }
    }
    return result;
  }
  function ink(index) {
    const {ctx:c,w,h}=surfaces.ink;
    const {map,width}=geometry();
    c.clearRect(0,0,w,h);grid(c,w,h,20);
    const paths=visiblePaths(map);
    c.save();c.lineCap=c.lineJoin='round';
    for(const path of paths) {
      c.beginPath(); c.moveTo(...path.points[0]);
      for(const pt of path.points.slice(1)) c.lineTo(...pt);
      c.strokeStyle=path.color;c.lineWidth=width;
      c.shadowColor=path.color+'55';c.shadowBlur=9;c.stroke();
    }
    c.restore();
    let count=0, prev=-2;
    for (const path of paths) {
      if(!path.points.length) continue;
      // Colour can change within a single selected interval run.
      const start=path.end-Math.ceil((path.points.length-1)/4);
      if(start!==prev) count++;
      prev=path.end;
    }
    const p=D.frames[index][1];
    $('count').textContent=String(count).padStart(2,'0')+' 段';
    $('coordinate').textContent='RELATIVE XY';
    if (!state.overview && p) {
      const [u,v]=p.slice(-2), current=paths.at(-1);
      const down=current && current.end===index+1;
      const [x,y]=down ? current.points.at(-1) : map(u,v);
      const color=down ? current.color : muted;
      const glow=c.createRadialGradient(x,y,0,x,y,down?28:14);
      glow.addColorStop(0,color+'61');glow.addColorStop(1,color+'00');
      circle(c,x,y,29,glow);
      c.strokeStyle=color;c.lineWidth=1;c.beginPath();c.arc(x,y,9,0,Math.PI*2);c.stroke();
      circle(c,x,y,3.5,down?'#fff':color);
      $('coordinate').textContent='U '+u.toFixed(1)+'   V '+v.toFixed(1);
    }
  }
  function timeline() {
    const {ctx:c,w,h}=surfaces.wave;
    c.clearRect(0,0,w,h);
    const lag=state.mode>=2 ? D.lag/1000 : 0;
    const seek=state.time/D.end*w;
    const index = x => Math.max(0,Math.round((x/w*D.end+lag-D.audioStart)/D.hop));
    for(let x=0; x<w; x+=3) {
      const end=index(x+3);
      let a=0,b=0;
      for(let i=index(x);i<=end && i<D.levels.length;i++) {
        a=Math.max(a,D.levels[i][0]); b=Math.max(b,D.levels[i][1]);
      }
      const dim=(!state.overview && x>seek);
      c.fillStyle=dim?'#344a50':'#49656b';c.fillRect(x,26,2,2);
      c.fillStyle=dim?'#44796d':mint;c.fillRect(x,26,2,-clamp(a*1.6,0,25));
      c.fillStyle=dim?'#80593b':sand;c.fillRect(x,29,2,clamp(b*1.85,0,17));
    }
    if(!state.overview) {
      const x=clamp(seek,1,w-1);
      line(c,[x,0],[x,h],'white',1.5);
      circle(c,x,4,3.5,'white');
    }
  }
  function paint() {
    const i=frameAt(state.time);
    shaft(i);ink(i);timeline();
    $('now').textContent=state.time.toFixed(2).padStart(5,'0');
    $('scrub').value=state.time;
    $('all').setAttribute('aria-pressed',state.overview);
    $('scrub').setAttribute('aria-valuetext',state.time.toFixed(2)+' 秒');
  }
  function setMode(mode) {
    state.mode=mode;
    modes.forEach((b,i)=>b.setAttribute('aria-pressed',i===mode));
    $('label').textContent=modes[mode].textContent;
    $('legend').innerHTML=mode===0 ? '<i style="background:#acd4fd"></i>可见运动（含抬笔）' :
      '<i></i>高频支持<i></i>次频带支持';
    $('lag').textContent=mode===0 ? '未按声音筛选' : '分析取样  '+(mode===1?'0':'+'+D.lag)+' ms';
    paint();
  }
  // The MP4 clock drives both the trace and the chart, including stalls and speed changes.
  // A silent timer keeps the reconstruction accessible if H.264 playback is unavailable.
  let animation, previousTick=0;
  function pause() {
    state.playing=false;
    video.pause();
    cancelAnimationFrame(animation);
    $('toggle').querySelector('use').setAttribute('href','#play');
    $('toggle').setAttribute('aria-label','播放');
  }
  function finish() {
    pause();
    state.time=D.end;
    paint();
  }
  function step(now) {
    if (!state.playing) return;
    const next=state.silentFallback ? state.time+(now-previousTick)*state.speed/1000 : video.currentTime;
    previousTick=now;
    if(next>=D.end) return finish();
    if(next!==state.time) {
      state.time=next;
      paint();
    }
    animation=requestAnimationFrame(step);
  }
  function fallback() {
    if(state.silentFallback) return;
    state.silentFallback=true;
    previousTick=performance.now();
    $('footage').textContent='静帧';
    $('sound').hidden=true;
    notify('实拍视频无法解码，切换到无声轨迹回放');
  }
  function play() {
    if(state.playing) return;
    if(state.overview || state.time>=D.end-.001) seek(0);
    state.playing=true;
    previousTick=performance.now();
    $('toggle').querySelector('use').setAttribute('href','#pause');
    $('toggle').setAttribute('aria-label','暂停');
    if(!state.silentFallback) {
      video.playbackRate=state.speed;
      video.play().catch(error=>{
        if(!state.playing || error.name==='AbortError') return;
        if(error.name==='NotAllowedError') {
          pause();
          notify('请允许浏览器播放声音，或先静音再播放');
        } else fallback();
      });
    }
    animation=requestAnimationFrame(step);
  }
  function seek(t,resume=false) {
    pause();state.overview=false;state.time=clamp(t,0,D.end);
    if(!state.silentFallback) video.currentTime=state.time;
    paint();
    if(resume && state.time < D.end-.001) play();
  }
  function mute() {
    if(state.silentFallback) return;
    video.muted=!video.muted;
    $('sound').querySelector('use').setAttribute('href',video.muted?'#silent':'#audible');
    const label=video.muted?'打开原声':'静音';
    $('sound').setAttribute('aria-label',label);
    $('sound').setAttribute('aria-pressed',String(video.muted));
    $('sound').title=label+' (M)';
  }
  const toggle=()=>state.playing ? pause() : play();
  video.addEventListener('ended',finish);
  video.addEventListener('error',fallback);
  video.addEventListener('pause',()=>{
    if (state.playing && video.paused && !video.ended && !state.silentFallback) pause();
  });
  video.onclick=toggle;
  $('sound').onclick=mute;
  $('toggle').onclick=toggle;
  $('restart').onclick=()=>seek(0,true);
  $('all').onclick=()=>{seek(0);state.overview=true;paint();};
  $('one').onclick=()=>seek(times[first]-.18,true);
  $('two').onclick=()=>seek(times[second]-.18,true);
  $('speed').onclick=()=>{
    state.speed=speedSteps[(speedSteps.indexOf(state.speed)+1)%speedSteps.length];
    $('speed').textContent=state.speed+'×';
    video.playbackRate=state.speed;
  };
  $('scrub').max=D.end;
  $('scrub').oninput=e=>seek(+e.target.value);
  $('expandBtn').onclick=()=>{document.body.classList.toggle('zoom');resize();};
  modes.forEach((b,i)=>b.onclick=()=>setMode(i));
  document.addEventListener('keydown',event=>{
    if ($('popup').open || event.altKey || event.ctrlKey || event.metaKey) return;
    if (event.key==='Escape') {document.body.classList.remove('zoom');resize();}
    if (event.key.toLowerCase()==='m') mute();
    if (event.key===' ' && event.target.tagName!=='BUTTON') {event.preventDefault();toggle();}
    if (event.key==='ArrowLeft' || event.key==='ArrowRight') {
      event.preventDefault();seek(state.time+(event.key==='ArrowLeft'?-1:1),state.playing);
    }
    if (/^[1-4]$/.test(event.key)) setMode(+event.key-1);
  });
  document.addEventListener('visibilitychange',()=>{if(document.hidden) pause();});

  $('download').onclick=()=>{
    const {w,h}=surfaces.ink,{map,width}=geometry();
    const curves=visiblePaths(map);
    if(!curves.length) return notify('此时尚无笔迹');
    const paths=curves.map(({color,points})=>'<polyline stroke="'+color+'" points="'+
      points.map(p=>p.map(v=>v.toFixed(2)).join(',')).join(' ')+'"/>').join('');
    const svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+w+' '+h+
      '" fill="none" stroke-linejoin="round" stroke-linecap="round" stroke-width="'+width+'">'+
      '<rect width="100%" height="100%" fill="#0b171a"/>'+paths+'</svg>';
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([svg],{type:'image/svg+xml'}));
    a.download='inktrace-'+(state.mode+1)+'-'+(state.overview?'full':state.time.toFixed(2))+'.svg';
    a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  };

  // Text always comes from the full fused sequence, independent of the active player mode.
  const main=D.ocr[0], candidates=main.english_candidates;
  const rawText=v=>v.ocr.slice(0,2).join(' ')+'\n'+(v.ocr[2] || '未读出');
  $('raw').textContent=rawText(main);
  $('choice').textContent=candidates[0]?.text || '无候选';
  if (candidates.length>1) {
    const sub=document.createElement('small');
    sub.textContent='次选  '+candidates[1].text;
    $('choice').append(sub);
  }
  for(const v of D.ocr) {
    const tr=$('variants').insertRow();
    for(const item of [v.width_relative+' / '+v.horizontal_scale,rawText(v),v.english_candidates[0]?.text || '—']) {
      const td=tr.insertCell();td.style.whiteSpace='pre-line';td.textContent=item;
    }
  }
  $('ranks').textContent=candidates.map(c=>c.text+'  '+c.distance.toFixed(4)).join('   ·   ');
  function dialog(section) {
    pause();
    const titles={method:'实验说明',textInfo:'文字识别与参考',comparison:'纸面照片与重建对照'};
    $('dialogTitle').textContent=titles[section];
    for (const id of Object.keys(titles)) $(id).hidden=id!==section;
    $('popup').classList.toggle('compareDialog',section==='comparison');
    $('popup').showModal();
  }
  $('explain').onclick=()=>dialog('method');
  $('details').onclick=()=>dialog('textInfo');
  document.querySelectorAll('[data-compare]').forEach(b=>b.onclick=()=>dialog('comparison'));
  $('close').onclick=()=>$('popup').close();
  let timer;
  function notify(message) {
    clearTimeout(timer);$('note').textContent=message;
    timer=setTimeout(()=>$('note').textContent='',1900);
  }
  document.querySelectorAll('[data-copy]').forEach(b=>b.onclick=async()=>{
    const content=b.dataset.copy==='raw'?rawText(main):candidates[0]?.text;
    if(!content) return;
    try {await navigator.clipboard.writeText(content);notify('已复制');}
    catch {
      const area=document.createElement('textarea');area.value=content;document.body.append(area);
      area.select(); const copied=document.execCommand('copy');area.remove();
      notify(copied?'已复制':'请直接选取文字复制');
    }
  });
  new ResizeObserver(resize).observe($('deck'));
  resize();setMode(3);
  if(video.error) fallback();
})();
