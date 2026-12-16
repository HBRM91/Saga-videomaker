(function(){
const TYPES={official:'Officiel',science:'Science',industrie:'Industrie',presse:'Presse',redirection:'Lien à remplacer',autre:'Autre'};
const OFF=/(\.gov(\.|\/|$)|europa\.eu|eur-lex|fda\.|cdc\.|fsai\.|food\.gov\.uk|onssa|oiv\.|internationaloliveoil|fao\.org|who\.int|codexalimentarius|anses|efsa|usda|agriculture\.gov|health\.gov|nhs\.uk|inrae|\.gouv\.)/i;
const SCI=/(ncbi\.nlm|pmc\.ncbi|pubmed|sciencedirect|springer|nature\.com|wiley|mdpi|frontiersin|researchgate|\.edu(\/|$)|ac\.uk|cnrs)/i;
const IND=/(tetrapak|valrhona|nestle|danone|cevital|lesieur|oleoflore|ifoam|iffo|aoc|inao)/i;
const PRE=/(medias24|lematin|algerie360|leconomiste|lavieeco|h24info|le360|hespress|yabiladi|bbc\.|lemonde|lefigaro|20minutes|grist|wikipedia|doctissimo|marmiton)/i;
function typeOf(u){let h='';try{h=new URL(u).hostname.replace(/^www\./,'');}catch(_){return 'autre';}
  if(/vertexaisearch/.test(h)) return 'redirection'; if(OFF.test(h+'/')) return 'official'; if(SCI.test(h+'/')) return 'science'; if(IND.test(h)) return 'industrie'; if(PRE.test(h)) return 'presse'; return 'autre';}
const host=u=>{try{return new URL(u).hostname.replace(/^www\./,'');}catch(_){return u;}};
const RISKN={high:0,medium:1,low:2}, RISK={low:'faible',medium:'moyen',high:'élevé'};
const WEAK=['partly','unsupported','risky','false'];
const STAT={supported:'vérifié', partly:'partiel', unsupported:'non étayé', false:'croyance fausse', risky:'pratique risquée'};

function openIdea(rank){location.hash='#banque'; setTimeout(()=>{const f=document.querySelector('#q'); if(f){f.value='';} const cards=document.querySelectorAll('#list .card'); for(const c of cards){const n=c.querySelector('.n'); if(n&&n.textContent==='#'+String(rank).padStart(2,'0')){c.classList.add('open'); c.scrollIntoView({behavior:'smooth',block:'center'}); break;}}},250);}
function ideaLink(e){const a=el('a','','#'+String(e.rank).padStart(2,'0')+' '+e.idea.working_title); a.href='#banque'; a.onclick=ev=>{ev.preventDefault(); openIdea(e.rank);}; return a;}

MOUNT.sources=async function(){
  const root=$('#sources'); root.textContent='Chargement…';
  let B,D; try{[B,D]=await Promise.all([BANQUE,STUDIO]);}catch(_){root.textContent='Impossible de charger les données.'; return;}
  root.textContent='';
  const fc=e=>e.script.factcheck||{};
  const withSrc=B.filter(e=>(fc(e).sources||[]).length), noSrc=B.filter(e=>!(fc(e).sources||[]).length);
  const map=new Map(); // url -> {type,ideas[]}
  B.forEach(e=>(fc(e).sources||[]).forEach(u=>{if(!map.has(u)) map.set(u,{u,t:typeOf(u),h:host(u),ideas:[]}); map.get(u).ideas.push(e);}));
  const all=[...map.values()]; const redir=all.filter(x=>x.t==='redirection');
  const weak=[]; B.forEach(e=>(fc(e).claims||[]).forEach(c=>{if(WEAK.includes(c.status)) weak.push({e,c});}));
  const verified=[]; B.forEach(e=>(fc(e).claims||[]).forEach(c=>{if(c.status==='supported'&&(fc(e).sources||[]).length) verified.push({e,c});}));

  root.append(el('h2','','Bibliothèque de sources'), el('p','hint','Toutes les preuves de la banque au même endroit : ce qui est sourcé, ce qui manque, et les références officielles à utiliser. Aucune source n’est inventée : les listes viennent des fiches de vérification de chaque script.'));
  const g=el('div','dash'); const kpi=(n,l)=>{const k=el('div','kpi'); k.append(el('b','',String(n)),el('small','',l)); return k;};
  g.append(kpi(B.length,'scripts'),kpi(withSrc.length,'avec source'),kpi(noSrc.length,'sans source'),kpi(all.length,'sources uniques'),kpi(redir.length,'liens à remplacer'),kpi(weak.length,'points fragiles'));
  root.append(g);

  // Références officielles
  const refs=D.references_officielles||[]; const s1=el('div','box'); s1.append(el('h3','','Références officielles à privilégier ('+refs.length+')'));
  refs.forEach(r=>{const d=el('div','src'); const a=el('a','',r.nom); a.href=r.url; a.target='_blank'; a.rel='noopener'; d.append(el('span','tag type-official',r.type||'Officiel'),document.createTextNode(' '),a,el('div','hint',(r.organisme||'')+' — '+(r.sert_pour||'')),withIcon(el('div','hint'),'check',r.verifie||'')); s1.append(d);});
  root.append(s1);

  // À sourcer en priorité
  const s2=el('div','box'); s2.append(el('h3','','À sourcer en priorité ('+noSrc.length+' scripts sans source)'));
  s2.append(el('p','hint','Triés par risque : les affirmations à risque élevé passent en premier. Copie le prompt, puis donne-le à Claude : il doit trouver une source officielle avant toute modification du script.'));
  noSrc.slice().sort((a,b)=>(RISKN[a.idea.claim_risk]??3)-(RISKN[b.idea.claim_risk]??3)||a.rank-b.rank).forEach(e=>{
    const d=el('div','src'); d.append(el('span','tag risk-'+e.idea.claim_risk,'risque '+(RISK[e.idea.claim_risk]||e.idea.claim_risk)),document.createTextNode(' '),ideaLink(e));
    const claims=(fc(e).claims||[]).map(c=>c.claim);
    d.append(copyBtn('Prompt : trouver la source',()=>buildPrompt(D,'script',{sujet:e.idea.working_title,peur:e.idea.peur||''},'ÉTAPE 1 : ce script n’a aucune source enregistrée. Cherche une source officielle (autorité sanitaire, règlement, source professionnelle) pour chaque affirmation ci-dessous. Si une affirmation n’est pas étayée, propose de la retirer ou de la reformuler.\nAffirmations :\n- '+(claims.join('\n- ')||(e.script.fr_reference||[]).join('\n- ')))));
    s2.append(d);});
  root.append(s2);

  // Points fragiles
  const s3=el('div','box'); s3.append(el('h3','','Points fragiles à re-vérifier ('+weak.length+')'));
  weak.forEach(({e,c})=>{const d=el('div','src'); d.append(el('span','tag '+(c.status==='partly'?'risk-medium':'risk-high'),STAT[c.status]||c.status),document.createTextNode(' '),ideaLink(e),el('div','',c.claim),el('div','hint',c.note||'')); s3.append(d);});
  root.append(s3);

  // Bibliothèque de sources
  const s4=el('div','box'); s4.append(el('h3','','Toutes les sources ('+all.length+')'));
  const bar=el('div','filters'); const q=el('input'); q.type='search'; q.placeholder='Chercher un site, un thème…'; const sel=el('select'); sel.append(new Option('Tous les types',''));
  Object.entries(TYPES).forEach(([k,v])=>sel.append(new Option(v,k))); bar.append(q,sel); s4.append(bar);
  const cnt=el('div','hint'); const list=el('div'); s4.append(cnt,list);
  const draw=()=>{list.textContent=''; const t=q.value.trim().toLowerCase(); let n=0;
    all.filter(x=>(!sel.value||x.t===sel.value)&&(!t||(x.u+' '+x.ideas.map(i=>i.idea.working_title).join(' ')).toLowerCase().includes(t)))
       .sort((a,b)=>b.ideas.length-a.ideas.length||a.h.localeCompare(b.h)).forEach(x=>{n++;
      const d=el('div','src'); d.append(el('span','tag type-'+x.t,TYPES[x.t]),document.createTextNode(' '));
      if(x.t==='redirection'){d.append(el('b','','Lien de redirection (à remplacer par la source d’origine)'));}
      else{const a=el('a','',x.h); a.href=x.u; a.target='_blank'; a.rel='noopener'; d.append(a,el('span','hint',' '+x.u.replace(/^https?:\/\/(www\.)?[^/]+/,'').slice(0,70)));}
      const u=el('div','hint','Utilisée par : '); x.ideas.forEach((e,i)=>{if(i) u.append(', '); u.append(ideaLink(e));}); d.append(u); list.append(d);});
    cnt.textContent=n+' source'+(n>1?'s':'')+' affichée'+(n>1?'s':'');};
  q.oninput=draw; sel.onchange=draw; draw(); root.append(s4);

  // Faits vérifiés
  const s5=el('div','box'); s5.append(el('h3','','Faits vérifiés prêts à citer ('+verified.length+')'));
  s5.append(el('p','hint','Chaque fait est accompagné de la source du script. À citer tel quel dans un post LinkedIn ou une description.'));
  const q2=el('input'); q2.type='search'; q2.placeholder='Chercher un fait…'; const l2=el('div'); s5.append(q2,l2);
  const draw2=()=>{l2.textContent=''; const t=q2.value.trim().toLowerCase(); let n=0;
    verified.filter(v=>!t||v.c.claim.toLowerCase().includes(t)||v.e.idea.working_title.toLowerCase().includes(t)).slice(0,60).forEach(({e,c})=>{n++;
      const d=el('div','src'); d.append(el('div','',c.claim),el('div','hint',(c.note||'')+' · '),ideaLink(e));
      d.append(copyBtn('Copier fait + source',()=>c.claim+'\nSource : '+fc(e).sources[0])); l2.append(d);});
    if(!n) l2.append(el('div','empty','Aucun fait.'));};
  q2.oninput=draw2; draw2(); root.append(s5);
};
})();
