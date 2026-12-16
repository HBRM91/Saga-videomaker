(function(){
const ul=(items,cls)=>{const u=el('ul',cls||'clean'); items.forEach(x=>u.append(el('li','',x))); return u;};
const box=(title,...kids)=>{const b=el('div','box'); if(title) b.append(el('h4','',title)); kids.forEach(k=>b.append(typeof k==='string'?el('p','',k):k)); return b;};
const head=(sec,title,lead)=>{sec.append(el('h2','',title), el('p','lead',lead));};
const bankTitle=(D,n)=>n?('Banque n°'+n+' · '+(D.banque_titres[n]||'')):'';
const VAGUE={1:'Vague 1 · maintenant',2:'Vague 2 · avant Ramadan',3:'Vague 3 · avant l’Aïd',4:'Vague 4 · réserve'};
function collapsible(titleNode, bodyNode){const c=el('div','card'); const h=el('button','head'); h.type='button'; h.append(titleNode); h.onclick=()=>c.classList.toggle('open'); const b=el('div','body'); b.append(bodyNode); c.append(h,b); return c;}
function tag(t,cls){return el('span','tag '+(cls||''),t);}
window.buildPrompt=function(D,id,values,extra){
  const A=D.ia, M=D.marque; const p=A.prompts.find(x=>x.id===id); let t=p.modele;
  p.champs.forEach(c=>{t=t.split('{{'+c.k+'}}').join((values&&values[c.k])||'['+c.l+']');});
  const pre='Tu es l’assistant éditorial de '+M.persona.name+' ('+M.persona.handle+'). Promesse : '+M.promesse+'\nTon : '+M.persona.personality.replace(/\s+/g,' ').trim()+'\nInterdits : '+M.garde_fous.jamais.join(' | ')+'\nToujours : '+M.garde_fous.toujours.join(' | ')+'\nRéponds en français, sans marque nommée, avec les sources des chiffres.\n\n';
  return pre+t+(extra?'\n\n'+extra:'');
};

MOUNT.linkedin=async sec=>{
  const D=await STUDIO, L=D.linkedin;
  head(sec,'Autorité LinkedIn','Positionner Jaouad comme l’expert que l’on cite, que l’on invite et avec qui l’on collabore. Tout est à relire et reformuler par lui.');
  sec.append(box('Positionnement',L.positionnement));
  sec.append(el('h3','','1 · Profil à optimiser'));
  const prof=el('div','grid');
  prof.append(box('Titres au choix',ul(L.profil.titres)), box('À propos (brouillon)',Object.assign(el('div','pre',L.profil.a_propos)), copyBtn('Copier',()=>L.profil.a_propos)),
    box('À mettre en avant',ul(L.profil.mis_en_avant)), box('Visuels',ul(L.profil.visuels)), box('Checklist',ul(L.profil.checklist)));
  sec.append(prof);
  sec.append(el('h3','','2 · Élargir le réseau'));
  const seg=el('div','grid');
  L.reseau.segments.forEach(s=>seg.append(box(s.nom, 'Pourquoi : '+s.pourquoi, 'Approche : '+s.approche, Object.assign(el('div','pre',s.message)), copyBtn('Copier le message',()=>s.message))));
  sec.append(seg);
  const rr=el('div','two'); rr.append(box('Routine quotidienne (20 minutes)',ul(L.reseau.routine_quotidienne)), box('Règles d’or',ul(L.reseau.regles))); sec.append(rr);
  sec.append(el('h3','','3 · Posts d’autorité ('+L.posts.length+')'));
  sec.append(el('p','hint','Rythme : '+L.rythme));
  const bar=el('div','bar'); const sel=el('select'); sel.append(new Option('Tous les formats','')); [...new Set(L.posts.map(p=>p.format))].forEach(f=>sel.append(new Option(f,f))); bar.append(sel); sec.append(bar);
  const list=el('div'); sec.append(list);
  const draw=()=>{list.textContent=''; L.posts.filter(p=>!sel.value||p.format===sel.value).forEach(p=>{
    const t=el('div'); t.append(el('div','t',p.id.replace('li-','#')+' · '+p.titre)); const tg=el('div','tags'); tg.append(tag(p.jour),tag(p.format)); if(p.banque) tg.append(tag(bankTitle(D,p.banque),'vague')); t.append(tg,el('div','hook',p.accroche));
    const body=el('div'); const full=p.accroche+'\n\n'+p.corps+'\n\n'+p.cta+'\n\n'+p.hashtags.join(' ');
    body.append(el('div','li-hook',p.accroche), el('div','pre',p.corps), el('p','','Fin : '+p.cta), el('p','hint',p.hashtags.join(' ')), el('div','preuve','Visuel : '+p.visuel), el('div','valider','À vérifier : '+p.verification));
    const bt=el('div','btns'); bt.append(copyBtn('Copier le post',()=>full)); body.append(bt);
    list.append(collapsible(t,body));
  });};
  sel.oninput=draw; draw();
  sec.append(el('h3','','4 · Carrousels'));
  const cg=el('div','grid'); L.carrousels.forEach(c=>cg.append(box(c.titre,ul(c.pages)))); sec.append(cg);
  sec.append(el('h3','','5 · Newsletter')); sec.append(box(L.newsletter.nom,L.newsletter.pourquoi,ul(L.newsletter.structure)));
};

MOUNT.reels=async sec=>{
  const D=await STUDIO, R=D.reels_vie;
  head(sec,'Reels « vie réelle »','Des contenus que Jaouad filme lui-même : sa cuisine, le marché, le rayon. C’est la preuve réelle qui construit la confiance (les images IA servent seulement d’illustration).');
  const bar=el('div','bar'); const sv=el('select'); sv.append(new Option('Toutes les vagues','')); [1,2,3,4].forEach(v=>sv.append(new Option(VAGUE[v],v))); const q=el('input'); q.type='search'; q.placeholder='Rechercher (étiquette, marché, frigo…)'; bar.append(q,sv); sec.append(bar);
  const cnt=el('div','count'); sec.append(cnt); const list=el('div'); sec.append(list);
  const draw=()=>{list.textContent=''; const t=q.value.toLowerCase(); let n=0; R.filter(r=>(!sv.value||String(r.vague)===sv.value)&&(!t||JSON.stringify(r).toLowerCase().includes(t))).forEach(r=>{n++;
    const ti=el('div'); ti.append(el('div','t',r.id.replace('rv-','#')+' · '+r.titre)); const tg=el('div','tags'); tg.append(tag(r.duree),tag(r.lieu),tag(VAGUE[r.vague],'vague')); if(r.banque) tg.append(tag(bankTitle(D,r.banque),'peur')); ti.append(tg,el('div','hook',r.accroche));
    const b=el('div'); b.append(el('p','','Plans à filmer :'),ul(r.plans),el('div','preuve','Preuve réelle : '+r.preuve),el('p','hint','Matériel : '+r.materiel));
    const bt=el('div','btns'); bt.append(copyBtn('Copier la fiche de tournage',()=>r.titre+'\nAccroche : '+r.accroche+'\n'+r.plans.map((p,i)=>(i+1)+'. '+p).join('\n')+'\nPreuve : '+r.preuve+'\nDurée : '+r.duree));
    const ed=withIcon(el('button','btn'),'scissors','Monter dans l’éditeur'); ed.type='button'; ed.onclick=()=>{window.EDITOR_SEED={title:r.titre,hook:r.accroche,scenes:r.plans.map(p=>p.split(/[.,:]/)[0].slice(0,34)),lines:r.plans}; location.hash='#editeur'; if(window.EDITOR_SEED_APPLY) EDITOR_SEED_APPLY();}; bt.append(ed); b.append(bt);
    list.append(collapsible(ti,b));}); cnt.textContent=n+' idée'+(n>1?'s':'')+' sur '+R.length;};
  q.oninput=sv.oninput=draw; draw();
};

MOUNT.podcast=async sec=>{
  const D=await STUDIO, P=D.podcast;
  head(sec,'Podcast : '+P.nom_provisoire,P.promesse);
  sec.append(box('Format',P.format,el('p','hint','Le nom est provisoire : à valider par Jaouad.')));
  sec.append(el('h3','','Déroulé type')); sec.append(box('',ul(P.structure)));
  sec.append(el('h3','','12 premiers épisodes'));
  P.episodes.forEach(e=>{const t=el('div'); t.append(el('div','t','Épisode '+e.n+' · '+e.titre)); const tg=el('div','tags'); tg.append(tag('Invité : '+e.invite)); t.append(tg);
    const b=el('div'); b.append(el('p','','Plan :'),ul(e.plan),el('p','','Extraits à découper en reels :'),ul(e.clips));
    const bt=el('div','btns'); bt.append(copyBtn('Copier la fiche invité',()=>'Épisode '+e.n+' : '+e.titre+'\nInvité : '+e.invite+'\nPlan :\n- '+e.plan.join('\n- '))); b.append(bt); sec.append(collapsible(t,b));});
  sec.append(el('h3','','De l’enregistrement aux réseaux'));
  P.pipeline.forEach((s,i)=>{const d=el('div','step'); d.append(el('b','',String(i+1))); const x=el('div'); x.append(el('b','',s.etape)); x.firstChild.style.cssText='display:inline;background:none;color:var(--ink);width:auto;height:auto'; x.append(el('div','hint',s.action)); d.append(x); sec.append(d);});
  const g=el('div','two'); g.append(box('Matériel et accords',ul(P.materiel)),box('Types d’invités',ul(P.invites))); sec.append(g);
};

MOUNT.marque=async sec=>{
  const D=await STUDIO, M=D.marque;
  head(sec,'Marque : le moteur d’identité',M.promesse+' — '+M.mission);
  sec.append(el('h3','','Piliers de contenu'));
  const pg=el('div','grid'); M.piliers.forEach(p=>pg.append(box(p.nom+' · '+p.part,p.desc,el('p','hint',p.reseaux)))); sec.append(pg);
  sec.append(el('h3','','Couleurs')); const sw=el('div','swatches');
  M.couleurs.forEach(c=>{const s=el('div','sw'); const i=el('i'); i.style.background=c.hex; const d=el('div'); d.append(el('b','',c.nom),el('div','hint',c.hex+' · '+c.usage)); s.append(i,d); s.style.cursor='pointer'; s.title='Copier '+c.hex; s.onclick=()=>navigator.clipboard&&navigator.clipboard.writeText(c.hex); sw.append(s);}); sec.append(sw);
  sec.append(el('h3','','Typographies')); sec.append(box('',ul(M.typographies.map(t=>t.nom+' : '+t.usage))));
  sec.append(el('h3','','Ton de voix')); const tw=el('div','two'); const a=box('Je fais',ul(M.ton.fais)); a.classList.add('do'); const b=box('J’évite',ul(M.ton.evite)); b.classList.add('dont'); tw.append(a,b); sec.append(tw);
  sec.append(el('h3','','Persona et garde-fous (lus depuis config/brand.yaml)'));
  const pw=el('div','two'); pw.append(box(M.persona.name+' · '+M.persona.handle,M.persona.one_liner,el('p','hint',M.persona.personality)), box('Expertise',ul(M.persona.expertise))); sec.append(pw);
  const gw=el('div','two'); const nv=box('Interdits',ul(M.garde_fous.jamais)); nv.classList.add('dont'); const tj=box('Toujours',ul(M.garde_fous.toujours)); tj.classList.add('do'); gw.append(nv,tj); sec.append(gw);
  sec.append(el('h3','','Formules')); const fg=el('div','grid');
  fg.append(box('Signatures',ul(M.formules.signatures)),box('Modèles d’accroche',ul(M.formules.accroches)),box('Fins de vidéo',ul(M.formules.fins)),box('Hashtags',el('p','',M.hashtags.marque.join(' ')),el('p','',M.hashtags['thèmes'].join(' ')),el('p','hint','LinkedIn : '+M.hashtags.linkedin.join(' ')))); sec.append(fg);
  sec.append(el('h3','','Avant de publier (coche : mémorisé sur cet appareil)'));
  const cl=el('div','box'); const key='studio.check'; const saved=JSON.parse(localStorage.getItem(key)||'{}');
  M.avant_publication.forEach((t,i)=>{const l=el('label','row'); const c=el('input'); c.type='checkbox'; c.checked=!!saved[i]; c.onchange=()=>{saved[i]=c.checked; localStorage.setItem(key,JSON.stringify(saved));}; l.append(c,el('span','',t)); l.firstChild.style.flex='0 0 auto'; cl.append(l);});
  const reset=el('button','btn sm','Tout décocher'); reset.onclick=()=>{localStorage.removeItem(key); cl.querySelectorAll('input').forEach(c=>c.checked=false); for(const k in saved) delete saved[k];}; cl.append(reset); sec.append(cl);
  sec.append(el('h3','','En cas de problème')); sec.append(box('',ul(M.gestion_de_crise)));
};

/* ---------- Atelier IA ---------- */
function lintText(txt,R,kind){
  const out=[]; const low=txt.toLowerCase(); const words=txt.trim()?txt.trim().split(/\s+/).length:0;
  const esc=s=>s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
  const has=t=>new RegExp('(?<![\\p{L}\\p{N}])'+esc(t.toLowerCase())+'(?![\\p{L}\\p{N}])','u').test(low);
  if(kind==='reel'){ out.push([words<=R.mots_max?'ok':'bad', words+' mots (maximum '+R.mots_max+' pour un script réflexe)']);
    const first=txt.trim().split(/\n/)[0]||''; out.push([/[?؟]/.test(first)?'bad':'ok', /[?؟]/.test(first)?'L’accroche est une question : préfère une affirmation ou un objet':'Accroche sans question']);
    const last=txt.trim().split(/\n/).filter(Boolean).slice(-1)[0]||''; out.push([/envoie|partage/i.test(last)?'ok':'warn', /envoie|partage/i.test(last)?'Fin = partage':'La dernière ligne devrait inviter à envoyer/partager (WhatsApp)']); }
  R.termes_sante.filter(has).forEach(t=>out.push(['bad','Promesse de santé : « '+t+' »']));
  R.unites_interdites.filter(has).forEach(t=>out.push(['bad','Unité non marocaine : '+t+' (utilise °C, g/kg, ml/L, dirhams)']));
  R.marques_a_eviter.filter(has).forEach(t=>out.push(['bad','Marque nommée : '+t]));
  R.absolus.filter(has).forEach(t=>out.push(['warn','Mot absolu « '+t+' » : sois prudent ou sourcé']));
  if(/\b\d+\s?%/.test(txt)||/\d/.test(txt)) out.push(['warn','Contient des chiffres : chacun doit avoir une source']);
  if(!out.some(o=>o[0]!=='ok')) out.push(['ok','Aucun problème détecté par les règles automatiques (la relecture humaine reste obligatoire).']);
  return out;
}
window.lintText=lintText;

MOUNT.atelier=async sec=>{
  const D=await STUDIO, A=D.ia, M=D.marque;
  head(sec,'Atelier IA','Trois assistants qui tournent sans abonnement supplémentaire : un générateur de prompts pour Claude (avec la marque et les garde-fous déjà inclus), un contrôleur de conformité local, et un générateur d’accroches. Rien n’est envoyé nulle part : tout reste dans ton navigateur.');
  // 1 prompt builder
  sec.append(el('h3','','1 · Prompt pour Claude'));
  const pb=el('div','box'); const sel=el('select'); A.prompts.forEach(p=>sel.append(new Option(p.titre,p.id))); pb.append(sel); const fields=el('div'); pb.append(fields); const out=el('textarea'); out.readOnly=true; out.style.minHeight='220px'; pb.append(out);
  const bt=el('div','btns'); const open=el('a','btn','Ouvrir dans Claude'); open.target='_blank'; open.rel='noopener'; bt.append(copyBtn('Copier le prompt',()=>out.value),open); pb.append(bt); sec.append(pb);
  const build=()=>{const p=A.prompts.find(x=>x.id===sel.value); const vals={}; p.champs.forEach(c=>{vals[c.k]=(fields.querySelector('[data-k='+c.k+']')||{}).value;}); out.value=buildPrompt(D,sel.value,vals); open.href='https://claude.ai/new?q='+encodeURIComponent(out.value);};
  const fill=()=>{fields.textContent=''; const p=A.prompts.find(x=>x.id===sel.value); p.champs.forEach(c=>{const l=el('label','field'); l.append(el('span','',c.l)); const i=el('input'); i.dataset.k=c.k; i.placeholder=c.p; i.oninput=build; l.append(i); fields.append(l);}); build();};
  sel.oninput=fill; fill();
  // 2 lint
  sec.append(el('h3','','2 · Contrôleur de conformité'));
  const lb=el('div','box'); const kind=el('select'); kind.append(new Option('Script réflexe (48 mots, accroche, fin partage)','reel'),new Option('Texte libre (post, légende)','free')); const ta=el('textarea'); ta.placeholder='Colle ici un script, un post ou une légende…'; const res=el('ul','clean'); lb.append(kind,ta,res); sec.append(lb);
  const run=()=>{res.textContent=''; if(!ta.value.trim()) return; lintText(ta.value,A.regles_controle,kind.value).forEach(([s,m])=>{const li=withIcon(el('li','lint-'+s),s==='ok'?'check':s==='warn'?'triangle-alert':'x',m); res.append(li);});};
  ta.oninput=kind.oninput=run;
  // 3 hooks
  sec.append(el('h3','','3 · Accroches (affirmation ou objet, jamais une question)'));
  const hb=el('div','box'); const ip=el('input'); ip.placeholder='Produit (ex. huile d’olive)'; const ipb=el('input'); ipb.placeholder='Problème (ex. coupée à l’huile de graines)'; const im=el('input'); im.placeholder='Mention (ex. extra vierge)'; const hl=el('ul','clean');
  [ip,ipb,im].forEach(i=>{i.style.cssText='display:block;width:100%;margin:4px 0';}); hb.append(ip,ipb,im,hl); sec.append(hb);
  const hr=()=>{hl.textContent=''; A.accroches_modeles.forEach(m=>{const t=m.replace('{produit}',ip.value||'ce produit').replace('{problème}',ipb.value||'trop beau pour être vrai').replace('{mention}',im.value||'la mention').replace('{Chiffre}','20').replace('{Produit}',ip.value||'Ce produit'); const li=el('li','',t+' '); li.append(copyBtn('Copier',()=>t)); hl.append(li);});};
  [ip,ipb,im].forEach(i=>i.oninput=hr); hr();
};

MOUNT.outils=async sec=>{
  const D=await STUDIO;
  head(sec,'Boîte à outils','Ce qui est branché dans le projet, ce qui est recommandé et ce qu’il faut tester. Les prix et conditions changent : vérifier avant de s’abonner.');
  const cats=[...new Set(D.outils.map(o=>o.cat))];
  cats.forEach(c=>{sec.append(el('h3','',c)); const g=el('div','grid'); D.outils.filter(o=>o.cat===c).forEach(o=>{const b=box(o.nom,o.usage); const st=el('span','tool-st st-'+o.statut.replace(' ','.'),o.statut); b.prepend(st); if(o.note) b.append(el('p','hint',o.note)); g.append(b);}); sec.append(g);});
};

MOUNT.plan=async sec=>{
  const D=await STUDIO;
  head(sec,'Plan des 30 premiers jours','Quatre semaines pour installer la présence : LinkedIn, reels réels, podcast. Coche ce qui est fait (mémorisé sur cet appareil).');
  const key='studio.plan'; const saved=JSON.parse(localStorage.getItem(key)||'{}');
  D.plan30.forEach(w=>{const b=box('Semaine '+w.semaine+' · '+w.titre); w.actions.forEach((a,i)=>{const id=w.semaine+'-'+i; const l=el('label','row'); const c=el('input'); c.type='checkbox'; c.checked=!!saved[id]; c.onchange=()=>{saved[id]=c.checked; localStorage.setItem(key,JSON.stringify(saved));}; l.append(c,el('span','',a)); l.firstChild.style.flex='0 0 auto'; b.append(l);}); sec.append(b);});
};
})();
