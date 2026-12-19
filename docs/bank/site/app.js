const $ = s => document.querySelector(s);
function el(tag, cls, text){const e=document.createElement(tag); if(cls) e.className=cls; if(text!==undefined) e.textContent=text; return e;}
async function copyText(btn, txt, label){
  const old=label||btn.textContent;
  try{await navigator.clipboard.writeText(txt); btn.textContent='Copié';}catch(_){btn.textContent='Copie bloquée : sélectionne le texte';}
  setTimeout(()=>btn.textContent=old,2000);
}
function copyBtn(label, getText){const b=el('button','btn sm',label); b.type='button'; b.onclick=()=>copyText(b,typeof getText==='function'?getText():getText,label); return b;}
const SECTIONS=[...document.querySelectorAll('main > section')]; window.SECTIONS=SECTIONS;
const nav=$('#nav'), side=$('#side'), scrim=$('#scrim'), menuBtn=$('#menu-btn'), themeBtn=$('#theme-btn');
window.NAV_GROUPS=[['Le service',['aujourdhui','banque','commentaires']],['La cuisine',['fabrique','reels','linkedin','podcast','editeur']],['La salle',['statistiques','veille','sources','plan']],['La maison',['marque','atelier','outils','aide']]];
NAV_GROUPS.forEach(([label,ids])=>{
  const g=el('div','nav-group'); g.dataset.group=label; g.append(el('div','nav-label',label));
  ids.forEach(id=>{const s=SECTIONS.find(x=>x.id===id); if(!s) return; const a=el('a',''); a.href='#'+s.id; a.dataset.id=s.id; a.append(iconEl(s.dataset.icon), document.createTextNode(s.dataset.title)); g.append(a);});
  nav.append(g);
});
const navLinks=()=>[...nav.querySelectorAll('a')];
menuBtn.append(iconEl('menu'));
function setDrawer(open){side.classList.toggle('open',open); scrim.hidden=!open; menuBtn.setAttribute('aria-expanded',String(open));}
menuBtn.onclick=()=>setDrawer(!side.classList.contains('open'));
scrim.onclick=()=>setDrawer(false);
addEventListener('keydown',e=>{if(e.key==='Escape') setDrawer(false);});
function paintTheme(){const d=THEME.get()==='dark'; withIcon(themeBtn,d?'sun':'moon',d?'Thème clair':'Thème sombre');}
themeBtn.onclick=()=>{THEME.toggle(); paintTheme();}; paintTheme();
const tabbar=el('nav','tabbar'); tabbar.setAttribute('aria-label','Accès rapide');
[['aujourdhui','sun','Aujourd’hui'],['banque','lightbulb','Banque'],['fabrique','wand-sparkles','Mise en place']].forEach(([id,ic,t])=>{
  const a=el('a',''); a.href='#'+id; a.dataset.id=id; a.append(iconEl(ic),el('span','',t)); tabbar.append(a);});
const menuTab=el('button',''); menuTab.type='button'; menuTab.append(iconEl('menu'),el('span','','Menu')); menuTab.onclick=()=>setDrawer(true); tabbar.append(menuTab);
document.body.append(tabbar);
const READY={};
const JAOUAD_SECTIONS=['aujourdhui','banque','commentaires','fabrique','reels','sources','aide'];
window.ROLE=null;
let _roleDone; window.ROLE_READY=new Promise(r=>{_roleDone=r;});
const defaultSection=()=>(ROLE==='jaouad'||matchMedia('(max-width: 819px)').matches)?'aujourdhui':'banque';
const allowed=id=>ROLE!=='jaouad'||JAOUAD_SECTIONS.includes(id);
function route(){
  let id=(location.hash||'#'+defaultSection()).slice(1); if(!allowed(id)) id='aujourdhui';
  const sec=SECTIONS.find(s=>s.id===id)||SECTIONS[0];
  SECTIONS.forEach(s=>s.classList.toggle('on',s===sec));
  navLinks().forEach(a=>{const on=a.dataset.id===sec.id; a.classList.toggle('on',on); if(on) a.setAttribute('aria-current','page'); else a.removeAttribute('aria-current');});
  [...tabbar.querySelectorAll('a')].forEach(a=>{if(a.dataset.id===sec.id) a.setAttribute('aria-current','page'); else a.removeAttribute('aria-current');});
  $('#page-title').textContent=sec.dataset.title; document.title=sec.dataset.title+' · Studio Chef Jaouad';
  setDrawer(false);
  if(!READY[sec.id] && window.MOUNT && MOUNT[sec.id]){READY[sec.id]=true; MOUNT[sec.id](sec);}
  window.scrollTo(0,0);
  document.dispatchEvent(new CustomEvent('route',{detail:{id:sec.id}}));
}
window.MOUNT={};
window.addEventListener('hashchange',route);
window.STUDIO=fetch('studio.json').then(r=>r.json());
window.BANQUE=fetch('banque.json').then(r=>r.json());
window.SUIVI={
  key:'studio.suivi',
  get(){try{return JSON.parse(localStorage.getItem('studio.suivi')||'{}');}catch(_){return {};}},
  _save(d){localStorage.setItem('studio.suivi',JSON.stringify(d));},
  _timers:{}, online:null,
  set(k,v){
    const d=this.get(); d[k]=Object.assign(d[k]||{},v,{_t:Date.now()}); this._save(d);
    clearTimeout(this._timers[k]); this._timers[k]=setTimeout(()=>this._push(k),600);
  },
  async _push(k){
    if(!window.API) return;
    if(this.online===null) this.online=!!(await API.me());
    if(!this.online) return;
    const {s,note,date}=this.get()[k]||{}; const rec={}; if(s) rec.s=s; if(note!==undefined) rec.note=note; if(date) rec.date=date;
    await API.putSuivi(k,rec);
  },
  async sync(){
    if(!window.API) return false;
    const me=await API.me(); this.online=!!me; if(!me) return false;
    const srv=await API.getSuivi(); if(!srv) return false;
    const d=this.get(); let changed=false;
    for(const [k,r] of Object.entries(srv)){
      const loc=d[k];
      if(!loc || (r.updatedAt||0)>(loc._t||0)){ d[k]=Object.assign({},loc,{s:r.s,note:r.note,date:r.date,_t:r.updatedAt}); changed=true; }
      else if((loc._t||0)>(r.updatedAt||0)) this._push(k);
    }
    for(const k of Object.keys(d)) if(!(k in srv)) this._push(k);
    if(changed){this._save(d); document.dispatchEvent(new Event('suivi:sync'));}
    return true;
  },
  STATES:[['idee','Idée'],['a_tourner','À tourner'],['filme','Filmé'],['monte','Brouillon monté'],['valide','Validé par Jaouad'],['publie','Publié']]
};
addEventListener('load',async()=>{
  const me=window.API?await API.me():null;
  if(me&&me.role){ROLE=me.role; document.body.classList.toggle('mode-jaouad',ROLE==='jaouad');
    if(ROLE==='jaouad'){navLinks().forEach(a=>{a.hidden=!JAOUAD_SECTIONS.includes(a.dataset.id);}); [...nav.children].forEach(g=>{g.hidden=![...g.querySelectorAll('a')].some(a=>!a.hidden);});}
    route();}
  _roleDone(ROLE);
  SUIVI.sync();
});
window.addEventListener('DOMContentLoaded',()=>setTimeout(route,0));
if(document.readyState!=='loading') setTimeout(route,0);
