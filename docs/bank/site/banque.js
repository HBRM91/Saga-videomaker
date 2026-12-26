(function(){
let DATA = [], RES = [], D = null, view = 'bank';
const RISK = {low:'faible', medium:'moyen', high:'élevé'}, RISKN={high:0,medium:1,low:2};
const ROLE = {hook:'Accroche', step:'Étape', result:'Résultat', limit:'Limite du test', cta:'Fin : partage WhatsApp'};
const VERD = {pass:'validé', revise:'à revoir (corrigé)', block:'à ne pas utiliser en l’état'};
const VAGUE = {1:'vague 1 · maintenant',2:'vague 2 · avant Ramadan',3:'vague 3 · avant l’Aïd',4:'vague 4 · réserve'};
const STAT = {supported:'vérifié', partly:'partiel', unsupported:'non étayé', false:'croyance fausse', risky:'pratique risquée'};
const ST = Object.fromEntries(SUIVI.STATES), STN = SUIVI.STATES.map(s=>s[0]);
function stripTags(t){return (t||'').replace(/\[[a-z ]+\]\s*/gi,'').trim();}
const catOf = e => e.categorie || ((D&&D.classement_banque)||{})[String(e.rank)] || '';
const kwOf = e => (e.mots_cles||[]);
function kwChips(e){const w=el('div','kw'); kwOf(e).forEach(k=>{const b=el('button','kwc',k); b.type='button'; b.onclick=ev=>{ev.stopPropagation(); const q=document.getElementById('q'); q.value=k; q.dispatchEvent(new Event('input',{bubbles:true})); q.scrollIntoView({behavior:'smooth',block:'center'});}; w.append(b);}); return w;}
const keyOf = e => e.rank!==undefined ? String(e.rank) : e.id;
function stateOf(e){const s=SUIVI.get()[keyOf(e)]; if(s&&s.s) return s.s; return e.rank!==undefined&&e.idea.statut?'monte':'idee';}

function suiviBox(key, def, onChange){
  const cur=SUIVI.get()[key]||{}; const box=el('div','suivi');
  const sel=el('select'); SUIVI.STATES.forEach(([v,l])=>sel.append(new Option(l,v))); sel.value=cur.s||def;
  const ta=el('textarea'); ta.placeholder='Note de Jaouad ou de l’équipe (ce qu’il corrige, ce qu’il a filmé, la date de publication…)'; ta.value=cur.note||'';
  sel.onchange=()=>{SUIVI.set(key,{s:sel.value,date:new Date().toISOString().slice(0,10)}); onChange&&onChange();};
  ta.oninput=()=>SUIVI.set(key,{note:ta.value});
  box.append(sel,ta); return box;
}
function ctx(i){return {sujet:i.working_title, angle:(i.angle||'')+' · peur : '+(i.peur||''), source:'voir la fiche de vérification', produit:i.working_title, lieu:'cuisine', invite:'à définir', peur:i.peur||''};}

function declinaisons(e){
  const r=e.rank, wrap=el('div','decl'); if(!D){return wrap;}
  const li=D.linkedin.posts.filter(p=>p.banque===r), rv=D.reels_vie.filter(x=>x.banque===r);
  wrap.append(el('b','','Déclinaisons déjà prévues : '));
  if(!li.length&&!rv.length) wrap.append(document.createTextNode('aucune pour l’instant — génère un prompt ci-dessous.'));
  li.forEach(p=>{const a=el('a','','LinkedIn '+p.id.replace('li-','#')+' · '+p.titre); a.href='#linkedin'; wrap.append(el('div','',''),a);});
  rv.forEach(x=>{const a=el('a','','Reel vie réelle '+x.id.replace('rv-','#')+' · '+x.titre); a.href='#reels'; wrap.append(el('div','',''),a);});
  const bt=el('div','btns');
  const mkp=(label,id,extra)=>copyBtn(label,()=>buildPrompt(D,id,ctx(e.idea),extra));
  bt.append(mkp('Prompt : post LinkedIn','linkedin','Source à utiliser : '+((e.script.factcheck||{}).sources||[]).slice(0,2).join(', ')+'\nScript de référence (FR) :\n'+(e.script.fr_reference||[]).join('\n')),
    mkp('Prompt : reel vie réelle','reel','Plan réel déjà prévu : '+(e.idea.preuve_reelle||'')),
    mkp('Prompt : épisode de podcast','podcast','Sources déjà vérifiées : '+((e.script.factcheck||{}).sources||[]).slice(0,2).join(', ')));
  wrap.append(bt); return wrap;
}

function fabBtn(ref){const b=withIcon(el('button','btn pri'),'wand-sparkles','Créer le dossier de tournage'); b.type='button'; b.onclick=()=>{try{sessionStorage.setItem('studio.fabrique.pending',JSON.stringify(ref));}catch(_){} if(location.hash==='#fabrique') document.dispatchEvent(new Event('fabrique:pending')); else location.hash='#fabrique';}; return b;}
function card(e){
  const i=e.idea, s=e.script||{}, fr=s.fr_reference||[];
  const c=el('div','card'); const key=keyOf(e);
  const h=el('button','head'); h.type='button';
  const t=el('div','t'); t.append(el('span','n',String(e.rank).padStart(2,'0')), document.createTextNode(i.working_title));
  const tags=el('div','tags');
  const stTag=el('span','tag s-'+stateOf(e),ST[stateOf(e)]); stTag.className='tag s-'+stateOf(e); e._stTag=stTag;
  tags.append(stTag, el('span','tag',i.series_fr||i.series));
  if(i.claim_risk&&i.claim_risk!=='low') tags.append(el('span','tag risk-'+i.claim_risk,'risque '+(RISK[i.claim_risk]||i.claim_risk)));
  if(i.statut) tags.append(el('span','tag statut',i.statut));
  const meta=el('div','meta'); meta.textContent=[i.publish_window||'toute l’année', catOf(e), i.peur, i.vague?VAGUE[i.vague]:'', i.claim_risk==='low'?'risque faible':''].filter(Boolean).join(' · ');
  const nsrc=((s.factcheck||{}).sources||[]).length; if(!nsrc) tags.append(el('span','tag risk-high','sans source'));
  const weak=((s.factcheck||{}).claims||[]).filter(x=>['partly','unsupported','risky','false'].includes(x.status)).length;
  if(weak) tags.append(withIcon(el('span','tag risk-medium'),'triangle-alert',weak+' point'+(weak>1?'s':'')+' à vérifier'));
  const ht=s.hook_title||{}; const hk={fr:(ht.fr||''), ary:(ht.ary||'')}; const hook=el('div','hook'); hook.append(document.createTextNode(hk.fr||'')); hook.append(el('span','ar',hk.ary||''));
  h.append(t,tags,meta,hook); h.onclick=()=>c.classList.toggle('open');
  const b=el('div','body');
  b.append(suiviBox(key,i.statut?'monte':'idee',()=>{const v=stateOf(e); stTag.textContent=ST[v]; stTag.className='tag s-'+v; dash();}));
  b.append(el('div','why','Pourquoi ça marche au Maroc : '+(i.why_it_works||'')));
  if(i.preuve_reelle) b.append(el('div','preuve','Plan réel à filmer (1 plan) : '+i.preuve_reelle));
  (s.scenes||[]).forEach((sc,k)=>{
    const d=el('div','scene');
    d.append(el('div','lab',(k+1)+' · '+(ROLE[sc.role]||sc.role)+(sc.visual==='avatar'?' · avatar à l’écran':' · plan')));
    d.append(el('div','ar',stripTags(sc.text)));
    if(fr[k]) d.append(el('div','fr','Repère FR : '+fr[k]));
    if(sc.on_screen) d.append(el('div','ecran','À l’écran : '+sc.on_screen));
    b.append(d);
  });
  const fc=s.factcheck;
  if(fc){
    const f=el('div','fc'); f.append(el('span','badge '+(fc.verdict||''),'Vérification : '+(VERD[fc.verdict]||fc.verdict||'non vérifié')));
    if(fc.claims&&fc.claims.length){const ul=el('ul'); fc.claims.forEach(x=>ul.append(el('li','','['+(STAT[x.status]||x.status)+'] '+x.claim+(x.note?' — '+x.note:'')))); f.append(ul);}
    if(fc.issues&&fc.issues.length) f.append(el('div','', 'Points relevés : '+fc.issues.join(' ; ')));
    if(fc.required_disclaimer) f.append(el('div','', 'À ajouter en description : '+fc.required_disclaimer));
    if(fc.sources&&fc.sources.length){const ul=el('ul'); fc.sources.slice(0,4).forEach(u=>{const li=el('li'); const a=el('a','',u); a.href=u; a.target='_blank'; a.rel='noopener'; li.append(a); ul.append(li);}); f.append(el('div','','Sources :'),ul);} else f.append(el('div','lint-bad','Aucune source enregistrée : à sourcer avant publication (voir l’onglet Sources).'));
    b.append(f);
  }
  if(i.commentaire_epingle) b.append(el('div','epingle','Commentaire à épingler : '+i.commentaire_epingle));
  if(i.verify) b.append(el('div','valider','À faire valider par Jaouad : '+i.verify));
  b.append(declinaisons(e));
  const btns=el('div','btns');
  btns.append(copyBtn('Copier le script (darija)',()=>(s.scenes||[]).map((sc,k)=>(k+1)+'. '+stripTags(sc.text)).join('\n\n')));
  const ed=withIcon(el('button','btn'),'scissors','Monter dans l’éditeur'); ed.type='button';
  ed.onclick=()=>{window.EDITOR_SEED={title:i.working_title,hook:ht.fr||'',scenes:(s.scenes||[]).map(x=>x.on_screen||'').filter(Boolean),lines:fr}; location.hash='#editeur'; if(window.EDITOR_SEED_APPLY) EDITOR_SEED_APPLY();};
  const wa=withIcon(el('button','btn'),'share-2','Carte WhatsApp'); wa.type='button'; wa.onclick=()=>{if(window.CARTE) CARTE.open(e);};
  btns.append(fabBtn({rank:e.rank}),ed,wa,copyBtn('Prompt : améliorer le script',()=>'Tu es l’assistant éditorial de Chef Jaouad. Améliore et vérifie ce script réflexe (48 mots max, accroche sans question, preuve réelle, fin partage WhatsApp) :\n\n'+fr.join('\n')+'\n\nSource à vérifier : '+((s.factcheck||{}).sources||[]).slice(0,2).join(', ')));
  b.append(btns);
  c.append(h,b); c._text=(catOf(e)+' '+i.working_title+' '+(i.angle||'')+' '+(i.why_it_works||'')+' '+(hk.fr||'')+' '+(hk.ary||'')+' '+(s.scenes||[]).map(x=>x.text).join(' ')).toLowerCase();
  return c;
}

function rcard(r){
  const c=el('div','card'); const h=el('button','head'); h.type='button';
  const t=el('div','t'); t.append(el('span','n',r.id.toUpperCase()), document.createTextNode(r.titre));
  const tags=el('div','tags'); const stTag=el('span','tag s-'+stateOf(r),ST[stateOf(r)]); r._stTag=stTag;
  tags.append(stTag, el('span','tag cat',catOf(r)), el('span','tag',(D.series&&D.series[r.serie])||r.serie), el('span','tag peur',r.peur), el('span','tag vague',VAGUE[r.vague]), r.banque?el('span','tag statut','script écrit : n° '+r.banque):el('span','tag risk-medium','à scripter et sourcer'));
  h.append(t,tags); h.onclick=()=>c.classList.toggle('open');
  const b=el('div','body');
  b.append(suiviBox(r.id,'idee',()=>{const v=stateOf(r); stTag.textContent=ST[v]; stTag.className='tag s-'+v; dash();}));
  if(kwOf(r).length) b.append(kwChips(r));
  if(r.accroche) b.append(el('div','accroche','Accroche proposée : '+r.accroche));
  b.append(el('div','preuve','Plan réel à filmer : '+r.preuve), el('div','valider','Source à trouver avant d’écrire : '+r.a_verifier), el('div','epingle','Angle LinkedIn : '+r.linkedin));
  const bt=el('div','btns');
  bt.append(fabBtn(String(r.id).startsWith('ia-')?{libre:r.titre}:{reserve:r.id}),copyBtn('Prompt : écrire et sourcer le script',()=>buildPrompt(D,'script',{sujet:r.titre,peur:r.peur},'ÉTAPE 1 : cherche d’abord les sources officielles (autorité sanitaire, règlement, source professionnelle) pour : '+r.a_verifier+'\nN’écris AUCUNE affirmation sans source. Si la source manque, dis-le au lieu d’inventer.\nPlan réel prévu : '+r.preuve)),
    copyBtn('Prompt : post LinkedIn',()=>buildPrompt(D,'linkedin',{sujet:r.titre,angle:r.linkedin,source:'à rechercher : '+r.a_verifier})));
  b.append(bt); c.append(h,b); c._text=(r.titre+' '+(r.accroche||'')+' '+catOf(r)+' '+kwOf(r).join(' ')+' '+r.peur+' '+r.preuve+' '+r.a_verifier+' '+r.linkedin).toLowerCase();
  return c;
}

function pct(n,tot){return tot?Math.round(n/tot*100):0;}
function dash(){
  const box=$('#dash'); box.textContent=''; const items=view==='bank'?DATA:RES; const counts={}; STN.forEach(s=>counts[s]=0); items.forEach(e=>counts[stateOf(e)]++);
  const g=el('div','dash');
  const k=(n,l,val)=>{const b=el('button','kpi'+(window._fst===val?' on':'')); b.type='button'; b.append(el('b','',String(n)),el('small','',l)); b.onclick=()=>{$('#fst').value=window._fst===val?'':val; window._fst=$('#fst').value; render(); dash();}; return b;};
  g.append(el('div','kpi')); g.firstChild.append(el('b','',String(items.length)),el('small','',view==='bank'?'scripts':'idées')); STN.forEach(s=>g.append(k(counts[s],ST[s],s)));
  box.append(g);
  const nv=[1,2,3,4].map(v=>items.filter(e=>(e.idea?e.idea.vague:e.vague)===v)); const done=e=>['monte','valide','publie'].includes(stateOf(e));
  const pr=el('div','box'); pr.append(el('h4','','Avancement par vague'));
  nv.forEach((arr,ix)=>{const d=arr.filter(done).length; const line=el('div','hint',VAGUE[ix+1]+' : '+d+' / '+arr.length+' prêtes (brouillon monté ou plus)'); const bar=el('div','bars'); const i1=el('i'); i1.style.cssText='width:'+pct(d,arr.length)+'%;background:var(--ok)'; bar.append(i1); pr.append(line,bar);});
  box.append(pr);
  const cats=(D.categories_reserve||[]).map(c=>[c,items.filter(e=>catOf(e)===c).length]).filter(x=>x[1]);
  if(cats.length){const cb=el('div','box'); cb.append(el('h4','','Par catégorie de mots-clés')); const row=el('div','catrow'); const fcSel=$('#fc');
    cats.forEach(([c,n])=>{const b=el('button','catchip'+(fcSel.value===c?' on':'')); b.type='button'; b.append(el('b','',String(n)),document.createTextNode(' '+c)); b.onclick=()=>{fcSel.value=fcSel.value===c?'':c; render(); dash();}; row.append(b);}); cb.append(row); box.append(cb);}
  const nxt=items.filter(e=>['idee','a_tourner'].includes(stateOf(e))).sort((a,b)=>((a.idea||a).vague-(b.idea||b).vague)||(((b.idea||{}).score||0)-((a.idea||{}).score||0)))[0];
  if(nxt){const n=el('div','next'); n.append(withIcon(el('span',''),'clapperboard','Prochaine à tourner : '),el('b','',(nxt.idea?nxt.idea.working_title:nxt.titre)+' ('+VAGUE[(nxt.idea||nxt).vague]+')')); const bt=el('button','btn sm','Ouvrir'); bt.type='button'; bt.onclick=()=>{ (nxt._card||nxt._rcard).classList.add('open'); (nxt._card||nxt._rcard).scrollIntoView({behavior:'smooth',block:'center'});}; n.append(bt); box.append(n);}
  const act=el('div','btns'); const ex=el('button','btn sm','Exporter le suivi'); ex.type='button'; ex.onclick=()=>{const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([JSON.stringify(SUIVI.get(),null,1)],{type:'application/json'})); a.download='suivi_banque.json'; a.click();};
  const im=el('label','btn sm','Importer le suivi'); im.style.cursor='pointer'; const fi=document.createElement('input'); fi.type='file'; fi.accept='.json'; fi.style.display='none'; fi.onchange=async()=>{try{const j=JSON.parse(await fi.files[0].text()); localStorage.setItem(SUIVI.key,JSON.stringify(Object.assign(SUIVI.get(),j))); location.reload();}catch(_){alert('Fichier de suivi invalide.');}}; im.append(fi); act.append(ex,im); box.append(act);
}

function render(){
  const q=$('#q').value.trim().toLowerCase(), fs=$('#fs').value, fr=$('#fr').value, fw=$('#fw').value, fv=$('#fv').value, fp=$('#fp').value, fc=$('#fc').value, fst=$('#fst').value, so=$('#so').value;
  const list=$('#list'); list.textContent=''; let n=0; const items=view==='bank'?DATA:RES;
  const get=e=>e.idea||e;
  let arr=items.filter(e=>{const i=get(e);
    if(fs&&i.series!==fs&&i.serie!==fs) return false; if(fr&&i.claim_risk!==fr) return false; if(fw&&(i.publish_window||'')!==fw) return false; if(fv&&String(i.vague)!==fv) return false; if(fp&&i.peur!==fp) return false; if(fc&&catOf(e)!==fc) return false; if(fst&&stateOf(e)!==fst) return false;
    const c=e._card||e._rcard; if(q&&!c._text.includes(q)) return false; return true;});
  if(so==='vague') arr.sort((a,b)=>(get(a).vague-get(b).vague)||((get(b).score||0)-(get(a).score||0)));
  else if(so==='risk') arr.sort((a,b)=>(RISKN[get(a).claim_risk]??3)-(RISKN[get(b).claim_risk]??3));
  else if(so==='statut') arr.sort((a,b)=>STN.indexOf(stateOf(b))-STN.indexOf(stateOf(a)));
  arr.forEach(e=>{list.append(e._card||e._rcard); n++;});
  if(!n) list.append(el('div','empty','Aucune idée ne correspond.'));
  $('#count').textContent=n+' idée'+(n>1?'s':'')+' sur '+items.length;
}

MOUNT.banque=async function(){
  try{
    [DATA,D]=await Promise.all([BANQUE,STUDIO]); RES=[...(D.idees_reserve||[]),...(()=>{try{return JSON.parse(localStorage.getItem('studio.reserve_ajout')||'[]');}catch(_){return [];}})()];
    D.series=Object.fromEntries(DATA.map(e=>[e.idea.series,e.idea.series_fr]));
    document.querySelector('.subtabs button[data-v="bank"]').textContent='Banque · '+DATA.length+' scripts';
    document.querySelector('.subtabs button[data-v="reserve"]').textContent='Réserve · '+RES.length+' idées';
    const series=[...new Map(DATA.map(e=>[e.idea.series,e.idea.series_fr||e.idea.series]))];
    series.forEach(([k,v])=>{const o=el('option','',v); o.value=k; $('#fs').append(o);});
    [...new Set(DATA.map(e=>e.idea.publish_window||''))].filter(Boolean).forEach(w=>{const o=el('option','',w); o.value=w; $('#fw').append(o);});
    [...new Set([...DATA.map(e=>e.idea.peur||''),...RES.map(r=>r.peur)])].filter(Boolean).forEach(w=>{const o=el('option','',w); o.value=w; $('#fp').append(o);});
    (D.categories_reserve||[]).forEach(c=>{const o=el('option','',c); o.value=c; $('#fc').append(o);});
    SUIVI.STATES.forEach(([v,l])=>$('#fst').append(new Option(l,v)));
    DATA.forEach(e=>e._card=card(e)); RES.forEach(r=>r._rcard=rcard(r));
    ['q','fs','fr','fw','fv','fp','fc','fst','so'].forEach(id=>$('#'+id).addEventListener('input',()=>{window._fst=$('#fst').value; render(); dash();}));
    document.querySelectorAll('.subtabs button').forEach(b=>b.onclick=()=>{document.querySelectorAll('.subtabs button').forEach(x=>x.classList.toggle('on',x===b));
      const base=b.dataset.v==='base'; $('#banque').classList.toggle('show-base',base); if(base){BASEVIEW.mount($('#base-view')); return;}
      view=b.dataset.v; $('#fst').value=''; window._fst=''; render(); dash();});
    render(); dash(); document.addEventListener('suivi:sync',()=>{render(); dash();});
  }catch(err){$('#list').textContent='Impossible de charger les données.';}
};
})();
