// Native display coordinates. Same painter for interactive web and firmware.
(() => {
'use strict';
const people = [
  ['Codex','codex','codex','Codex'],
  ['Claude','claude','claude','Claude Code'],
  ['AGY','agy','agy','Antigravity'],
  ['Mini','mini','mini','Mini Harness'],
  ['Hermes','fc','hermes-fc','Hermes · 服务器'],
  ['pupu','pupu','hermes-wsl','pupu'],
  ['Buddy','workbuddy','workbuddy','WorkBuddy'],
  ['Gemini','gemini','gemini','Gemini'],
  ['Kimi','kimi','kimi','Kimi'],
  ['Qwen','qwen','qwen','QwenWorkCN'],
  ['Doubao','doubao','doubao','DoubaoWork']
];
const seatOrder = [0,2,6,3,4,5,1,7,8,9,10];
const states = ['空闲','工作中','待确认','已完成','异常','离线','未知','在线'];
const palette = ['#fff2c7','#77ebda','#ffd552','#a7ec85','#ff8176','#bccbd7','#ded7fc','#87cdfb'];
const alphabet = {
  '0':[14,17,19,21,25,17,14], '1':[4,12,4,4,4,4,14], '2':[14,17,1,6,8,16,31],
  '3':[30,1,1,14,1,1,30], '4':[2,6,10,18,31,2,2], '5':[31,16,30,1,1,17,14],
  '6':[6,8,16,30,17,17,14], '7':[31,1,2,4,8,8,8], '8':[14,17,17,14,17,17,14],
  '9':[14,17,17,15,1,2,12], A:[14,17,17,31,17,17,17], B:[30,17,17,30,17,17,30],
  C:[15,16,16,16,16,16,15], D:[30,17,17,17,17,17,30], E:[31,16,16,30,16,16,31],
  F:[31,16,16,30,16,16,16], G:[15,16,16,23,17,17,15], H:[17,17,17,31,17,17,17],
  I:[14,4,4,4,4,4,14], J:[7,2,2,2,2,18,12], K:[17,18,20,24,20,18,17],
  L:[16,16,16,16,16,16,31], M:[17,27,21,21,17,17,17], N:[17,25,21,21,19,17,17],
  O:[14,17,17,17,17,17,14], P:[30,17,17,30,16,16,16], Q:[14,17,17,17,21,18,13],
  R:[30,17,17,30,20,18,17], S:[15,16,16,14,1,1,30], T:[31,4,4,4,4,4,4],
  U:[17,17,17,17,17,17,14], V:[17,17,17,17,17,10,4], W:[17,17,17,21,21,21,10],
  X:[17,17,10,4,10,17,17], Y:[17,17,10,4,4,4,4], Z:[31,1,2,4,8,16,31],
  '-':[0,0,0,31,0,0,0], '?':[14,17,1,2,4,0,4], '!':[4,4,4,4,4,0,4],
  '/':[1,1,2,4,8,16,16], '%':[25,26,2,4,8,11,19], '+':[0,4,4,31,4,4,0]
};

function makePainter(c) {
  const ink='#302937', wood='#663e39', white='#fff8dc', pine='#1d4144', mint='#8ce5c2';
  let model, now, tick, night, targets, count;
  const r=(x,y,w,h,col)=>{
    c.fillStyle=col;
    c.fillRect(Math.round(x),Math.round(y),w,h);
  };
  function cut(x,y,w,h,col,k=2) {
    r(x+k,y,w-2*k,h,col); r(x,y+k,w,h-2*k,col);
    if(k>2) r(x+2,y+2,w-4,h-4,col);
    if(k>4) r(x+4,y+1,w-8,h-2,col);
  }
  function box(x,y,w,h,col,edge=ink,k=4) {
    cut(x,y,w,h,edge,k); cut(x+2,y+2,w-4,h-4,col,Math.max(1,k-2));
  }
  function pixelText(value,cx,top,col=white,s=2,sy=s,gap=s) {
    const chars=String(value).toUpperCase().split('');
    const width=ch=>(ch===':'?1:ch===' '?2:5)*s;
    let x=Math.round(cx-(chars.reduce((n,ch)=>n+width(ch)+gap,0)-gap)/2);
    for(const ch of chars){
      if(ch===':'){
        r(x,top+sy*2,s,sy,col); r(x,top+sy*4,s,sy,col);
      }else if(alphabet[ch]){
        alphabet[ch].forEach((row,y)=>{
          for(let bit=0;bit<5;bit++) if(row&(16>>bit))r(x+bit*s,top+y*sy,s,sy,col);
        });
      }
      x+=width(ch)+gap;
    }
  }
  function label(str,x,y,col=ink,size=15,align='left',weight=600) {
    c.fillStyle=col; c.textBaseline='middle'; c.textAlign=align;
    c.font=weight+' '+size+'px "PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif';
    c.fillText(str,x,y);
  }
  function stamp(x,y,rows,colors,unit=2) {
    rows.forEach((line,i)=>{
      for(let j=0;j<line.length;j++) if(colors[line[j]])r(x+j*unit,y+i*unit,unit,unit,colors[line[j]]);
    });
  }
  function point(id,name,x,y,w,h){
    targets.push({id,name,x,y,w,h});
  }
  function shade(x,y,w,h,a=.22) {
    cut(x+2,y+3,w,h,'rgba(68,39,47,'+a+')',4);
  }
  function shelf(x,y,w){
    r(x+3,y+6,w-2,3,'#af7655');
    box(x,y,w,8,'#af6443',wood,2);r(x+3,y+2,w-6,2,'#fac77e');
  }
  function frame(x,y,w,h) {
    shade(x,y,w,h);
    box(x,y,w,h,'#9b6242',wood);r(x+4,y+2,w-8,2,'#f4bc73');
    box(x+4,y+4,w-8,h-8,pine,ink,2);
    r(x+7,y+h-8,w-14,2,'#3d6960');
  }
  function windowPane(x,w,offset) {
    const y=1, h=39;
    box(x-4,y,w+8,h+4,'#ab714b',wood);
    r(x,y+3,w,h-2,night?'#364777':'#74cde0');
    r(x,16,w,21,night?'#686592':'#a9e9e5');
    r(x,24,w,12,night?'#e5998b':'#fff3bc');
    if(night) {
      cut(x+16+offset,6,10,10,'#fff4bb',3);
      cut(x+20+offset,4,8,9,'#364777');
      for(let j=0;j<4;j++)r(x+7+j*19,6+(j*17%15),2,2,white);
    }else{
      for(const j of [0,1]){
        const a=x+4+j*(w-43)+offset, b=j===1?11:18;
        r(a,b,30,4,'#fffade');r(a+5,b-3,17,3,white);r(a+9,b-6,9,4,white);
      }
    }
    const green=night?['#384b70','#27415c','#213849']:['#a6cf83','#76b782','#3c907a'];
    for(let j=0;j<w-5;j+=6){
      const b=20+(5*j+offset*13)%9;
      cut(x+j,b,7,38-b,green[0]);r(x+j,b+3,7,35-b,green[1]);
      r(x+j+2,b+7,4,31-b,green[2]);
    }
    for(const a of [x+2,x+Math.floor(w/2)+2]) {
      r(a,4,3,33,'#ffffff55');r(a+6,4,2,32,'#ffffff33');
    }
    for(const a of [x-2,x+w/2-3,x+w-3]) {
      r(a,3,6,36,wood);r(a+1,4,3,35,'#ffcf88');
    }
    r(x-1,12,w+2,3,'#a36545');r(x,12,w,1,'#ffe8a5');
    shelf(x-7,37,w+14);
  }
  function leaf(x,y,flip,size=2) {
    const l=['...kkk','..kbbk','.kblgk','kblggk','klggk.','kggk..','kkk...'];
    stamp(x,y,flip?l.map(a=>a.split('').reverse().join('')):l,
      {k:'#244543',b:'#96c955',g:'#39845a',l:'#6aaf4a'},size);
  }
  function fern(x,y,n){
    for(let j=0;j<n;j++){
      r(x+2*(j%2),y+j*6,2,8,'#3c6542');
      leaf(x+(j%2?-8:2),y+j*6,!!(j%2),j<2?2:1);
    }
  }
  function plant(x,base,big=false){
    if(big) {
      shade(x-13,base-6,25,7);
      box(x-10,base-17,20,18,'#b3503b',wood);
      r(x-7,base-14,11,12,'#ea8854');r(x-5,base-13,3,10,'#ffbf70');
      box(x-13,base-20,26,8,'#ffaf68',wood,2);
      r(x-2,base-45,4,26,'#316146');
      for (const [a,b,f] of [[-18,-41,1],[-3,-48,0],[-22,-33,1],[1,-36,0],[-11,-29,1],[-2,-27,0]])
        leaf(x+a,base+b,f,3);
    }else{
      box(x-6,base-9,12,10,'#dc7742',wood,2);
      r(x-4,base-6,5,5,'#ffb760');r(x-6,base-8,12,2,'#ffda84');
      r(x-1,base-16,2,10,'#39614b');leaf(x-7,base-16,true,1);leaf(x,base-18,false,1);
    }
  }
  function corkboard(x,y){
    shade(x,y,51,31);
    box(x,y,51,31,'#ac7247',wood,2);r(x+4,y+3,43,24,'#c38a51');
    for(const [a,b,col] of [[6,6,'#fff2c3'],[28,11,'#9cdcc1'],[19,5,'#ffc564'],[37,5,'#ffe3bf']]){
      r(x+a+1,y+b+2,9,12,'#955541');r(x+a,y+b,9,11,col);
      r(x+a+3,y+b-1,3,3,'#bd4140');r(x+a+2,y+b+5,5,1,'#9a7252');
    }
  }
  function bookStack(x,y){
    for(const [n,w,co] of [[0,18,'#bc5e4f'],[1,16,'#548479'],[2,18,'#da9954']]){
      const u=x+n%2*3,v=y-5*n;
      r(u,v-5,w,6,wood);r(u+1,v-4,w-2,4,co);r(u+4,v-3,w-5,2,'#fff2c6');
    }
  }
  function rug(x,y,w,h,col,light,edge){
    cut(x,y,w,h,edge,6);cut(x+2,y+2,w-4,h-4,col,4);
    cut(x+5,y+5,w-10,h-10,light,3);cut(x+7,y+7,w-14,h-14,col,3);
    for(let i=x+14;i<x+w-12;i+=12){
      r(i,y+3,3,2,light);r(i,y+h-5,3,2,light);
    }
    for(let j=y+10;j<y+h-6;j+=6){
      r(x-2,j,3,3,edge);r(x+w-1,j,3,3,edge);
    }
  }
  function interior(){
    const wall=44;
    r(0,0,640,172,'#dfa86a');
    let seed=314159;
    const rand=n=>{seed=(seed*16807)%2147483647;return seed%n};
    for(let j=0;j<13;j++) {
      const y=wall+j*11;
      const length=84;
      for(let i=-1;i<8;i++){
        const x=i*length+((j*31)%length);
        r(x,y,length,11,'#b67b54');r(x+1,y,length-1,10,['#dfa56a','#e8b072','#e2aa6c','#edb87d'][rand(4)]);
        r(x+2,y,length-2,1,'#f9ca88');
        for(let k=0;k<4;k++)r(x+rand(59)+2,y+2+rand(7),rand(11)+4,1,k%2?'#f3c081':'#d69964');
        r(x+4,y+4,2,2,'#c98d58');r(x+length-4,y+6,2,1,'#c98d58');
      }
    }
    r(0,0,640,wall,'#f2d59d');
    for(let i=0;i<640;i+=14){
      r(i,0,2,wall,'#eac48a');r(i+2,0,1,wall,'#ffe3aa');
    }
    r(0,wall-17,640,17,'#477662');r(0,wall-16,640,2,'#86aa77');
    for(let i=0;i<640;i+=13)r(i,wall-13,2,9,'#356053');
    r(0,wall-5,640,5,'#593f36');r(0,wall-4,640,2,'#aa6a45');
    r(0,wall,640,5,'#6e3f4040');r(0,wall+5,640,2,'#86543629');
    windowPane(95,90,0); windowPane(389,80,6);
    if(!night){
      for(const start of [95,389]) for(let i=0;i<52;i++){
        r(start-i*2,wall+i*2,34,2,'#fff1a232');
        r(start-i*2+40,wall+i*2,36,2,'#fff1a232');
      }
    }
    corkboard(201,6);
    r(0,0,640,3,'#674334');r(0,3,640,2,'#bd8050');
    fern(79,0,5);fern(186,0,3);fern(478,0,6);fern(494,0,3);
      rug(15,52,479,112,'#92a477','#c5cf8c','#667658');
      plant(7,96,true);plant(496,159,true);
    rug(521,69,108,93,'#b25b4c','#f8b776','#8c4940');
    if(night) {
      r(0,0,640,172,'rgba(27,35,76,0.45)');
      for(const x of [82,257,489]){
        for(let i=0;i<14;i++){
          r(x-10-i*2,30+2*i,20+4*i,2,'rgba(255,208,87,'+(.38-i*.023)+')');
        }
        r(x-1,0,3,19,ink);
        box(x-6,18,12,14,'#ffd374',ink,3);
        r(x-9,23,18,5,'#b45e41');r(x-7,23,14,2,'#edac60');r(x-3,28,6,3,white);
      }
    }
  }
  function wallControls(){
    const floor=model.floor;
    frame(7,6,62,34);
    pixelText((floor+1)+'F',31,16,white);
    for(let k=0;k<5;k++)r(49+Math.min(k,4-k)*2,17+k*2,4,2,mint);
    if(!model.board&&model.status.some((s,i)=>(s===4||s===2)&&Math.floor(i/count)!==floor)){
      box(54,1,19,19,'#ffae48',ink,5);r(62,5,3,7,ink);r(62,13,3,2,ink);
    }
    point('floors','选择楼层，当前 '+(floor+1)+' 楼',0,0,82,44);
    frame(265,4,110,38);
    if(!model.board){
      pixelText(clock(),320,12,white,3,3,4);
      r(318,18,3,3,mint);r(318,24,3,3,mint);
    }
    point('clock','查看时钟',259,0,122,44);
    if(model.board){
      frame(462,2,176,33);
      for(let i=0;i<4;i++)r(475+8*(i%2),11+8*Math.floor(i/2),6,6,white);
      r(500,9,2,18,'#4e7970');
    }else{
      frame(513,6,116,34);
      box(525,17,12,12,model.connected?mint:'#f4bc70',ink,3);
      pixelText(model.connected?'LIVE':model.locked?'LOCK':'SYNC',568,16,white);
      r(599,13,2,20,'#508178');
      stamp(606,15,night?['..##...','.##....','###....','###...#','#######','.#####.','..###..']:['...#...','.#...#.','..###..','#.###.#','..###..','.#...#.','...#...'],{'#':'#ffd566'});
      point('theme','切换昼夜',508,0,130,44);
    }
  }
  function clock(){
    return String(now.getHours()).padStart(2,'0')+':'+String(now.getMinutes()).padStart(2,'0');
  }
  // Every badge is drawn on the same 20×20 grid used by the display.
  function pet(kind,cx,top,s,phase,unit=2) {
    const pos=(a,b,w,h,col)=>r(cx+(a-10)*unit,top+b*unit,w*unit,h*unit,col);
    const art=(a,b,rows,colors)=>stamp(cx+(a-10)*unit,top+b*unit,rows,colors,unit);
    const pill=(a,b,w,h,fill,shade,k=2)=>{
      for(let j=0;j<h;j++){
        const d=Math.max(0,k-Math.min(j,h-j-1));
        pos(a+d,b+j,w-2*d,1,ink);
        if(j>0&&j<h-1)pos(a+d+1,b+j,w-2*d-2,1,j>=h-3?shade:fill);
      }
    };
    const cream='#fff6df', snow='#fffaff', ruby='#ff7159', blue='#3e73ed';
    const theme={
      codex:['#99b5ff','#5356d5'],workbuddy:['#21d4ac','#068e78'],mini:['#394353','#191c26'],
      gemini:['#897aff','#4542af'],agy:['#f7ffff','#afd0f3'],fc:['#faba45','#bc593d'],
      pupu:['#ffbe53','#287b7b'],kimi:['#353343','#181822'],claude:['#fb995b','#ce603b'],
      qwen:['#16d47b','#06804f'],doubao:['#75afff','#3758de'],mail:['#ffda58','#e68638']
    };
    const [t,d]=theme[kind];
    let face=ink, blush='#ff9281', eyes=12;
    pill(3,12,14,8,d,t);pos(7,16,6,3,cream);pos(9,16,2,2,t);
    if(kind==='codex'){
      // Periwinkle terminal cloud
      art(0,1,['.......######.......','.....##wwwwww##.....','....#wlllllllla#....','..##wlllllllllaa##..','.#wlllllllllllllaa#.','#wllllllaaaaaaaabaa#','#wlllaaaaaaaaaabbbb#','#lllaaaaaaaaaabbbbb#','.##aaaaaaaaabbbbb##.','..#aaaaaaabbbbbbb#..','.#aaaaaabbbbbbbbbb#.','#aaaaabbbbbbbbbbbbd#','#aaabbbbbbbbbbbbbbd#','.##bbbbbbbbbbbbdd##.','...##dddddddddd##...','.....##########.....'],{'#':ink,w:'#e9ecff',l:'#aebeff',a:'#8588ff',b:'#6566f6',d});
      art(4,4,['ww..........','.ww.........','..ww........','.ww.........','ww...wwwwww.'],{w:snow});
      face=cream;blush='#dda8ff';eyes=11;
    }else if(kind==='workbuddy'){
      pill(1,1,18,16,t,d,3);
      art(0,0,['..............##....','.............#ww#...','...........##www#...','..........#wwwwww#..','..##....##wwwwwwww#.','.#ww####wwwwggggwww#','.#wwwwwwwwgggggggw#.','..#wwwwwgggggwwggg#.','..#wwwgggwwgggwggg#.','..#wwgggggwggggggg#.','..#wgggggggggggggg#.'],{'#':ink,w:snow,g:'#15c79d'});
      pos(3,11,14,2,'#2add94');pos(4,13,12,2,'#82e869');
    }else if(kind==='mini'||kind==='kimi'){
      pill(1,1,18,16,t,d,3);face=snow;
      if(kind==='mini'){
        art(4,4,['ww........ww','www......www','wwww....wwww','ww.ww..ww.ww','ww..wwww..ww','ww...ww...ww'],{w:snow});
        art(13,6,['..s..','..s..','sssss','.sss.','..s..'],{s:'#93e7ff'});
      }else{
        art(6,3,['ww....ww','ww...ww.','ww..ww..','wwwww...','ww..ww..','ww...ww.','ww....ww'],{w:snow});pill(13,0,6,6,'#009bff','#0868f4',2);
      }
    }else if(kind==='gemini'){
      pill(3,7,14,10,cream,'#f1a9bc');
      art(0,-1,['.........##.........','........#rr#........','........#rr#........','.......#orrb#.......','.......#orbb#.......','......#yoabbb#......','.....#yyoabbbb#.....','...##yyoabbbbbb##...','.##yyyoagbbbbbbba##.','#yyyyoagggbbbbbbbbb#','.##yyaggggbbbbbba##.','...##gggggabbba##...','.....#gggaabb#......','......#gaaab#.......','.......#aaa#........','........#aa#........','.........##.........'],{'#':ink,r:'#ff6252',o:'#ff9d3b',y:'#ffdb47',g:'#55d997',a:'#8d75ff',b:'#539afe'});
      pill(5,10,10,7,'#fff9df','#bfc4ff',2);
    }else if(kind==='agy'){
      pill(1,1,18,16,snow,d,4);
      art(2,1,['......#yy#......','.....#yrrr#.....','.....#grrr#.....','....#ggrrrr#....','....#gvvvvr#....','...#gvvaavvv#...','...#cva..avv#...','..#cba....abb#..','..#bb......ab#..','.#bb........bb#.','#bb..........bb#'],{'#':ink,y:'#ffd94d',r:'#ff6956',g:'#74d9a9',a:'#8769f2',v:'#ad69ee',c:'#50ccc9',b:'#428aff'});
      eyes=12;
    }else if(kind==='pupu'){
      // A little apiary keeper with round amber ears, a neckerchief and a honey crock.
      pill(0,0,7,7,t,'#dd783d');pill(13,0,7,7,t,'#dd783d');
      pos(2,2,3,3,'#a95335');pos(15,2,3,3,'#a95335');
      pill(1,2,18,14,t,'#ee9035',4);
      pos(6,3,7,1,'#ffe293');pos(4,4,3,1,'#ffe293');
      art(6,8,['..oooo..','.oooooo.','ooobbooo','oooobooo','.oooooo.'],{o:'#ffe5a2',b:ink});
      art(3,14,['#rrrrrrrrrrrr#','.#drbbbbbbdr#.','..#byyyyyyb#..','..#bgggnygb#..','..#bgnngngb#..','...bggggggb...','....bbbbbb....'],
          {'#':ink,r:'#ed5942',d:'#a7312f',b:ink,y:'#ffe680',g:'#b5643f',n:'#ffb531'});
      art(11,0,['.w.w..','..###.','.#yby#','..###.'],{'#':ink,w:snow,y:'#ffe765',b:wood});
      eyes=8;
    }else if(kind==='fc'){
      // Dark bob, laurel wings and a gold headband.
      pill(2,1,16,17,'#393044','#1f1e2b',4);
      pill(3,6,14,11,'#ffedd0','#f2b38f',3);
      art(1,0,['.......####.......','.....##xwwx##.....','....#xwwxxxxa#....','...#xwxxxxxxxx#...','##.#xxxxxxaxxw#..#','#w#xxxxxxxa#xxa##w','#ww#aaaaaa###xx#ww','.#waaaaa#..###aww#','..#tttttettttttt#.','...#tttewetttt#...','...#...tet....#...'],{'#':ink,x:'#242337',a:'#585162',t,w:snow,e:d});
      pos(1,10,2,6,ink);pos(17,10,2,6,ink);pos(2,15,2,1,t);pos(16,15,2,1,t);
    }else if(kind==='claude'){
      pill(3,4,14,13,t,d,3);
      art(0,0,['........##...##.....','....##..#t#.#t#.....','...#tt#.#t##tt#.##..','....#tt#ttttt###tt#.','.##..#ttttttttttt#..','#tt##tttttttttt##...','.#ttttttttttttt####.','..##ttttttttttttttt#','...#tttttttttt#####.','.##ttttttttttttt#...','#tttttttttttttttt##.','.##tttttttttttttttt#','..#tttttttttttttt##.'],{'#':ink,t});
    }else if(kind==='qwen'){
      pill(1,1,18,16,t,d,3);
      art(4,2,['....www.....','...wwwwww...','.ww..wwwwww.','wwww...wwww.','wwwww....ww.','wwww..ww....','ww...wwwwww.','....wwwwwwww','....wwwww...'],{w:snow});
    }else if(kind==='doubao'){
      pill(1,1,18,16,snow,'#aecafe',4);
      art(3,2,['...aaaaaa.....','..aaabbbbaa...','.aaa....bbba..','baaa.....bbba.','bbbbaaa...bbb.','bbbb..aaaaabb.','cbb......aaab.','.cbba....aaac.','...ccbaaaacc..','.....cccc.....'],{a:'#7abaff',b:'#3967f4',c:'#4942c1'});
      eyes=13;
    }else{
      pill(1,4,18,13,t,d,4);
      art(1,-1,['....dddddddddd....','..ddbbbbbbbbbbdd..','.dbbbbbbyybbbbbbd.','dbbbbbbywwybbbbbbd','dbbbbbbbyybbbbbbbd','.dddddddddddddddd.','..dccccccccccccccd','...dddddddddddddd.'],{d:ink,b:'#3e7794',c:'#274862',y:'#ffbf42',w:'#ffefa7'});
      pos(4,16,12,3,'#33698a');pos(9,17,2,2,white);eyes=10;
    }
    for(const i of (kind==='pupu'?[5,13]:[6,12])){
      if(s===5||phase%37===0)pos(i,eyes+1,3,1,face);
      else if(s===3){pos(i,eyes,3,1,face);pos(i,eyes+1,1,1,face);pos(i+2,eyes+1,1,1,face);}
      else{pos(i,eyes-1,2,3,face);if(face===ink)pos(i,eyes-1,1,1,snow);if(s===4)pos(i+1,eyes+2,1,2,'#7ce6ff');}
    }
    if(kind!=='gemini'){pos(4,eyes+2,2,1,blush);pos(14,eyes+2,2,1,blush);}
    if(kind==='pupu'){pos(8,10,4,1,ink);pos(9,11,2,1,ink);}
    else if(kind==='mail'){pos(8,11,4,3,'#9b482b');pos(7,12,6,1,'#ad4722');pos(8,12,4,1,'#ff8d34');}
    else if(kind!=='pupu')pos(9,eyes+1,2,s===2?2:1,face);
    for(const a of [3,13]){
      const b=17+(s===1&&((phase%2===0)===(a===3))?1:s===3?-2:0);
      pos(a,b,4,3,ink);pos(a+1,b,2,2,t);
    }
  }
  function symbol(x,y,s) {
    const marks=[
      ['.......','.......','.......','.......','#..#..#'],
      ['#......','.#.....','..#....','.#.....','#..####'],
      ['..##...','..##...','..##...','.......','..##...'],
      ['......#','.....##','#...##.','##.##..','.###...','..#....'],
      ['##..##.','.####..','..##...','.####..','##..##.'],
      ['.#####.','....#..','...#...','..#....','.#####.'],
      ['.####..','....##.','..###..','.......','..##...'],
      ['..###..','.#####.','##...##','.#####.','..###..']
    ];
    stamp(x-7+(s===2?1:0),y-5-(s===0?3:0),marks[s],{'#':ink});
  }
  function balloon(x,y,s,phase){
    y+=s===2&&!model.still&&phase%8<4?-2:0;
    shade(x-13,y-10,26,20);
    box(x-13,y-10,26,21,palette[s],ink,5);
    r(x-9,y+10,8,3,ink);r(x-9,y+13,5,2,ink);r(x-7,y+8,5,3,palette[s]);
    r(x-8,y-8,14,1,'#ffffffa1');symbol(x,y,s);
  }
  function monitor(x,y,s,phase) {
    r(x-8,y+22,17,4,wood);r(x-4,y+18,8,6,ink);r(x-3,y+20,5,4,'#98aca5');
    box(x-15,y,30,22,'#8b9992',ink,3);r(x-12,y+2,23,18,'#fff0c7');
    cut(x-11,y+4,20,13,'#163942',1);
    if(s===1){
      r(x-9,y+6,9,2,mint);r(x-7,y+9,12,2,'#ffda80');r(x-7,y+12,6+(phase%3)*2,2,'#74d5cd');
      if(phase%4<2)r(x-1+(phase%3)*2,y+12,2,2,white);
    }else if(s===5||s===6){
      r(x-8,y+6,12,1,'#365260');r(x+4,y+7,2,2,'#395a67');
    }else{
      stamp(x-7,y+5,s===4?['#...#','.#.#.','..#..','.#.#.','#...#']:s===3?['.....','....#','...#.','#.#..','.#...']:s===2?['..#..','..#..','..#..','.....','..#..']:['.....','.#.#.','.....','#...#','.###.'],{'#':palette[s]});
    }
    r(x+5,y+18,3,2,s===5||s===6?'#996d61':'#3b9a76');
  }
  function keyboard(x,y) {
    cut(x,y,30,10,wood);r(x+2,y+1,26,7,'#fff1c8');
    for(let j=0;j<2;j++)for(let i=0;i<6;i++)r(x+4+i*4,y+2+j*3,3,2,'#9d8270');
    r(x+10,y+6,11,1,'#dfc390');
  }
  function coffee(x,y,phase) {
    cut(x-1,y+9,16,5,'#ae7046');
    box(x+8,y+2,9,8,'#e99857',wood,2);
    box(x,y,13,13,'#77d7c4',ink,2);r(x+2,y+2,9,3,'#874730');r(x+2,y+5,3,5,'#daf4cf');
    r(x+6,y-4-phase%3,2,3,white);r(x+4,y-7-phase%3,2,3,white);
  }
  function desktop(x,y,w,h) {
    const l=x-w/2;
    const large=w<120;
    shade(l+1,y+6,w,h+(large?4:0),.34);
    for(const a of [l+4,l+w-14]){
      box(a,y+h-5,10,large?14:10,'#825042',ink,2);r(a+2,y+h,4,large?5:3,'#b67442');
    }
    box(l,y+10,w,h-6,'#9c5238',ink,3);
    r(l+3,y+h-8,w-6,7,'#d67a42');
    const depth=h-11;
    for(let j=0;j<depth;j++){
      const a=(large?6:4)-Math.floor(j/(depth/4))*2;
      const edge=Math.max(0,a);
      r(l+edge,y+j,w-edge*2,1,ink);
      if(j>=2&&j<depth-2){
        r(l+edge+2,y+j,w-edge*2-4,1,j<4?'#ffdc88':'#f1b866');
        r(l+edge+2,y+j,2,1,'#ffda85');
        r(l+w-edge-5,y+j,3,1,'#d78947');
      }
    }
    r(l+4,y+h-16,w-8,2,'#ffdb86');
    for(let i=0;i<6;i++)r(l+7+(i*29%(w-28)),y+6+(i*7%(h-23)),14,1,'#dc9650');
  }
  function chair(x,y) {
    box(x-22,y-2,44,38,'#446877',ink,7);
    cut(x-18,y+1,36,30,'#739099',5);
    r(x-16,y+2,32,3,'#99b7a6');
    box(x-26,y+25,52,12,'#4d686f',ink,3);
  }
  function plate(x,y,name,s,compact) {
    const w=name.length>7?90:compact?84:88;
    box(x-w/2,y,w,21,'#233e43',ink,3);
    r(x-w/2+3,y+2,w-6,1,'#46635a');
    pixelText(name,x,y+4,s===5?'#afbfba':white,2,2,name.length>7?1:2);
    if(name.length<=6&&!compact){
      r(x-w/2+4,y+9,2,3,palette[s]);r(x+w/2-6,y+9,2,3,palette[s]);
    }
  }
  function desk(x,y,i) {
    const entry=people[i],s=model.status[i],phase=tick+i*7+1;
    const agentX=x-(38);
    const top=y-(27);
    chair(agentX,top+4);
    if(!entry){
      desktop(x,y,140,27);
      monitor(x+24,y-12,5,phase);
      plant(x-28,y+9,true);plate(x+20,y+7,'FREE',5,true);return;
    }
    const bob=(s===1&&phase%4===0)||(s===3&&phase%9<2)?-2:0;
    desktop(x,y,140,27);
    if(s===5)c.globalAlpha=.69;
    pet(entry[1],agentX,top+bob,s,phase);
    c.globalAlpha=1;
      monitor(x+28,y-20,s,phase);
      if(s===0)coffee(agentX-15,y+5,phase);else keyboard(agentX-14,y+9);
      if(i%2)bookStack(x+45,y+6);else plant(x+55,y+6);
      plate(x+20,y+7,entry[0],s,true);
      balloon(x-2,y-14,s,phase);
    c.globalAlpha=1;
  }
  function envelope(x,y,u=2){
    stamp(x,y,['.##########.','#wwwwwwwwww#','#rwwwwwwwwr#','#wrwwwwwwrw#','#wwrwwwwrww#','#wwwrrrrwww#','#wwwwwwwwww#','#wwwwwwwwww#','.##########.'],{'#':ink,w:white,r:'#e05d44'},u);
  }
  function postal(){
    const unread=Math.min(99,model.unread||0);
    const bounce=model.peek&&tick%4<2?-3:0;
    const badge=unread>0&&model.capture;
    // Sorting shelves, letter slots and the collection box.
    box(525,51,96,38,'#b37449',wood);
    for (let i=0;i<5;i++)for(let j=0;j<2;j++){
      const x=529+i*18,y=55+j*16;
      r(x,y,16,13,'#644336');r(x+1,y+2,14,11,'#85523e');
      if((i+2*j)%3===0)envelope(x+2,y+3,1);
      else if((i+j)%2===1){r(x+2,y+8,12,5,'#f6db98');r(x+4,y+10,8,2,'#b87a49');}
    }
    shelf(521,86,104);
    plant(619,86);
    box(536,76,18,50,'#7c4036');
    box(521,79,36,37,'#c44238',ink,6);
    r(524,84,5,24,'#fc7950');r(528,81,22,4,'#ff7950');
    box(519,84,40,8,'#ed5740',ink,2);r(528,94,23,5,ink);
    r(531,95,17,1,'#75272b');envelope(534,102,1);
    box(513,110,122,41,'#266969',ink,4);
    r(519,116,110,33,'#438783');r(520,122,108,25,'#276360');
    for(let i=0;i<9;i++) r(522+i*12,123,2,24,'#1e5356');
    r(517,146,114,3,'#16484b');
    box(510,108,128,15,'#bf7140',ink,3);r(513,110,122,6,'#f5b75e');r(515,110,118,2,'#ffe291');
    pet('mail',582,69+bounce,0,tick+3);
    if(badge) {
      envelope(571,96+bounce);
      r(568,103+bounce,6,6,'#ffcf4d');r(592,103+bounce,6,6,'#ffcf4d');
      const y=model.peek?69:63;
      box(599,y,30,25,'#ce3738',ink,6);
      pixelText(unread,614,y+6,'#fffbe5');
    }else if(model.capture)bookStack(573,114);
    if(!model.capture) {box(601,66,22,20,'#c4bcaa');r(606,74,12,4,ink);}
    box(532,124,84,22,'#173e43',ink,3);
    envelope(539,127,2);
    pixelText('POST',588,128,white);
    if(model.capture&&model.badges.some(n=>n>0))box(618,126,12,12,'#fc7355',ink,4);
    if(model.peek){
      box(511,43,124,24,'#fff3c4',ink,5);
      pixelText('NEWS',573,48,ink);
    }
    point('mail',model.peek?'查看最新消息':'收发台，'+unread+' 条未查看通知',509,44,131,128);
  }
  function office() {
    interior();
    const first=model.floor*count;
    for(let j=0;j<count;j++){
      const i=seatOrder[first+j] ?? 11;
        const x=92+(j%3)*159, y=j<3?73:136;
        desk(x,y,i);
        if(people[i])point('pet'+i,people[i][0]+'，'+states[model.status[i]],x-77,y-29,154,62);
    }
    postal();
    wallControls();
  }
  return {
    paint(state,step,date,isNight) {
      model = {capture:true, badges:[], ...state};
      count=6; night=isNight; tick=state.still?9:step;
      now=date; targets=[]; c.imageSmoothingEnabled=false;
      office();
      return targets;
    },
    portrait(i,s=0,phase=2,unit=2){
      pet(i===-1?'mail':people[i][1],10*unit,unit,s,phase,unit);
    }
  };
}
globalThis.OfficeArt={people,seatOrder,states,palette,makePainter};
})();
