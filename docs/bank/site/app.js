const $ = s => document.querySelector(s);
function el(tag, cls, text){const e=document.createElement(tag); if(cls) e.className=cls; if(text!==undefined) e.textContent=text; return e;}
async function copyText(btn, txt, label){
  const old=label||btn.textContent;
  try{await navigator.clipboard.writeText(txt); btn.textContent='Copié ✓';}catch(_){btn.textContent='Copie bloquée : sélectionne le texte';}
  setTimeout(()=>btn.textContent=old,2000);
}
function copyBtn(label, getText){const b=el('button','btn sm',label); b.type='button'; b.onclick=()=>copyText(b,typeof getText==='function'?getText():getText,label); return b;}
const SECTIONS=[...document.querySelectorAll('main > section')];
const nav=$('#nav');
SECTIONS.forEach(s=>{const a=el('a','',s.dataset.icon+' '+s.dataset.title); a.href='#'+s.id; a.dataset.id=s.id; nav.append(a);});
const READY={};
function route(){
  const id=(location.hash||'#banque').slice(1); const sec=SECTIONS.find(s=>s.id===id)||SECTIONS[0];
  SECTIONS.forEach(s=>s.classList.toggle('on',s===sec));
  [...nav.children].forEach(a=>a.classList.toggle('on',a.dataset.id===sec.id));
  if(!READY[sec.id] && window.MOUNT && MOUNT[sec.id]){READY[sec.id]=true; MOUNT[sec.id](sec);}
  window.scrollTo(0,0);
}
window.MOUNT={};
window.addEventListener('hashchange',route);
window.STUDIO=fetch('studio.json').then(r=>r.json());
window.BANQUE=fetch('banque.json').then(r=>r.json());
window.SUIVI={
  key:'studio.suivi', get(){try{return JSON.parse(localStorage.getItem('studio.suivi')||'{}');}catch(_){return {};}},
  set(k,v){const d=this.get(); d[k]=Object.assign(d[k]||{},v); localStorage.setItem('studio.suivi',JSON.stringify(d));},
  STATES:[['idee','Idée'],['a_tourner','À tourner'],['filme','Filmé'],['monte','Brouillon monté'],['valide','Validé par Jaouad'],['publie','Publié']]
};
window.addEventListener('DOMContentLoaded',()=>setTimeout(route,0));
if(document.readyState!=='loading') setTimeout(route,0);
