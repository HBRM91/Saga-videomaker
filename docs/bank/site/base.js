// « Tous les scripts » : la base de tous les scripts du site (vidéos, reels, podcast, LinkedIn). Données : base.json (`saga db`).
(function(){
const TYPE={video:'Vidéo courte', reel:'Reel vie réelle', podcast:'Podcast', linkedin:'Post LinkedIn', carrousel:'Carrousel LinkedIn'};
const VERD={pass:'validé par la vérification', revise:'à revoir (corrigé)', block:'à ne pas utiliser en l’état', none:'sans source'};
const STAT={supported:'vérifié', partly:'partiel', unsupported:'non étayé', false:'croyance fausse', risky:'pratique risquée'};
const ROLE={hook:'Accroche', step:'Étape', result:'Résultat', limit:'Limite', cta:'Fin : partage WhatsApp',
  plan:'Plan', partie:'Partie', page:'Page', texte:'Texte du post', fin:'Fin du post', 'extrait court':'Extrait court'};
const norm=t=>String(t||'').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'');
let ROWS=null;

function text(r){return [r.id,r.title,r.category,r.hook_fr,r.hook_ary,r.fear,(r.keywords||[]).join(' '),...r.lines.map(x=>x.text_fr+' '+x.text_ary+' '+x.on_screen)].join(' ');}

function card(r){
  const c=el('div','card'); const h=el('button','head'); h.type='button';
  const t=el('div','t'); t.append(el('span','n',r.id), document.createTextNode(r.title));
  const tags=el('div','tags'); tags.append(el('span','tag',TYPE[r.kind]||r.kind));
  if(r.category) tags.append(el('span','tag cat',r.category));
  if(r.verdict) tags.append(el('span','tag'+(r.verdict==='block'?' risk-high':''),VERD[r.verdict]||r.verdict));
  h.append(t,tags);
  if(r.hook_fr){const k=el('div','hook',r.hook_fr); if(r.hook_ary) k.append(el('span','ar',r.hook_ary)); h.append(k);}
  const b=el('div','body');
  c.append(h,b);
  h.onclick=()=>{if(!b.firstChild) fill(b,r); c.classList.toggle('open');};
  return c;
}

function fill(b,r){
  if(r.real_shot) b.append(el('div','preuve','Plan réel à filmer : '+r.real_shot));
  r.lines.forEach((x,n)=>{const d=el('div','scene'); d.append(el('div','lab',(n+1)+(x.role?' · '+(ROLE[x.role]||x.role):'')));
    if(x.text_ary) d.append(el('div','ar',x.text_ary)); if(x.text_fr) d.append(el('div','fr',x.text_fr));
    if(x.on_screen) d.append(el('div','ecran','À l’écran : '+x.on_screen)); b.append(d);});
  if(r.claims.length||r.sources.length){const f=el('div','fc'); const ul=el('ul');
    r.claims.forEach(x=>ul.append(el('li','','['+(STAT[x.status]||x.status)+'] '+x.claim+(x.note?' — '+x.note:'')))); f.append(ul);
    const s=el('ul'); r.sources.forEach(u=>{const li=el('li'); const a=el('a','',u); a.href=u; a.target='_blank'; a.rel='noopener'; li.append(a); s.append(li);});
    if(r.sources.length) f.append(el('div','','Sources :'),s); b.append(f);}
  if(r.pinned_comment) b.append(el('div','epingle','Commentaire à épingler : '+r.pinned_comment));
  if(r.to_validate) b.append(el('div','valider','À faire valider : '+r.to_validate));
  const bt=el('div','btns');
  const fr=r.lines.map(x=>x.text_fr).filter(Boolean), ary=r.lines.map(x=>x.text_ary).filter(Boolean);
  if(fr.length) bt.append(copyBtn('Copier le texte (français)',fr.join('\n\n')));
  if(ary.length) bt.append(copyBtn('Copier le texte (darija)',ary.join('\n\n')));
  b.append(bt);
}

async function mount(root){
  if(ROWS) return;
  root.textContent=''; const list=el('div'); list.id='base-list';
  try{ROWS=await fetch('base.json').then(r=>r.json());}catch(_){root.textContent='Impossible de charger la base.'; return;}
  const bar=el('div','bar');
  const q=el('input'); q.type='search'; q.id='base-q'; q.placeholder='Chercher dans tous les scripts (miel, frigo, حليب…)'; q.setAttribute('aria-label','Chercher dans tous les scripts');
  const select=(id,label,values)=>{const s=el('select'); s.id=id; s.setAttribute('aria-label',label); s.append(new Option(label,'')); values.forEach(([v,l])=>s.append(new Option(l,v))); return s;};
  const fk=select('base-kind','Tous les formats',Object.entries(TYPE));
  const fc=select('base-cat','Toutes les catégories',[...new Set(ROWS.map(r=>r.category).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'fr')).map(x=>[x,x]));
  const fv=select('base-verdict','Toute vérification',Object.entries(VERD));
  bar.append(q,fk,fc,fv);
  const count=el('div','count'); count.id='base-count';
  const dl=el('a','btn sm','Télécharger toute la base (tableur)'); dl.href='base.csv'; dl.setAttribute('download','scripts_chef_jaouad.csv');
  const tools=el('div','btns'); tools.append(dl);
  root.append(tools,bar,count,list);
  ROWS.forEach(r=>{r._card=card(r); r._text=norm(text(r));});
  const render=()=>{
    const words=norm(q.value.trim()).split(/\s+/).filter(Boolean);
    const rows=ROWS.filter(r=>(!fk.value||r.kind===fk.value)&&(!fc.value||r.category===fc.value)&&(!fv.value||(r.verdict||'none')===fv.value)&&words.every(w=>r._text.includes(w)));
    list.textContent=''; rows.forEach(r=>list.append(r._card));
    if(!rows.length) list.append(el('div','empty','Aucun script ne correspond.'));
    count.textContent=rows.length+' script'+(rows.length>1?'s':'')+' sur '+ROWS.length;
  };
  [q,fk,fc,fv].forEach(x=>x.addEventListener('input',render));
  render();
}
window.BASEVIEW={mount};
})();
