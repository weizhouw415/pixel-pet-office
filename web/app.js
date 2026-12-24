'use strict';
const {people,seatOrder,states,makePainter}=OfficeArt;
const byId=id=>document.getElementById(id), room=byId('room');
const painter=makePainter(room.getContext('2d'));
const still=matchMedia('(prefers-reduced-motion: reduce)').matches;
const reasons=[
  '来自这台 Mac 的 Codex 任务事件。等待确认时，请在原会话或小板上处理。',
  '来自这台 Mac 的 Claude Code 任务事件。',
  '使用 Antigravity 的会话摘要状态。过期的运行记录不计为正在工作。',
  '统计 Mini Harness 已连接的工作节点和当前执行的任务。一个 Mini Harness 工位可管理多个节点。',
  '来自 Flag Command 所在服务器的 Hermes 网关。按网关任务开始、结束和取消事件更新。',
  '运行在 Windows 的 WSL 中的 Hermes 网关。按任务开始和结束事件更新。若持续未知，请更新 WSL 采集器并重启网关。',
  '读取 WorkBuddy 的运行任务和自动化执行状态。历史会话的 active 标记不会单独算作工作中。',
  '此工位可以确认 Gemini 应用是否在运行，暂时无法区分思考中和空闲。',
  '来自 Mac 上 Kimi 的本地会话状态。',
  '读取 QwenWorkCN 的运行状态，仅统计近期任务。',
  '此工位可以确认 DoubaoWork 应用是否在运行，任务详情暂不可用。'
];
const ids=people.map(p=>p[2]);
let floor=0, targets=[], data=null, locked=true, connected=false, tick=1, offset=0;
let dialog=null, seen=Number(localStorage.getItem('seen')||0), pending=false, generation=0;
let theme=localStorage.getItem('light')||'auto';
const dateFmt=new Intl.DateTimeFormat('zh-CN',{month:'long',day:'numeric',weekday:'long'});
const time=(d,second=false)=>new Date(d*1000).toTimeString().slice(0,second?8:5);
const seat=i=>data?.seats[ids[i]];
const state=i=>connected?seat(i)?.state??6:6;
const title=i=>people[i][3];
const el=(tag,txt,cls)=>{
  const node=document.createElement(tag);
  if(txt!==undefined)node.textContent=txt;
  if(cls)node.className=cls;
  return node;
};
const night=()=>theme==='auto'?(new Date().getHours()>=19||new Date().getHours()<7):theme==='night';
const nameOf=i=>{
  const v=seat(i);
  if(locked)return '未登录';
  if(!connected)return '连接中断';
  if(!v || v.link==='new')return '待接入';
  if(v.link==='stale')return '心跳中断';
  return states[v.state] + (v.busy>1?' × '+v.busy:'');
};
function portrait(i,unit=3) {
  const c=el('canvas');c.width=20*unit;c.height=22*unit;
  makePainter(c.getContext('2d')).portrait(i,i<0?0:state(i),3,unit);
  return c;
}
function draw(){
  const t=new Date(), dark=night();
  if(dark!==document.body.hasAttribute('data-night')){
    document.body.toggleAttribute('data-night',dark);
    byId('theme').textContent=dark?'☀':'☾';
  }
  const unread=data?.events.filter(e=>e[2]>seen).length||0;
  targets=painter.paint({floor,status:ids.map((_,i)=>state(i)),still,unread,locked,connected},
                        tick++,t,dark);
  if(dialog==='clock')byId('big').textContent=time(t.getTime()/1000,true);
}
function selectFloor(n){floor=n;refresh()}
function switchLight(){
  theme=night()?'day':'night';localStorage.setItem('light',theme);draw();
}
function events(n=40,only=-1) {
  const list=el('ol');
  for(const [key,s,t] of (data?.events||[]).filter(e=>only<0||e[0]===ids[only]).slice(0,n)){
    const i=ids.indexOf(key);
    if(i<0)continue;
    const li=el('li');
    li.append(el('i','','led s'+s),el('b',title(i)),el('span',states[s]),el('time',time(t)));
    li.title=new Date(t*1000).toLocaleString();
    list.append(li);
  }
  if(!list.children.length)list.append(el('li','近 24 小时暂无变化'));
  return list;
}
function refresh(){
  document.body.toggleAttribute('data-live',connected);
  byId('first').setAttribute('aria-pressed',floor===0);
  byId('second').setAttribute('aria-pressed',floor===1);
  byId('today').textContent=dateFmt.format(new Date());
  byId('gate').hidden=!locked;
  byId('live').hidden=byId('logout').hidden=locked;
  byId('link').textContent=connected?'已连接':locked?'未登录':'正在重连';
  byId('link').classList.toggle('ok',connected);
  let work=0,wait=0;
  if(!locked){
    const roster=byId('roster'), active=document.activeElement?.dataset.seat;
    roster.replaceChildren();
    for(let slot=floor*6;slot<floor*6+6;slot++){
      const i=seatOrder[slot];
      if(i===undefined){roster.append(el('div','＋  预留工位','card empty'));continue}
      const s=state(i), item=el('button',undefined,'card'), text=el('span'), tag=el('small');
      if(s===1)work++;if(s===2)wait++;
      tag.append(el('i','','led s'+s),document.createTextNode(nameOf(i)));
      text.append(el('strong',title(i)),tag);
      item.append(portrait(i),text);
      item.dataset.seat=i;item.onclick=()=>open(i);
      roster.append(item);
      if(String(i)===active)item.focus({preventScroll:true});
    }
    byId('events').replaceChildren(...events(4).children);
    byId('stamp').textContent=connected?'更新于 '+time(data.now+offset,true):'已暂停 · 等待重连';
    byId('hint').textContent='点选工位查看详情 · 收发台保留近 24 小时动态';
  }
  byId('summary').textContent=locked?'每层 6 席':connected?work+' 位工作中 · '+wait+' 位待确认':'状态暂不可用';
  if(dialog!==null&&dialog!=='clock')renderDialog();
  draw();
}
function renderDialog(){
  const inner=byId('inside'), i=dialog;
  inner.replaceChildren();
  if(i==='clock'){
    const clock=el('time','','large');clock.id='big';inner.append(el('h2',dateFmt.format(new Date())),clock);return;
  }
  if(i==='mail'){
    seen=data.now;localStorage.setItem('seen',seen);
    inner.append(el('h2','收发台'),el('p','两层办公室近 24 小时的状态变化。Mac 通知和应用未读数仅在小板上显示。'),events());return;
  }
  const v=seat(i), header=el('div',undefined,'hero'), info=el('div'), tag=el('span',undefined,'tag');
  tag.append(el('i','','led s'+state(i)),document.createTextNode(nameOf(i)));
  info.append(el('h1',title(i)),tag);header.append(portrait(i,5),info);
  inner.append(header,el('p',reasons[i]));
  if(i===3&&v?.link==='live'&&connected)inner.append(el('h2',v.total+' 个节点在线 · '+v.busy+' 个活跃任务'));
  if((i===4||i===5)&&state(i)===1)inner.append(el('h2',v.busy+' 个进行中的任务'));
  if(i===5&&v?.link==='new')inner.append(el('p','在 WSL 中运行安装脚本并输入一次性配对码。首次上报后会自动入座。'));
  if(v?.seen)inner.append(el('small','最近上报 '+new Date(v.seen*1000).toLocaleString()));
  inner.append(events(5,i));
}
function open(i){
  if(locked&&i!=='clock'){byId('password').focus();return}
  dialog=i;renderDialog();byId('detail').showModal();draw();
}
byId('detail').onclose=()=>{dialog=null;draw()};
byId('detail').onclick=e=>{if(e.target===byId('detail'))byId('detail').close()};
byId('close').onclick=()=>byId('detail').close();
byId('first').onclick=()=>selectFloor(0);byId('second').onclick=()=>selectFloor(1);
byId('theme').onclick=switchLight;byId('all').onclick=()=>open('mail');
room.onclick=e=>{
  const b=room.getBoundingClientRect(),x=(e.clientX-b.left)*640/b.width,y=(e.clientY-b.top)*172/b.height;
  const target=targets.find(t=>x>=t.x&&x<t.x+t.w&&y>=t.y&&y<t.y+t.h);
  if(!target)return;
  const k=target.id;
  if(k==='floors')selectFloor(1-floor);
  else if(k==='theme')switchLight();
  else if(k.startsWith('pet'))open(Number(k.slice(3)));
  else open(k);
};
function forget(){
  data=null;connected=false;locked=true;byId('detail').close();dialog=null;
  for(const name of ['roster','events','inside'])byId(name).replaceChildren();
  byId('hint').textContent='时钟使用设备本地时间';refresh();
}
async function api(path,body){
  const r=await fetch('/api/'+path,{method:body?'POST':'GET',body:body?JSON.stringify(body):undefined,
    headers:body?{'Content-Type':'application/json'}:{},cache:'no-store',signal:AbortSignal.timeout(6500)});
  if(!r.ok)throw r.status;
  return r.json();
}
function apply(d){
  data=d;locked=false;connected=true;offset=Math.round(Date.now()/1000)-data.now;refresh();
}
async function poll(){
  if(pending)return;pending=true;
  const g=generation;
  try{const d=await api('status');if(g===generation)apply(d)}
  catch(err){if(g===generation){if(err===401)forget();else{connected=false;refresh()}}}
  finally{pending=false}
}
byId('login').onsubmit=async e=>{
  e.preventDefault();generation++;
  const field=byId('password'), error=byId('error');
  error.textContent='';field.disabled=true;
  try{apply(await api('login',{password:field.value.trim()}));field.value=''}
  catch(err){error.textContent=err===401?'访问密码有误':err===429?'请稍后再试':'暂时连不上状态中心'}
  finally{field.disabled=false}
};
byId('logout').onclick=async()=>{
  generation++;
  try{await api('logout',{});forget()}
  catch{byId('link').textContent='退出失败，请重试'}
};
makePainter(byId('bell').getContext('2d')).portrait(-1,0,2,3);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)poll()});
setInterval(()=>{if(!document.hidden&&!locked)poll()},4000);
setInterval(()=>{if(!document.hidden)draw()},still?1000:360);
draw();poll();
