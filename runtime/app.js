'use strict';
const $=s=>document.querySelector(s);
let state,view=0,timer,noticeTimer,editing;
function notify(message){
  for(const output of document.querySelectorAll('output'))output.hidden=true;
  const el=$('dialog').open?$('dialog output'):$('body > output');
  el.textContent=message;el.hidden=false;
  clearTimeout(noticeTimer);
  noticeTimer=setTimeout(()=>el.hidden=true,5000);
}
window.addEventListener('unhandledrejection',e=>notify(e.reason.message));
function show(id){
  clearInterval(timer);
  for(const el of document.querySelectorAll('section')) el.hidden=el.id!==id;
  $('#links').hidden=id==='welcome';
  for(const [button,page] of [['discover','explore'],['requests','queue'],['settings','connections']])
    $('#'+button).classList.toggle('active',id===page);
  $('#home').classList.toggle('active',id==='library');
  $('#devices').classList.toggle('active',id==='pairing');
}
async function api(path,data={}){
  const file=data instanceof File;
  const res=await fetch('/'+path,{method:'POST',headers:{'Content-Type':file?'application/octet-stream':'application/json'},body:file?data:JSON.stringify(data)});
  const result=await res.json();
  if(res.status===401 && path!=='login'){
    $('dialog').close();show('welcome');throw Error('Sign in to continue.');
  }
  if(!res.ok)throw Error(result.error||'Request failed. Please try again.');
  return result;
}
function options(select,items){
  const old=select.value;
  select.replaceChildren(...items.map(([id,label])=>new Option(label,id)));
  if([...select.options].some(o=>o.value===old))select.value=old;
}
async function refresh(){
  const next=await api('library');
  if(state&&JSON.stringify(next)===JSON.stringify(state)&&$('#cards').childElementCount)return;
  state=next;
  options($('#platform'),[['','All platforms'],...Array.from(new Set(state.games.map(g=>g.system))).sort().map(s=>[s,s])]);
  $('#account').textContent='Signed in as '+state.user+(state.defaultPassword?' · Default password in use. Change RETROSTREAM_PASSWORD in Docker settings.':'');
  render();
}
async function home(){
  await refresh();show('library');
  timer=setInterval(()=>{if(!document.hidden&&!$('dialog').open)refresh()},15000);
}
$('#login').onsubmit=async e=>{
  e.preventDefault();
  await api('login',Object.fromEntries(new FormData(e.target)));
  e.target.reset();await home();
};
$('#logout').onclick=async()=>{await api('logout');state=null;$('#cards').replaceChildren();show('welcome')};
$('#home').onclick=home;
$('#search').oninput=$('#platform').onchange=render;
[...$('#views').children].forEach((b,i)=>b.onclick=()=>{view=i;render()});
function button(label,action,style=''){
  const b=document.createElement('button');
  b.textContent=label;b.className=style;b.onclick=action;return b;
}
function render(){
  [...$('#views').children].forEach((b,i)=>b.classList.toggle('active',i===view));
  const q=$('#search').value.toLowerCase().trim(),system=$('#platform').value;
  const games=state.games.filter(g=>g.hidden===(view===3)&&(!system||system===g.system)&&
    (view!==1||g.favorite)&&(view!==2||g.last)&&g.title.toLowerCase().includes(q))
    .sort((a,b)=>view===2?b.last-a.last:a.title.localeCompare(b.title));
  $('#busy').textContent=state.owner?state.owner+' session active. '+(state.own?'Resume below.':'Quit that session before starting another.'):'';
  const cards=$('#cards');
  cards.replaceChildren();
  if(!games.length)cards.textContent='No games in this view.';
  for(const g of games){
    const card=document.createElement('article');
    card.innerHTML='<img alt=""><small></small><h2></h2><div class="row"></div>';
    card.children[0].src='/covers/'+g.art+'.png';
    const info=g.metadata||{};
    card.children[0].classList.toggle('box',g.art.startsWith('box-'));
    card.children[0].onclick=()=>details(g);
    card.children[1].textContent=[g.system,info.year,info.genre].filter(Boolean).join(' · ');
    card.children[2].textContent=card.children[2].title=g.title;
    const star=button(g.favorite?'★':'☆',async()=>{await api('change',{id:g.id,favorite:!g.favorite});await refresh()},'star');
    star.setAttribute('aria-label','Favorite '+g.title);
    star.setAttribute('aria-pressed',g.favorite);card.append(star);
    const resume=state.own&&state.playing===g.id;
    const play=button(!g.available?'Offline':resume?'▶ Resume':'▶ Play in browser',()=>playGame(g),'gold');
    play.disabled=!g.available||Boolean(state.owner&&!resume);
    if(!g.hidden||resume)card.children[3].append(play);
    card.children[3].append(button('Details',()=>details(g)));
    cards.append(card);
  }
}
$('#scan').onclick=async()=>{const r=await api('scan');await refresh();notify(r.count+' games found.')};
$('#add').onclick=()=>details(null);
$('#close').onclick=()=>$('dialog').close();
$('dialog').append(document.createElement('output'));
function details(game){
  editing=game;
  const f=$('#details');f.reset();
  $('dialog output').hidden=true;
  $('#edit').hidden=!game;$('#import').hidden=!!game;
  $('dialog h2').textContent=game?'Edit game':'Add game';
  $('#save').textContent=game?'Save changes':'Upload game';
  f.elements.rom.required=!game;
  f.elements.title.required=!!game;
  if(game){
    showMetadata(game);
    f.elements.title.value=game.title;
    f.elements.hidden.checked=game.hidden;
  }else{
    const s=f.elements.system;
    options(s,Object.entries(state.systems).map(([k,v])=>[k,k.toUpperCase()+' · '+v[1].split(' ').filter(x=>!['cue','m3u'].includes(x)).join(', ')]));
  }
  $('dialog').showModal();
}
$('#details').onsubmit=async e=>{
  e.preventDefault();const f=e.target.elements;$('#save').disabled=true;
  try{
    if(editing){
      const id=editing.id;
      if(f.cover.files.length)await api('upload?id='+id,f.cover.files[0]);
      await api('change',{id,title:f.title.value,hidden:f.hidden.checked});
    }else{
      const file=f.rom.files[0];
      await api('upload?'+new URLSearchParams({system:f.system.value,name:file.name}),file);
      view=0;$('#search').value=$('#platform').value='';
    }
    $('dialog').close();state=null;await refresh();
  }finally{$('#save').disabled=false}
};
async function poll(){
  const {pairings}=await api('pending');
  options($('#pending'),pairings.map(p=>[p.id,p.name+' · '+p.address]));
  $('#pair').hidden=!pairings.length;
  $('#waiting').textContent=pairings.length?'Only approve a device you recognize.':'Waiting for Moonlight…';
}
$('#devices').onclick=()=>{
  show('pairing');$('#pair').reset();
  timer=setInterval(poll,4000);poll();
};
$('#pair').onsubmit=async e=>{
  e.preventDefault();
  const id=$('#pending').value;
  await api('pair',{id,pin:e.target.elements.pin.value});
  e.target.reset();notify('Device paired. Open RetroStream in Moonlight.');await poll();
};
home().catch(e=>{if($('#welcome').hidden){show('welcome');notify(e.message)}});
