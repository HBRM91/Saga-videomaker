/* Éditeur vidéo du studio : montage 9:16 dans le navigateur (aucun envoi de fichier, aucune dépendance). */
(function(){
const FORMATS={'9:16':[1080,1920],'1:1':[1080,1080],'4:5':[1080,1350],'16:9':[1920,1080]};
const SAFE={haut:.14,centre:.46,bas:.60};
let S, MEDIA={}, uid=0, hist=[], fut=[], mounted=false;
let ctx2d, canvas, actx=null, adest=null, t=0, playing=false, t0=0, raf=0, recorder=null, chunks=[], lay=[], total=0;
const $e={};
const nid=p=>p+(++uid);
const fresh=()=>({fmt:'9:16',clips:[],texts:[],subs:[],voice:null,music:null,duck:true,banner:true,ai:true,handle:true,subSize:54,subPos:'bas',sel:null});
const fmt2=x=>(x<0?0:x).toFixed(2);

/* ---------- état, historique ---------- */
function snap(){hist.push(JSON.stringify(S)); if(hist.length>60) hist.shift(); fut=[];}
function restore(j){S=JSON.parse(j); relayout(); refreshAll();}
function undo(){if(!hist.length) return; fut.push(JSON.stringify(S)); restore(hist.pop());}
function redo(){if(!fut.length) return; hist.push(JSON.stringify(S)); restore(fut.pop());}
function relayout(){lay=[]; let x=0; S.clips.forEach(c=>{const d=cdur(c); lay.push({c,start:x,dur:d}); x+=d;});
  const te=Math.max(0,...S.texts.map(q=>q.start+q.dur),...S.subs.map(q=>q.end)); total=Math.max(x,te,0.1); if(t>total) t=total;}
function cdur(c){return Math.max(0.2,(c.out-c.in)/(c.speed||1));}
function activeClip(tt){for(const l of lay) if(tt>=l.start&&tt<l.start+l.dur) return l; return lay.length&&tt>=total?lay[lay.length-1]:null;}

/* ---------- médias ---------- */
function addMedia(file,kind){
  return new Promise(res=>{
    const url=URL.createObjectURL(file), mid=nid('m'); const isImg=file.type.startsWith('image/');
    if(isImg){const im=new Image(); im.onload=()=>{MEDIA[mid]={kind:'image',el:im,url,name:file.name,dur:5,w:im.naturalWidth,h:im.naturalHeight}; res(mid);}; im.src=url; return;}
    const el=kind==='audio'||file.type.startsWith('audio/')?new Audio():document.createElement('video'); el.preload='auto'; el.playsInline=true; el.src=url;
    el.onloadedmetadata=()=>{MEDIA[mid]={kind:el.tagName==='VIDEO'?'video':'audio',el,url,name:file.name,dur:el.duration||1,w:el.videoWidth,h:el.videoHeight}; res(mid);};
    el.onerror=()=>{alert('Format non lisible par ce navigateur : '+file.name+'\nAstuce : convertis en MP4 (H.264) ou WebM.'); res(null);};
  });
}
async function importClips(files){
  snap();
  for(const f of files){const mid=await addMedia(f); if(!mid) continue; const m=MEDIA[mid];
    S.clips.push({id:nid('c'),mid,name:m.name,in:0,out:m.kind==='image'?3:m.dur,speed:1,aud:false,kb:m.kind==='image'});}
  relayout(); refreshAll(); draw();
}
async function importAudio(f,slot){const mid=await addMedia(f,'audio'); if(!mid) return; snap(); S[slot]={mid,name:f.name,vol:slot==='voice'?1:.35,offset:0}; relayout(); refreshAll();}
function parseSRT(txt){const out=[]; txt.replace(/\r/g,'').split(/\n\n+/).forEach(b=>{const L=b.split('\n').filter(Boolean); const i=L.findIndex(l=>l.includes('-->')); if(i<0) return;
  const m=L[i].match(/(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)/); if(!m) return; const f=(h,mi,s,ms)=>(+h)*3600+(+mi)*60+(+s)+(+ms)/1000; out.push({start:f(...m.slice(1,5)),end:f(...m.slice(5,9)),text:L.slice(i+1).join('\n')});}); return out;}

/* ---------- audio ---------- */
function ensureAudio(){
  if(!actx){actx=new (window.AudioContext||window.webkitAudioContext)(); adest=actx.createMediaStreamDestination();}
  if(actx.state==='suspended') actx.resume();
  Object.values(MEDIA).forEach(m=>{if(m.kind==='image'||m.node) return; try{const src=actx.createMediaElementSource(m.el); const g=actx.createGain(); src.connect(g); g.connect(actx.destination); g.connect(adest); m.node=g;}catch(_){}});
}
function setGain(m,v){if(m&&m.node) m.node.gain.value=v;}
function syncAudioEl(slotObj,tt,opts){
  if(!slotObj) return; const m=MEDIA[slotObj.mid]; if(!m) return; const target=tt-slotObj.offset;
  const inRange=target>=0&&(opts.loop||target<m.dur);
  if(playing&&inRange){const want=opts.loop?target%m.dur:target; if(m.el.paused||Math.abs(m.el.currentTime-want)>0.35){m.el.currentTime=want; m.el.play().catch(()=>{});}} else if(!m.el.paused) m.el.pause();
}

/* ---------- rendu ---------- */
function dims(){return FORMATS[S.fmt];}
function wrap(c,text,maxW){const out=[]; text.split('\n').forEach(par=>{let line=''; par.split(/\s+/).forEach(w=>{const test=line?line+' '+w:w; if(c.measureText(test).width>maxW&&line){out.push(line); line=w;} else line=test;}); out.push(line);}); return out;}
function drawText(c,txt,W,H,{size,pos,style}){
  const s=size*W/1080; c.save(); c.font='800 '+s+'px Inter, "Noto Sans Arabic", sans-serif'; c.textAlign='center'; c.textBaseline='top';
  if(/[؀-ۿ]/.test(txt)) c.direction='rtl'; const lines=wrap(c,txt,W*.86); const lh=s*1.22; const y0=H*SAFE[pos];
  if(style==='label'){lines.forEach((l,i)=>{const w=c.measureText(l).width+s*.7; const y=y0+i*(lh+s*.12); c.fillStyle='#ffd23f'; c.beginPath(); c.roundRect(W/2-w/2,y,w,lh,s*.18); c.fill(); c.fillStyle='#1f2328'; c.fillText(l,W/2,y+(lh-s)/2*1.1);});}
  else{c.lineJoin='round'; c.lineWidth=s*.22; c.strokeStyle='#000'; c.fillStyle='#fff'; lines.forEach((l,i)=>{c.strokeText(l,W/2,y0+i*lh); c.fillText(l,W/2,y0+i*lh);});}
  c.restore();
}
function cover(c,src,sw,sh,W,H,z){const k=Math.max(W/sw,H/sh)*z; const w=sw*k,h=sh*k; c.drawImage(src,(W-w)/2,(H-h)/2,w,h);}
function draw(){
  const [W,H]=dims(); if(canvas.width!==W||canvas.height!==H){canvas.width=W; canvas.height=H;}
  const c=ctx2d; c.fillStyle='#000'; c.fillRect(0,0,W,H);
  const a=activeClip(t);
  if(a){const cl=a.c, m=MEDIA[cl.mid]; const p=Math.min(1,(t-a.start)/a.dur);
    if(!m){const g=c.createLinearGradient(0,0,W,H); g.addColorStop(0,'#7b1e3a'); g.addColorStop(1,'#3a0f1c'); c.fillStyle=g; c.fillRect(0,0,W,H); c.fillStyle='rgba(255,255,255,.75)'; c.font='600 '+(W*.04)+'px Inter,sans-serif'; c.textAlign='center'; c.fillText('Plan à filmer',W/2,H*.4); c.font='500 '+(W*.034)+'px Inter,sans-serif'; wrap(c,cl.name||'',W*.8).forEach((l,i)=>c.fillText(l,W/2,H*.46+i*W*.045));}
    else if(m.kind==='image'){cover(c,m.el,m.w,m.h,W,H,cl.kb?1+.08*p:1);}
    else if(m.kind==='video'&&m.el.readyState>=2){cover(c,m.el,m.w||W,m.h||H,W,H,1);}
  }
  S.texts.forEach(q=>{if(t>=q.start&&t<q.start+q.dur) drawText(c,q.text,W,H,q);});
  const sb=S.subs.find(q=>t>=q.start&&t<q.end); if(sb) drawText(c,sb.text,W,H,{size:S.subSize,pos:S.subPos,style:'plain'});
  const u=W/1080; c.save(); c.textBaseline='middle';
  if(S.banner){c.font='700 '+(26*u)+'px Inter,sans-serif'; const tx='BROUILLON · voix et son provisoires, ne pas publier'; const w=c.measureText(tx).width+30*u; c.fillStyle='#fff'; c.beginPath(); c.roundRect((W-w)/2,H*.035,w,42*u,8*u); c.fill(); c.fillStyle='#b42318'; c.textAlign='center'; c.fillText(tx,W/2,H*.035+21*u);}
  c.font='600 '+(26*u)+'px Inter,sans-serif'; c.textAlign='left'; c.fillStyle='rgba(255,255,255,.9)'; c.shadowColor='rgba(0,0,0,.6)'; c.shadowBlur=6;
  if(S.ai) c.fillText('Contenu généré par IA',60*u,H-(H>W?500:60)*u);
  if(S.handle) c.fillText(`@jaouadsrecipes`,60*u,H-(H>W?460:20)*u-(H>W?0:28*u));   // backticks: a quoted @name means an icon here
  c.restore();
}

/* ---------- lecture ---------- */
function syncMedia(){
  const a=activeClip(t);
  lay.forEach(l=>{const m=MEDIA[l.c.mid]; if(!m||m.kind!=='video') return; if(l!==a){ if(!m.el.paused) m.el.pause(); }});
  if(a){const m=MEDIA[a.c.mid]; if(m&&m.kind==='video'){const want=a.c.in+(t-a.start)*(a.c.speed||1); m.el.playbackRate=a.c.speed||1;
    if(playing){ if(m.el.paused||Math.abs(m.el.currentTime-want)>0.35){m.el.currentTime=Math.min(want,m.dur-.05); m.el.play().catch(()=>{});} setGain(m,a.c.aud?1:0);} else { if(Math.abs(m.el.currentTime-want)>0.04) m.el.currentTime=Math.min(want,m.dur-.05); }}}
  syncAudioEl(S.voice,t,{loop:false}); syncAudioEl(S.music,t,{loop:true});
  if(S.voice) setGain(MEDIA[S.voice.mid],S.voice.vol);
  if(S.music){const vm=S.voice&&MEDIA[S.voice.mid]; const talking=S.duck&&S.voice&&playing&&t>=S.voice.offset&&t<S.voice.offset+(vm?vm.dur:0); setGain(MEDIA[S.music.mid],S.music.vol*(talking?.3:1));}
}
function tick(){
  if(playing){t=(performance.now()-t0)/1000; if(t>=total){t=total; stop(); if(recorder) finishExport();}}
  syncMedia(); draw(); updateTime(); raf=requestAnimationFrame(tick);
}
function play(){if(playing) return; ensureAudio(); if(t>=total-.02) t=0; playing=true; t0=performance.now()-t*1000; withIcon($e.play,'pause','Pause');}
function stop(){playing=false; withIcon($e.play,'play','Lecture'); Object.values(MEDIA).forEach(m=>{if(m.el&&m.el.pause) m.el.pause();});}
function seek(x){t=Math.max(0,Math.min(total,x)); if(playing) t0=performance.now()-t*1000; syncMedia(); draw(); updateTime();}

/* ---------- export ---------- */
function pickMime(){return ['video/mp4;codecs=avc1.42E01E,mp4a.40.2','video/mp4','video/webm;codecs=vp9,opus','video/webm;codecs=vp8,opus','video/webm'].find(m=>window.MediaRecorder&&MediaRecorder.isTypeSupported(m));}
function startExport(){
  if(!total||!S.clips.length&&!S.texts.length){alert('Ajoute au moins un plan.'); return;}
  const mime=pickMime(); if(!mime){alert('Ce navigateur ne sait pas enregistrer la vidéo. Utilise Chrome ou Edge.'); return;}
  stop(); ensureAudio(); t=0; syncMedia(); draw();
  const vs=canvas.captureStream(30); const tracks=[...vs.getVideoTracks(),...adest.stream.getAudioTracks()]; const st=new MediaStream(tracks);
  chunks=[]; recorder=new MediaRecorder(st,{mimeType:mime,videoBitsPerSecond:8e6}); recorder.mime=mime; recorder.ondataavailable=e=>{if(e.data.size) chunks.push(e.data);};
  recorder.start(250); $e.exp.disabled=true; $e.exp.textContent='Enregistrement…'; play();
}
function finishExport(){
  const r=recorder; recorder=null; r.onstop=()=>{const ext=r.mime.startsWith('video/mp4')?'mp4':'webm'; const blob=new Blob(chunks,{type:r.mime.split(';')[0]}); const a=document.createElement('a'); a.href=URL.createObjectURL(blob); a.download='jaouad_montage.'+ext; a.click(); $e.exp.disabled=false; withIcon($e.exp,'download','Exporter la vidéo'); $e.msg.textContent='Export terminé : jaouad_montage.'+ext+' ('+(blob.size/1e6).toFixed(1)+' Mo). Garde la version sans bandeau pour publier.'; window.LAST_EXPORT={size:blob.size,ext};}; r.stop();
}

/* ---------- actions ---------- */
function selected(){const s=S.sel; if(!s) return null; return s.kind==='clip'?S.clips.find(c=>c.id===s.id):s.kind==='text'?S.texts.find(c=>c.id===s.id):null;}
function split(){const a=activeClip(t); if(!a) return; const c=a.c; const m=MEDIA[c.mid]; const lt=c.in+(t-a.start)*(c.speed||1); if(lt<=c.in+.1||lt>=c.out-.1) return; snap();
  const i=S.clips.indexOf(c); const c2=Object.assign({},c,{id:nid('c'),in:lt}); c.out=lt; S.clips.splice(i+1,0,c2); relayout(); refreshAll();}
function delSel(){const s=S.sel; if(!s) return; snap(); if(s.kind==='clip') S.clips=S.clips.filter(c=>c.id!==s.id); else if(s.kind==='text') S.texts=S.texts.filter(c=>c.id!==s.id); S.sel=null; relayout(); refreshAll(); draw();}
function move(d){const s=S.sel; if(!s||s.kind!=='clip') return; const i=S.clips.findIndex(c=>c.id===s.id), j=i+d; if(j<0||j>=S.clips.length) return; snap(); [S.clips[i],S.clips[j]]=[S.clips[j],S.clips[i]]; relayout(); refreshAll();}
function addText(txt,start,dur,pos,style,size){snap(); const q={id:nid('t'),text:txt||'MOT-CLÉ',start:start??t,dur:dur||2.5,pos:pos||'centre',style:style||'label',size:size||110}; S.texts.push(q); S.sel={kind:'text',id:q.id}; relayout(); refreshAll(); draw();}
function applySeed(){
  const sd=window.EDITOR_SEED; if(!sd||!mounted) return; window.EDITOR_SEED=null; snap(); S=fresh(); S.fmt='9:16'; let x=0;
  (sd.lines&&sd.lines.length?sd.lines:sd.scenes).forEach((ln,i)=>{S.clips.push({id:nid('c'),mid:null,name:ln,in:0,out:3,speed:1,aud:false,kb:false});
    const kw=sd.scenes&&sd.scenes[i]; if(kw) S.texts.push({id:nid('t'),text:kw,start:x,dur:3,pos:'haut',style:'label',size:84}); x+=3;});
  if(sd.hook) S.texts.unshift({id:nid('t'),text:sd.hook,start:0,dur:2.5,pos:'centre',style:'label',size:96});
  t=0; relayout(); refreshAll(); draw(); $e.msg.textContent='Storyboard « '+sd.title+' » créé : remplace chaque plan par ta vidéo (bouton « Remplacer le média »).';
}
window.EDITOR_SEED_APPLY=applySeed;
async function replaceMedia(file){const c=selected(); if(!c||!c.mid&&c.mid!==null||S.sel.kind!=='clip') return; const mid=await addMedia(file); if(!mid) return; snap(); const m=MEDIA[mid]; c.mid=mid; c.name=file.name; c.in=0; c.out=m.kind==='image'?3:Math.min(m.dur,c.out>0.2?Math.max(c.out,3):m.dur); c.kb=m.kind==='image'; relayout(); refreshAll(); draw();}

/* ---------- interface ---------- */
function mk(tag,cls,txt){return el(tag,cls,txt);}
function btn(label,fn,cls){const b=lab(mk('button','btn sm '+(cls||''),label),label); b.type='button'; b.onclick=fn; return b;}
function lab(n,label){const m=/^@([a-z0-9-]+)\s?(.*)$/.exec(label); if(m) withIcon(n,m[1],m[2]); return n;}
function fileBtn(label,accept,multiple,fn){const l=lab(mk('label','btn sm',label),label); l.style.cursor='pointer'; const i=document.createElement('input'); i.type='file'; i.accept=accept; i.multiple=!!multiple; i.style.display='none'; i.onchange=()=>{if(i.files.length) fn([...i.files]); i.value='';}; l.append(i); return l;}
function row(label,node){const r=mk('div','row'); r.append(mk('label','',label),node); return r;}
function inp(type,val,fn,attrs){const i=document.createElement('input'); i.type=type; i.value=val; Object.assign(i,attrs||{}); i.oninput=()=>fn(type==='number'||type==='range'?parseFloat(i.value)||0:i.value); i.onchange=()=>{}; return i;}
function sel(opts,val,fn){const s=document.createElement('select'); opts.forEach(([v,l])=>s.append(new Option(l,v))); s.value=val; s.onchange=()=>fn(s.value); return s;}

function updateTime(){if($e.time) $e.time.textContent=fmt2(t)+' / '+fmt2(total)+' s'; if($e.head) $e.head.style.left=(total?t/total*100:0)+'%'; if($e.scrub&&document.activeElement!==$e.scrub){$e.scrub.max=total; $e.scrub.value=t;}}
function refreshAll(){drawTimeline(); drawProps(); updateTime();}
function seg(track,cls,start,dur,label,onSel,isSel){const d=mk('div','seg '+cls+(isSel?' sel':''),label); d.style.left=(total?start/total*100:0)+'%'; d.style.width=Math.max(.8,total?dur/total*100:0)+'%'; d.onclick=e=>{e.stopPropagation(); onSel(); seek(start);}; track.append(d);}
function drawTimeline(){
  const T=$e.tl; T.textContent=''; const mkTrack=(name)=>{T.append(mk('div','hint',name)); const tr=mk('div','track'); T.append(tr); tr.onclick=e=>{const r=tr.getBoundingClientRect(); seek((e.clientX-r.left)/r.width*total);}; return tr;};
  const v=mkTrack('Plans (vidéo / image)'); lay.forEach(l=>seg(v,'',l.start,l.dur,(S.clips.indexOf(l.c)+1)+'. '+(l.c.name||''),()=>{S.sel={kind:'clip',id:l.c.id}; refreshAll();},S.sel&&S.sel.id===l.c.id));
  const tt=mkTrack('Mots-clés à l’écran'); S.texts.forEach(q=>seg(tt,'txt',q.start,q.dur,q.text,()=>{S.sel={kind:'text',id:q.id}; refreshAll();},S.sel&&S.sel.id===q.id));
  const ss=mkTrack('Sous-titres'); S.subs.forEach(q=>seg(ss,'sub',q.start,q.end-q.start,q.text.replace(/\n/g,' '),()=>{},false));
  const au=mkTrack('Voix et musique'); [['voice','Voix'],['music','Musique']].forEach(([k,l],i)=>{const o=S[k]; if(!o) return; const m=MEDIA[o.mid]; const d=m?(k==='music'?total:Math.min(m.dur,Math.max(0,total-o.offset))):0; seg(au,'aud',o.offset,d,l+' · '+o.name,()=>{},false);});
  [v,tt,ss,au].forEach(tr=>{const h=mk('div','play'); tr.append(h); tr._h=h;}); $e.head=null; $e.heads=[v,tt,ss,au].map(x=>x._h);
  $e.head={style:{set left(p){$e.heads.forEach(h=>h.style.left=p);}}};
}
function drawProps(){
  const P=$e.props; P.textContent=''; const s=S.sel; const o=selected();
  if(o&&s.kind==='clip'){const m=MEDIA[o.mid]; const box=mk('div','panel'); box.append(mk('h4','','Plan : '+(o.name||'')));
    box.append(row('Début (s)',inp('number',fmt2(o.in),v=>{o.in=Math.min(Math.max(0,v),o.out-.2); relayout(); drawTimeline();},{step:.1,min:0})));
    box.append(row('Fin (s)',inp('number',fmt2(o.out),v=>{o.out=Math.max(o.in+.2,Math.min(v,m?m.dur:99)); relayout(); drawTimeline();},{step:.1,min:.2})));
    if(m&&m.kind==='image') box.append(row('Durée (s)',inp('number',fmt2(o.out-o.in),v=>{o.out=o.in+Math.max(.5,v); relayout(); drawTimeline();},{step:.5,min:.5})));
    box.append(row('Vitesse',sel([['0.5','0,5×'],['0.75','0,75×'],['1','1×'],['1.25','1,25×'],['1.5','1,5×'],['2','2×']],String(o.speed),v=>{snap(); o.speed=parseFloat(v); relayout(); refreshAll();})));
    if(!m||m.kind==='video'){const l=mk('label','row'); const c=document.createElement('input'); c.type='checkbox'; c.checked=o.aud; c.onchange=()=>{o.aud=c.checked;}; l.append(c,mk('span','','Garder le son d’origine')); box.append(l);}
    if(m&&m.kind==='image'){const l=mk('label','row'); const c=document.createElement('input'); c.type='checkbox'; c.checked=o.kb; c.onchange=()=>{o.kb=c.checked;}; l.append(c,mk('span','','Zoom lent (effet caméra)')); box.append(l);}
    const b=mk('div','ctrl'); b.append(btn('Avancer',()=>move(-1)),btn('Reculer',()=>move(1)),fileBtn('Remplacer le média','video/*,image/*',false,f=>replaceMedia(f[0])),btn('Supprimer',delSel)); box.append(b); P.append(box);}
  else if(o&&s.kind==='text'){const box=mk('div','panel'); box.append(mk('h4','','Mot-clé à l’écran'));
    const ti=document.createElement('input'); ti.type='text'; ti.value=o.text; ti.oninput=()=>{o.text=ti.value; drawTimeline(); draw();}; box.append(row('Texte',ti));
    box.append(row('Début (s)',inp('number',fmt2(o.start),v=>{o.start=Math.max(0,v); relayout(); drawTimeline();},{step:.1,min:0})));
    box.append(row('Durée (s)',inp('number',fmt2(o.dur),v=>{o.dur=Math.max(.3,v); relayout(); drawTimeline();},{step:.1,min:.3})));
    box.append(row('Position',sel([['haut','Haut'],['centre','Centre'],['bas','Bas (zone sous-titres)']],o.pos,v=>{o.pos=v; draw();})));
    box.append(row('Style',sel([['label','Étiquette jaune'],['plain','Blanc contour noir']],o.style,v=>{o.style=v; draw();})));
    box.append(row('Taille',inp('range',o.size,v=>{o.size=v; draw();},{min:40,max:180,step:2})));
    const b=mk('div','ctrl'); b.append(btn('Supprimer',delSel)); box.append(b); P.append(box);}
  else P.append(mk('div','panel hint','Sélectionne un plan ou un mot-clé dans la timeline pour le régler. Raccourcis : Espace = lecture, S = couper, Suppr = supprimer.'));
  // global
  const g=mk('div','panel'); g.append(mk('h4','','Projet'));
  g.append(row('Format',sel(Object.keys(FORMATS).map(k=>[k,k]),S.fmt,v=>{snap(); S.fmt=v; draw();})));
  const mkChk=(label,key)=>{const l=mk('label','row'); const c=document.createElement('input'); c.type='checkbox'; c.checked=S[key]; c.onchange=()=>{S[key]=c.checked; draw();}; l.append(c,mk('span','',label)); return l;};
  g.append(mkChk('Bandeau « BROUILLON » (à retirer pour publier)','banner'),mkChk('Mention « Contenu généré par IA »','ai'),mkChk('Identifiant @jaouadsrecipes','handle'));
  if(S.subs.length){g.append(row('Sous-titres',inp('range',S.subSize,v=>{S.subSize=v; draw();},{min:32,max:90,step:2}))); g.append(row('Position',sel([['haut','Haut'],['centre','Centre'],['bas','Bas']],S.subPos,v=>{S.subPos=v; draw();})));}
  P.append(g);
  const a=mk('div','panel'); a.append(mk('h4','','Audio'));
  [['voice','Voix de Jaouad'],['music','Musique']].forEach(([k,l])=>{const o=S[k]; if(!o) return; a.append(mk('div','hint',l+' : '+o.name)); a.append(row('Volume',inp('range',o.vol,v=>{o.vol=v;},{min:0,max:1,step:.05}))); a.append(row('Décalage (s)',inp('number',o.offset,v=>{o.offset=v; drawTimeline();},{step:.1})));});
  if(S.music&&S.voice){const l=mk('label','row'); const c=document.createElement('input'); c.type='checkbox'; c.checked=S.duck; c.onchange=()=>{S.duck=c.checked;}; l.append(c,mk('span','','Baisser la musique pendant la voix')); a.append(l);}
  if(!S.voice&&!S.music) a.append(mk('div','hint','Importe la voix enregistrée par Jaouad et sa musique (fichiers dont il a les droits).'));
  P.append(a);
}

function save(){const blob=new Blob([JSON.stringify({version:1,state:S,media:Object.fromEntries(Object.entries(MEDIA).map(([k,m])=>[k,m.name]))},null,1)],{type:'application/json'}); const a=document.createElement('a'); a.href=URL.createObjectURL(blob); a.download='projet_montage.json'; a.click();}
async function load(file){const j=JSON.parse(await file.text()); snap(); S=Object.assign(fresh(),j.state); S.clips.forEach(c=>{if(!MEDIA[c.mid]){c.mid=null;}}); if(S.voice&&!MEDIA[S.voice.mid]) S.voice=null; if(S.music&&!MEDIA[S.music.mid]) S.music=null; relayout(); refreshAll(); draw(); $e.msg.textContent='Projet chargé : relie les médias avec « Remplacer le média ».';}

MOUNT.editeur=sec=>{
  S=fresh(); mounted=true;
  sec.append(mk('h2','','Éditeur vidéo'),mk('p','lead','Montage vertical façon CapCut, dans le navigateur : tes fichiers restent sur ton appareil. Importe les plans filmés, la voix et la musique de Jaouad, ajoute les mots-clés géants et les sous-titres (SRT produits par `saga`), puis exporte. Depuis une idée de la banque ou de « Reels vie réelle », le bouton « Monter dans l’éditeur » crée un storyboard prêt à remplir.'));
  const bar=mk('div','ctrl');
  bar.append(fileBtn('@plus Vidéos / images','video/*,image/*',true,importClips),fileBtn('@mic Voix','audio/*,video/*',false,f=>importAudio(f[0],'voice')),fileBtn('@music Musique','audio/*',false,f=>importAudio(f[0],'music')),
    fileBtn('@message-square Sous-titres .srt','.srt,.vtt,text/plain',false,async f=>{snap(); S.subs=parseSRT(await f[0].text()); relayout(); refreshAll(); draw();}),
    btn('@plus Mot-clé',()=>addText()),btn('@scissors Couper (S)',split),btn('@undo-2 Annuler',undo),btn('@redo-2 Rétablir',redo),btn('@save Projet',save),fileBtn('@folder-open Ouvrir','.json',false,f=>load(f[0])));
  sec.append(bar);
  const wrapEd=mk('div','ed'); const left=mk('div'); const right=mk('div');
  $e.props=mk('div'); left.append($e.props);
  const stage=mk('div','stage'); canvas=document.createElement('canvas'); canvas.width=1080; canvas.height=1920; stage.append(canvas); ctx2d=canvas.getContext('2d'); if(!ctx2d.roundRect) ctx2d.roundRect=function(x,y,w,h){this.rect(x,y,w,h);};
  const ctrl=mk('div','ctrl'); $e.play=btn('@play Lecture',()=>playing?stop():play(),'pri'); $e.time=mk('span','hint','0,00 / 0,00 s'); $e.scrub=document.createElement('input'); $e.scrub.type='range'; $e.scrub.min=0; $e.scrub.max=1; $e.scrub.step=.01; $e.scrub.value=0; $e.scrub.style.flex='1'; $e.scrub.oninput=()=>seek(parseFloat($e.scrub.value));
  $e.exp=btn('@download Exporter la vidéo',startExport,'pri'); const png=btn('@image Image',()=>{canvas.toBlob(b=>{const a=document.createElement('a'); a.href=URL.createObjectURL(b); a.download='couverture.png'; a.click();});});
  ctrl.append($e.play,$e.scrub,$e.time,png,$e.exp); right.append(stage,ctrl);
  $e.tl=mk('div','tl'); right.append($e.tl); $e.msg=mk('p','hint','Export : enregistrement en temps réel (la durée de la vidéo). MP4 si ton navigateur le permet, sinon WebM ; convertis avec ffmpeg si besoin. Une voix ou une musique doit être libre de droits.'); right.append($e.msg);
  wrapEd.append(left,right); sec.append(wrapEd);
  window.addEventListener('keydown',e=>{if(!sec.classList.contains('on')||/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return; if(e.code==='Space'){e.preventDefault(); playing?stop():play();} else if(e.key==='s') split(); else if(e.key==='Delete'||e.key==='Backspace') delSel();});
  window.EDITOR_API={state:()=>S,media:()=>MEDIA,seek,play,stop,total:()=>total,t:()=>t,exportNow:startExport};
  relayout(); refreshAll(); draw(); tick(); if(window.EDITOR_SEED) applySeed();
};
})();
