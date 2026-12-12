'use strict';
const canvas=$('canvas'),ctx=canvas.getContext('2d');
let active,starting=false;
const codes={Escape:1,Minus:12,Equal:13,Backspace:14,Tab:15,BracketLeft:26,BracketRight:27,
 Enter:28,ControlLeft:29,Semicolon:39,Quote:40,Backquote:41,ShiftLeft:42,Backslash:43,
 Comma:51,Period:52,Slash:53,ShiftRight:54,AltLeft:56,Space:57,F11:87,F12:88,
 ControlRight:97,AltRight:100,Home:102,ArrowUp:103,PageUp:104,ArrowLeft:105,
 ArrowRight:106,End:107,ArrowDown:108,PageDown:109,Insert:110,Delete:111};
for(const [start,row] of [[2,'1234567890'],[16,'QWERTYUIOP'],[30,'ASDFGHJKL'],[44,'ZXCVBNM']])
  Array.from(row,(c,i)=>codes[(start===2?'Digit':'Key')+c]=start+i);
for(let i=1;i<=10;i++)codes['F'+i]=58+i;

async function stream(s,kind){
  const response=await fetch('/'+kind+'?run='+s.run,{signal:s.abort.signal});
  if(!response.ok)throw Error('Cannot open '+kind+'. Check other player tabs.');
  const reader=response.body.getReader();
  let data=new Uint8Array(),decoding=false,next=0;
  while(active===s){
    const {value,done}=await reader.read();
    if(done)throw Error('Game stream ended.');
    const bytes=new Uint8Array(data.length+value.length);
    bytes.set(data);bytes.set(value,data.length);data=bytes;
    if(kind==='video'){
      while(data.length>=4){
        const size=new DataView(data.buffer,data.byteOffset).getUint32(0);
        if(data.length<size+4)break;
        const frame=data.subarray(4,size+4);data=data.subarray(size+4);
        if(decoding)continue;
        decoding=true;
        createImageBitmap(new Blob([frame],{type:'image/jpeg'})).then(im=>{
          if(active===s)ctx.drawImage(im,0,0);
          im.close();
        }).finally(()=>decoding=false);
      }
    }else{
      const n=Math.floor(bytes.length/4);
      if(!n)continue;
      data=bytes.subarray(n*4);
      const a=s.audio;
      if(s.muted||next>a.currentTime+.25)continue;
      const buf=a.createBuffer(2,n,48000),samples=new Int16Array(bytes.buffer,0,2*n);
      for(let c=0;c<2;c++){
        const channel=buf.getChannelData(c);
        for(let i=0;i<n;i++)channel[i]=samples[i*2+c]/32768;
      }
      const node=a.createBufferSource();node.buffer=buf;node.connect(a.destination);
      if(next<a.currentTime)next=a.currentTime+.05;
      node.start(next);next+=n/48000;
    }
  }
}
async function finish(s,stop=false){
  if(!s||s!==active)return;
  active=null;clearInterval(s.tick);s.abort.abort();s.audio.close();
  if(document.fullscreenElement)await document.exitFullscreen();
  ctx.clearRect(0,0,1280,720);
  try{if(stop)await api('stop',{run:s.run})}finally{await home()}
}
function key(s,code,down){
  if(!code||s.held.has(code)===down)return;
  if(down)s.held.add(code);else s.held.delete(code);
  s.events.push([1,code,+down]);
}
function release(){
  if(active)for(const code of active.held)key(active,code,false);
}
window.addEventListener('blur',release);
for(const ev of ['keydown','keyup'])window.addEventListener(ev,e=>{
  if(!active||e.metaKey||!codes[e.code]||e.target!==canvas)return;
  e.preventDefault();key(active,codes[e.code],ev==='keydown');
});
canvas.onblur=release;
canvas.oncontextmenu=e=>e.preventDefault();
function point(s,x,y){
  s.x=Math.round(Math.max(0,Math.min(65535,x)));
  s.y=Math.round(Math.max(0,Math.min(65535,y)));
  s.motion=[[3,0,s.x],[3,1,s.y]];
}
canvas.onpointermove=canvas.onpointerdown=canvas.onpointerup=e=>{
  if(!active)return;
  const r=canvas.getBoundingClientRect(),scale=Math.min(r.width/1280,r.height/720);
  point(active,65535*(.5+(e.clientX-r.left-r.width/2)/(1280*scale)),65535*(.5+(e.clientY-r.top-r.height/2)/(720*scale)));
  if(e.type!=='pointermove'){
    if(e.type==='pointerdown'){canvas.focus();canvas.setPointerCapture(e.pointerId)}
    active.events.push(...active.motion);active.motion=[];
    key(active,[272,274,273][e.button],e.type==='pointerdown');
  }
};
canvas.onwheel=e=>{if(active){e.preventDefault();active.events.push([2,8,-Math.sign(e.deltaY)])}};
function pad(s){
  const p=Array.from(navigator.getGamepads?.()||[]).find(Boolean);
  const buttons=s.pc?[272,273,57,1,0,0,0,0,1,28,0,0,103,108,105,106]:
    [44,45,30,31,16,17,0,0,54,28,0,0,103,108,105,106];
  const pressed=new Set();
  if(p&&document.hasFocus()){
    buttons.forEach((code,i)=>{if(code&&p.buttons[i]?.pressed)pressed.add(code)});
    for(let axis=0;axis<2;axis++){
      const v=p.axes[axis]||0;
      if(s.pc&&Math.abs(v)>.16)point(s,s.x+(axis?0:700*v),s.y+(axis?1100*v:0));
      else if(!s.pc&&Math.abs(v)>.5)pressed.add(buttons[(axis?12:14)+(v>0?1:0)]);
    }
  }
  for(const k of s.pad)if(!pressed.has(k))key(s,k,false);
  for(const k of pressed)key(s,k,true);
  s.pad=pressed;
}
async function flush(s){
  if(active!==s)return;
  pad(s);
  if(s.sending||(!s.events.length&&!s.motion.length&&Date.now()-s.last<2000))return;
  s.sending=true;s.last=Date.now();
  const events=s.events.splice(0,96);
  events.push(...s.motion);s.motion=[];
  try{await api('input',{run:s.run,events})}
  catch(e){if(active===s){notify(e.message);await finish(s)}}
  finally{s.sending=false}
}
async function playGame(g){
  if(starting||active)return;
  starting=true;
  const audio=new AudioContext();
  try{
    await audio.resume();
    const {run}=await api('start',{id:g.id});
    const s=active={run,audio,abort:new AbortController(),events:[],motion:[],held:new Set(),pad:new Set(),
      pc:['WINDOWS','DOS'].includes(g.system),x:32768,y:32768,last:0};
    canvas.classList.toggle('pointer',localStorage.getItem('pointer-'+g.id)==='true'||
      (localStorage.getItem('pointer-'+g.id)===null&&g.nativePointer));
    const cursor=$('#cursor');
    function label(){cursor.textContent=canvas.classList.contains('pointer')?'Hide cursor':'Show cursor'}
    label();
    cursor.onclick=()=>{
      localStorage.setItem('pointer-'+g.id,String(canvas.classList.toggle('pointer')));
      label();canvas.focus();
    };
    show('player');$('#now').textContent=g.title;$('#sound').textContent='Mute';
    $('#hint').textContent=s.pc?'Click the screen for keyboard and mouse control.':'Arrows to move · Z / X for buttons · Enter to start · Right Shift to select';
    canvas.focus();s.tick=setInterval(()=>flush(s),16);
    for(const kind of ['video','audio'])stream(s,kind).catch(e=>{
      if(active!==s)return;
      notify(e.message);
      if(kind==='video')finish(s);
    });
  }catch(e){audio.close();notify(e.message)}
  finally{starting=false}
}
$('#sound').onclick=()=>{active.muted=!active.muted;$('#sound').textContent=active.muted?'Unmute':'Mute';canvas.focus()};
$('#full').onclick=()=>{canvas.focus();canvas.requestFullscreen()};
$('#stop').onclick=()=>{if(confirm('Exit this game? Unsaved progress may be lost.'))finish(active,true);else canvas.focus()};
