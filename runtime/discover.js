'use strict';
const lookup=$('#lookup'),systems=['windows','dos','nes','snes','genesis','sms','gg','gb','gbc','gba','nds','ps1','pce','n64','psp'];
const aliases=['Windows','DOS','NES','SNES','Genesis','Master System','Game Gear','Game Boy','Game Boy Color','Game Boy Advance','Nintendo DS','PlayStation','TurboGrafx-16','Nintendo 64','PSP'];
options(lookup.elements.system,systems.map((s,i)=>[s,aliases[i]]));
const sourceButtons=[...$('#sources').children];
let releaseMode=false,sequence=0;
function tag(type,text){
  const el=document.createElement(type);
  el.textContent=text;return el;
}
function poster(src){
  const im=new Image();im.alt='';im.loading='lazy';
  im.onerror=()=>im.hidden=true;
  im.src=src;return im;
}
function listing(parent,title,subtitle,image){
  const el=tag('div','');el.className='listing';
  if(image)el.append(poster('https://images.launchbox-app.com/'+image));
  const body=tag('div','');
  body.append(tag('b',title),tag('p',subtitle));
  el.append(body);parent.append(el);
  return {el,body};
}
function showMetadata(g){
  const info=$('#info'),m=g.metadata;
  $('#catalogEdit').open=false;
  $('#matches').replaceChildren();
  $('#matchTitle').value=g.title;
  info.replaceChildren(poster('/covers/'+g.art+'.png'));
  if(!m)return;
  info.append(tag('b',m.title),tag('p',[m.platform,m.year,m.genre,m.developer,m.players&&m.players+(m.players==='1'?' player':' players')].filter(Boolean).join(' · ')));
  if(m.description)info.append(tag('p',m.description));
  const link=tag('a','View on LaunchBox ↗');
  link.href=m.url;link.target='_blank';link.rel='noopener noreferrer';info.append(link);
}
$('#matchTitle').onkeydown=e=>{
  if(e.key==='Enter'){e.preventDefault();$('#match').click()}
};
$('#match').onclick=async()=>{
  const g=editing,query=$('#matchTitle').value.trim(),list=$('#matches');
  list.textContent='Searching LaunchBox…';
  try{
    const {items}=await api('catalog',{query});
    if(editing!==g)return;
    list.textContent=items.length?'':'No matches. Try a shorter title.';
    for(const item of items){
      const {el}=listing(list,item.title,[item.platform,item.year].filter(Boolean).join(' · '),item.image);
      const use=button('Use',async()=>{
        if(!confirm('Apply details and replace available artwork with '+item.title+' ('+item.platform+')?'))return;
        use.disabled=true;
        try{
          await api('match',{id:g.id,slug:item.slug,query});
          await refresh();
          if(editing===g)showMetadata(state.games.find(x=>x.id===g.id));
          notify('Details updated.');
        }finally{use.disabled=false}
      });
      use.type='button';el.append(use);
    }
  }catch(e){list.textContent=e.message}
};
function source(release){
  sequence++;
  releaseMode=release;
  sourceButtons.forEach((b,i)=>b.classList.toggle('active',i===Number(release)));
  $('#results').replaceChildren();
  $('#resultsNote').textContent=release?'Search your Prowlarr sources. Check the platform and file type before downloading.':'Find box art and release information on LaunchBox. Choose a game to search for downloads.';
  lookup.elements.system.hidden=!release;
}
function explore(){
  options(lookup.elements.system,systems.flatMap((s,i)=>i<2||state.systems[s]?[[s,aliases[i]]]:[]));
  show('explore');source(false);lookup.elements.query.focus();
}
$('#discover').onclick=$('#findGame').onclick=explore;
sourceButtons.forEach((b,i)=>b.onclick=()=>{source(!!i);if(lookup.elements.query.value.trim().length>=2)lookup.requestSubmit()});
function autoPlatform(platform){
  const p=platform.toLowerCase();
  const words=['windows','dos','nintendo entertainment system','super nintendo','genesis','master system','game gear','game boy','game boy color','game boy advance','nintendo ds','playstation','turbografx-16','nintendo 64','psp'];
  const indices=[3,8,9,0,1,2,4,5,6,7,10,11,12,13,14];
  return systems[indices.find(i=>p.includes(words[i]))];
}
function jobDays(minutes){return minutes===1440?'24 hours':'10 days'}
function size(n){
  if(!n)return 'Size unknown';
  return n>=1073741824?(n/1073741824).toFixed(2)+' GB':(n/1048576).toFixed(1)+' MB';
}
lookup.onsubmit=async e=>{
  e.preventDefault();
  const query=lookup.elements.query.value.trim(),system=lookup.elements.system.value;
  const current=++sequence,note=$('#resultsNote'),list=$('#results');
  list.replaceChildren();
  note.textContent=releaseMode?'Searching your indexers…':'Searching LaunchBox…';
  try{
    const {items}=await api(releaseMode?'releases':'catalog',{query,system});
    if(sequence!==current)return;
    note.textContent=items.length?(releaseMode?'Check the release and platform. Only download games you have permission to use.':'LaunchBox · Select a title to look for releases.'):'No matches. Try a shorter title or another spelling.';
    for(const item of items){
      if(!releaseMode){
        const {el}=listing(list,item.title,[item.platform,item.year].filter(Boolean).join(' · '),item.image);
        el.append(button('Find releases',()=>{
          const platform=autoPlatform(item.platform);
          source(true);
          lookup.elements.query.value=item.title;
          if(platform)lookup.elements.system.value=platform;
          lookup.requestSubmit();
        }));
      }else{
        const {el}=listing(list,item.title,[item.indexer,size(item.size),item.seeds+' seeds','Seed to 1:1 or '+jobDays(item.minutes)].join(' · '));
        const grab=button('Download',async()=>{
          const status=await api('requests');
          if(!status.connected){await settings();notify('Connect qBittorrent first, then return to Discover.');return}
          if(!confirm('Download for '+system.toUpperCase()+'?\n\n'+item.title+'\n'+size(item.size)+'\n\nOnly use trusted releases.'))return;
          grab.disabled=true;
          try{await api('grab',{id:item.id});await requests()}
          finally{grab.disabled=false}
        },'gold');
        el.append(grab);
      }
    }
  }catch(e){if(sequence===current)note.textContent=e.message}
};
lookup.elements.system.onchange=()=>{if(releaseMode&&lookup.elements.query.value.trim())lookup.requestSubmit()};
let previous;
async function queue(){
  const status=await api('requests');
  if($('#queue').hidden||previous===JSON.stringify(status))return;
  previous=JSON.stringify(status);
  $('#status').textContent=status.connected?'Download progress refreshes automatically. Single compatible ROMs import on completion.':'Connect qBittorrent in Settings to download and track games.';
  const jobs=$('#jobs');jobs.replaceChildren();
  if(!status.jobs.length)jobs.append(tag('p','No requests yet. Find a release in Discover to get started.'));
  for(const job of status.jobs){
    const {el,body}=listing(jobs,job.title,[job.system.toUpperCase(),job.status,job.progress+'%',size(job.size)].join(' · '));
    const bar=tag('progress','');bar.max=100;bar.value=job.progress;body.append(bar);
    if(job.method)body.append(tag('p',[job.method,job.cleanup,'Ratio '+job.ratio].join(' · ')));
    if(job.status==='Manual setup')body.append(tag('p','Disc images, installers and unsupported archives need manual setup.'));
    if(job.files?.length&&job.status==='Ready to import'){
      const select=tag('select','');select.setAttribute('aria-label','Game file');
      options(select,job.files.map((f,i)=>[i,f]));body.append(select);
      el.append(button('Import',async()=>{
        if(['dos','windows'].includes(job.system)&&!confirm('Only import a trusted, portable game executable. Installers require manual setup. Continue?'))return;
        await api('install',{id:job.id,index:Number(select.value)});await queue();
      },'gold'));
    }
    if(job.status==='Imported')el.append(button('Library',home));
    el.append(button('Dismiss',async()=>{
      if(!confirm('Stop tracking this request? Downloads and files will stay in qBittorrent.'))return;
      await api('forget',{id:job.id});await queue();
    }));
  }
}
async function requests(){
  show('queue');previous=null;timer=setInterval(queue,10000);await queue();
}
$('#requests').onclick=requests;
$('#check').onclick=async()=>{await api('check');await queue()};
async function settings(){
  show('connections');
  const s=await api('requests');
  $('#services').textContent=(s.indexer?'Prowlarr configured':'Prowlarr unavailable')+' · '+(s.connected?'qBittorrent configured for games':'qBittorrent disconnected');
  $('#unlink').hidden=!s.connected;$('#connect').hidden=s.connected;
}
$('#settings').onclick=settings;
$('#connect').onsubmit=async e=>{
  e.preventDefault();const form=e.target;
  const save=form.querySelector('button');save.disabled=true;
  try{
    await api('connect',Object.fromEntries(new FormData(form)));
    form.reset();await settings();notify('Connected to qBittorrent.');
  }finally{save.disabled=false}
};
$('#unlink').onclick=async()=>{
  if(!confirm('Remove saved qBittorrent credentials? Active downloads will continue.'))return;
  await api('disconnect');await settings();
};
