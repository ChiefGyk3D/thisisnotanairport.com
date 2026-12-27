const $ = id => document.getElementById(id);
const widths = [5,8,15,3,12];
const pages = flights.length / 6;
const motion = matchMedia('(prefers-reduced-motion: reduce)');
let paused = motion.matches, page = 0, timer, audio, noise, clicks = [];
const clock = new Intl.DateTimeFormat('en-GB',{hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'});
const tick = () => document.querySelector('time').textContent = clock.format(new Date());
tick();
setInterval(tick,1000);
const start = Math.ceil(Date.now()/300000)*300000-900000;
const schedule = flights.map(([flight,dest,gate,status],i) =>
  [clock.format(start+i*300000).slice(0,5),flight,dest.toUpperCase(),gate,status.toUpperCase()]);
function element(parent,type,cls){
  const el=document.createElement(type);
  el.className=cls;
  parent.append(el);
  return el;
}
const rows = Array.from({length:6},()=>{
  const row=element($('rows'),'div','grid row');
  row.setAttribute('role','img');
  const cells=widths.map(width=>{
    const field=element(row,'div','field');
    field.setAttribute('aria-hidden','true');
    return Array.from({length:width},()=>element(field,'span','tile'));
  });
  return {row,cells};
});
const dots=Array.from({length:pages},()=>element($('dots'),'i',''));
function flap(tile,ch,delay){
  const old=tile.dataset.letter;
  if(old===ch)return;
  tile.dataset.letter=ch;
  tile.replaceChildren();
  const face=(letter,cls='')=>{
    const part=element(tile,'i',cls);
    part.textContent=letter;
    return part;
  };
  face(ch);
  if(old===undefined||motion.matches)return;
  const base=face(old,'bottom');
  const top=face(old,'top');
  const bottom=face(ch,'bottom');
  top.animate([{transform:'rotateX(0deg)'},{transform:'rotateX(-90deg)'}],
    {duration:130,delay,fill:'both',easing:'ease-in'});
  bottom.animate([{transform:'rotateX(90deg)'},{transform:'rotateX(0deg)'}],
    {duration:165,delay:delay+130,fill:'both',easing:'ease-out'})
    .onfinish=()=>{base.remove();top.remove();bottom.remove()};
}
function clatter(){
  clicks.forEach(clearTimeout);
  clicks=[];
  if(!audio||motion.matches)return;
  for(let i=0;i<32;i++)clicks.push(setTimeout(()=>{
    if($('sound').ariaPressed!=='true'||document.hidden)return;
    const src=audio.createBufferSource();
    src.buffer=noise;
    src.playbackRate.value=.65+Math.random();
    src.connect(audio.destination);
    src.start();
  },80+i*25+Math.random()*20));
}
$('sound').onclick=async()=>{
  if(!audio){
    audio=new AudioContext();
    noise=audio.createBuffer(1,Math.floor(audio.sampleRate*.04),audio.sampleRate);
    const data=noise.getChannelData(0);
    for(let i=0;i<data.length;i++)data[i]=(Math.random()-.5)*.29*Math.exp(-i*8/data.length);
  }
  await audio.resume();
  const on=$('sound').ariaPressed!=='true';
  $('sound').ariaPressed=String(on);
  $('waves').setAttribute('d',on?'M16 9Q19 12 16 15M19 6Q25 12 19 18':'M16 10L21 15M16 15L21 10');
  clatter();
};
function arm(){
  clearTimeout(timer);
  if(!paused&&!document.hidden&&!$('passTitle').closest('dialog').open)
    timer=setTimeout(()=>show(1),SECONDS*1000);
}
function show(step){
  page=(page+step+pages)%pages;
  rows.forEach(({row,cells},r)=>{
    const values=schedule[page*6+r];
    row.setAttribute('aria-label',values.map((v,i)=>['Time','Flight','Destination','Gate','Status'][i]+' '+v).join(', '));
    cells.forEach((list,c)=>list.forEach((tile,i)=>flap(tile,values[c][i]||' ',r*85+c*55+i*13+Math.random()*65)));
  });
  dots.forEach((dot,i)=>dot.className=i===page?'on':'');
  $('page').textContent='PAGE 0'+(page+1)+' / 0'+pages;
  clatter();
  arm();
}
function pause(value){
  paused=value;
  $('pause').textContent=paused?'':'II';
  $("pause").classList.toggle('play',paused);
  $('pause').setAttribute('aria-label',paused?'Resume rotation':'Pause rotation');
  arm();
}
$('pause').onclick=()=>pause(!paused);
$('prev').onclick=()=>show(-1);
$('next').onclick=()=>show(1);
motion.onchange=()=>pause(motion.matches);
document.addEventListener('visibilitychange',arm);
const pass=document.querySelector('dialog');
$('leave').onclick=()=>{
  const [time,flight,dest,gate]=schedule[page*6+2];
  $('dest').textContent=dest;
  $('details').textContent=flight+'  /  GATE '+gate+'  /  '+time;
  pass.showModal();
  arm();
};
$('exit').href=EXIT_URL;
$('close').onclick=()=>pass.close();
pass.onclose=arm;
$('print').onclick=()=>window.print();
pause(paused);
show(0);
