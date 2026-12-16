(function(){
let DATA = [];
const RISK = {low:'faible', medium:'moyen', high:'élevé'};
const ROLE = {hook:'Accroche', step:'Étape', result:'Résultat', limit:'Limite du test', cta:'Fin : partage WhatsApp'};
const VERD = {pass:'validé', revise:'à revoir (corrigé)', block:'à ne pas utiliser en l’état'};
const VAGUE = {1:'vague 1 · maintenant',2:'vague 2 · avant Ramadan',3:'vague 3 · avant l’Aïd',4:'vague 4 · réserve'};
const STAT = {supported:'vérifié', partly:'partiel', unsupported:'non étayé', false:'croyance fausse', risky:'pratique risquée'};
function stripTags(t){return (t||'').replace(/\[[a-z ]+\]\s*/gi,'').trim();}

function card(e){
  const i=e.idea, s=e.script||{}, fr=s.fr_reference||[];
  const c=el('div','card');
  const h=el('button','head'); h.type='button';
  const t=el('div','t'); t.append(el('span','n','#'+String(e.rank).padStart(2,'0')), document.createTextNode(i.working_title));
  const tags=el('div','tags');
  tags.append(el('span','tag',i.series_fr||i.series), el('span','tag risk-'+i.claim_risk,'risque '+(RISK[i.claim_risk]||i.claim_risk)), el('span','tag',i.publish_window||'toute l’année'));
  if(i.statut) tags.append(el('span','tag statut','🎬 '+i.statut));
  if(i.peur) tags.append(el('span','tag peur',i.peur));
  if(i.vague) tags.append(el('span','tag vague',VAGUE[i.vague]));
  const weak=((s.factcheck||{}).claims||[]).filter(x=>['partly','unsupported','risky','false'].includes(x.status)).length;
  if(weak) tags.append(el('span','tag risk-medium','⚠ '+weak+' point'+(weak>1?'s':'')+' à vérifier'));
  const ht=s.hook_title||{}; const hk={fr:(ht.fr||''), ary:(ht.ary||'')}; const hook=el('div','hook'); hook.append(document.createTextNode(hk.fr||'')); hook.append(el('span','ar',hk.ary||''));
  h.append(t,tags,hook); h.onclick=()=>c.classList.toggle('open');
  const b=el('div','body');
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
    if(fc.sources&&fc.sources.length){const ul=el('ul'); fc.sources.slice(0,4).forEach(u=>{const li=el('li'); const a=el('a','',u); a.href=u; a.target='_blank'; a.rel='noopener'; li.append(a); ul.append(li);}); f.append(el('div','','Sources :'),ul);}
    b.append(f);
  }
  if(i.commentaire_epingle) b.append(el('div','epingle','Commentaire à épingler : '+i.commentaire_epingle));
  if(i.verify) b.append(el('div','valider','À faire valider par Jaouad : '+i.verify));
  const btns=el('div','btns');
  const cp=el('button','copy','Copier le script (darija)'); cp.type='button';
  cp.onclick=()=>copyText(cp,(s.scenes||[]).map((sc,k)=>(k+1)+'. '+stripTags(sc.text)).join('\n\n'),'Copier le script (darija)');
  const ed=el('button','btn','✂️ Monter dans l’éditeur'); ed.type='button';
  ed.onclick=()=>{window.EDITOR_SEED={title:i.working_title,hook:ht.fr||'',scenes:(s.scenes||[]).map(x=>x.on_screen||'').filter(Boolean),lines:fr}; location.hash='#editeur'; if(window.EDITOR_SEED_APPLY) EDITOR_SEED_APPLY();};
  btns.append(cp,ed,copyBtn('Copier le prompt « Claude »',()=>'Tu es l’assistant éditorial de Chef Jaouad. Améliore et vérifie ce script réflexe (48 mots max, accroche sans question, preuve réelle, fin partage WhatsApp) :\n\n'+(fr||[]).join('\n')+'\n\nSource à vérifier : '+((s.factcheck||{}).sources||[]).slice(0,2).join(', ')));
  b.append(btns);
  c.append(h,b); c._text=(i.working_title+' '+(i.angle||'')+' '+(i.why_it_works||'')+' '+(hk.fr||'')+' '+(hk.ary||'')+' '+(s.scenes||[]).map(x=>x.text).join(' ')).toLowerCase();
  return c;
}

function render(){
  const q=$('#q').value.trim().toLowerCase(), fs=$('#fs').value, fr=$('#fr').value, fw=$('#fw').value, fv=$('#fv').value, fp=$('#fp').value;
  const list=$('#list'); list.textContent=''; let n=0;
  DATA.forEach(e=>{
    const i=e.idea;
    if(fs&&i.series!==fs) return; if(fr&&i.claim_risk!==fr) return; if(fw&&(i.publish_window||'')!==fw) return; if(fv&&String(i.vague)!==fv) return; if(fp&&i.peur!==fp) return;
    if(q&&!e._card._text.includes(q)) return;
    list.append(e._card); n++;
  });
  if(!n) list.append(el('div','empty','Aucune idée ne correspond.'));
  $('#count').textContent=n+' idée'+(n>1?'s':'')+' sur '+DATA.length;
}

MOUNT.banque=function(){
  fetch('banque.json').then(r=>r.json()).then(d=>{
    DATA=d;
    const series=[...new Map(d.map(e=>[e.idea.series,e.idea.series_fr||e.idea.series]))];
    series.forEach(([k,v])=>{const o=el('option','',v); o.value=k; $('#fs').append(o);});
    [...new Set(d.map(e=>e.idea.publish_window||''))].filter(Boolean).forEach(w=>{const o=el('option','',w); o.value=w; $('#fw').append(o);});
    [...new Set(d.map(e=>e.idea.peur||''))].filter(Boolean).forEach(w=>{const o=el('option','',w); o.value=w; $('#fp').append(o);});
    d.forEach(e=>e._card=card(e));
    ['q','fs','fr','fw','fv','fp'].forEach(id=>$('#'+id).addEventListener('input',render));
    render();
  }).catch(()=>{$('#list').textContent='Impossible de charger les données.';});
};
})();
