// Pixel scenery at panel resolution. Live labels and hands are painted by LVGL.
const {createCanvas} = require('@napi-rs/canvas');
const {writeFileSync} = require('node:fs');
const assert = require('node:assert/strict');
require('../web/art.js');
const screen=createCanvas(640,172), c=screen.getContext('2d');
const ink='#302937', wood='#754033', honey='#ffc66d', pine='#204546', cream='#fff4cf', mint='#89ddbc';
function r(x,y,w,h,color) {
  c.fillStyle=color; c.fillRect(x,y,w,h);
}
function cut(x,y,w,h,col,n=3) {
  r(x+n,y,w-2*n,h,col);r(x,y+n,w,h-2*n,col);
  if(n>2)r(x+2,y+2,w-4,h-4,col);
}
function box(x,y,w,h,col,line=ink) {
  cut(x,y,w,h,line,4);cut(x+2,y+2,w-4,h-4,col,2);
}
function stamp(x,y,rows,colors,u=2) {
  rows.forEach((row,b)=>[...row].forEach((ch,a)=>{if(colors[ch])r(x+a*u,y+b*u,u,u,colors[ch]);}));
}
function plank(x,y,w){
  box(x,y,w,13,'#b4613e',wood);r(x+3,y+2,w-6,5,'#f2aa5b');r(x+6,y+2,w-12,2,'#ffdb89');
  for(let j=0;j<w-40;j+=54)r(x+14+j,y+7,17,1,'#d28650');
}
function pin(x,y,col=honey){
  cut(x+1,y+2,8,8,'#8d5842',2);cut(x,y,8,8,wood,2);r(x+1,y+1,6,5,col);r(x+2,y+1,3,2,cream);
}
function plate(x,y,w,h){
  box(x,y,w,h,'#b87449',wood); r(x+4,y+2,w-8,2,'#ffdc86');
  box(x+4,y+4,w-8,h-8,pine); r(x+8,y+7,w-16,1,'#468074');
}
function paper(x,y,w,h) {
  cut(x+3,y+4,w,h,'#754238',4);box(x,y,w,h,'#dda664',wood);
  cut(x+4,y+3,w-8,h-9,'#ffe7ae',2);
  cut(x+4,y+3,w-8,h-12,'#fff4d5',2);r(x+6,y+4,w-12,2,'#fffde6');
}
function wall(){
  r(0,0,640,172,'#efcd90');
  for(let x=0;x<640;x+=14){r(x,0,2,110,'#e4b878');r(x+2,0,1,110,'#ffe1a3');}
  r(0,98,640,74,'#477666');r(0,98,640,2,'#754033');r(0,100,640,5,'#8fb481');
  for(let j=0;j<640;j+=15)r(j,106,2,66,'#345a53');
  plank(-3,158,646);
}
function header(){
  r(0,0,640,35,'#452f31');r(0,1,640,32,'#935536');r(0,1,640,2,'#ffc681');
  box(4,2,632,30,pine);r(9,5,621,1,'#40786b');r(9,28,621,1,'#163a40');
  for(let j=0;j<7;j++)r(15+Math.abs(3-j)*2,10+j*2,5,2,honey);
  r(34,9,2,16,'#467166');r(587,9,2,16,'#467166');
  for(const x of [250,384]){r(x,8,2,18,'#457468');r(x+4,8,1,18,'#35665f');}
}
function leaf(x,y,f=false,dark=false) {
  const rows=['....###','..##aa#','.##abb#','#aabcc#','#abcc#.','#bcc#..','#cc#...','###....'];
  stamp(x,y,f?rows.map(a=>[...a].reverse().join('')):rows,
    dark?{'#':'#151e35',a:'#48988c',b:'#245a61',c:'#193546'}:{'#':'#234839',a:'#b2dc5d',b:'#66ab52',c:'#328358'});
}
function plant(x,y,dark=false){
  cut(x-15,y-4,30,5,dark?'#11162e':wood);
  box(x-10,y-19,20,19,dark?'#843f47':'#c6553a');
  r(x-7,y-15,10,12,dark?'#ba6554':'#fa9058');r(x-6,y-14,3,9,dark?'#ed9e69':honey);
  box(x-13,y-21,26,9,dark?'#da865e':'#ffba64');
  r(x-2,y-45,4,25,dark?'#286469':'#38633f');
  for(const [a,b,f] of [[-14,-44,1],[-2,-51,0],[-20,-34,1],[3,-39,0],[-11,-31,1],[-1,-30,0]])leaf(x+a,y+b,f,dark);
}
function books(x,y){
  for(const [i,co] of ['#ba5747','#468c80','#e59b42'].entries()){
    const a=x+(i%2)*4,b=y-8*(i+1);
    r(a,b,30,9,ink);r(a+2,b+2,26,5,co);r(a+6,b+3,21,3,cream);
  }
}
function windowSeat(x,w,y=43) {
  box(x-3,y-3,w+6,66,'#a36640',wood);
  r(x,y,w,58,'#73c9df');r(x,y+16,w,37,'#ace7e0');r(x,y+32,w,26,'#fff0bc');
  for(const [a,b] of [[x+5,y+18],[x+w-37,y+12]]){
    r(a,b,30,4,cream);r(a+7,b-4,16,5,cream);r(a+10,b-7,10,3,cream);
  }
  for(let a=x;a<x+w-7;a+=7){
    let b=y+29+a%11;
    cut(a,b,9,15,'#a3cc75');r(a,b+4,9,12,'#75b782');r(a+2,b+8,6,y+58-b-8,'#3d8971');
  }
  for(let a of [x+3,x+Math.floor(w/2)-3,x+w-8]){r(a,y,6,58,wood);r(a+1,y,3,58,honey);}
  r(x,y+18,w,4,wood);r(x,y+18,w,2,honey);plank(x-6,y+52,w+12);
}
function letter(x,y,u=2) {
  stamp(x,y,['.##########.','#wwwwwwwwww#','#rwwwwwwwwr#','#wrwwwwwwrw#','#wwrwwwwrww#','#wwwrrrrwww#','#wwwwwwwwww#','#wwwwwwwwww#','.##########.'],{'#':ink,w:cream,r:'#d6553b'},u);
}
function postman(x,y,unit,s=0){
  c.save();c.translate(x-10*unit,y);OfficeArt.makePainter(c).portrait(-1,s,4,unit);c.restore();
}
function workplace(){
  wall();header();windowSeat(16,152);
  plank(2,132,179);plant(23,134);books(138,134);
  plate(33,139,113,30);
  paper(184,42,443,119);
  r(200,84,293,2,'#e6bd81');r(200,118,293,1,'#eed39f');
  r(497,53,2,94,'#eacb95');pin(197,50,'#f17850');pin(605,50,'#f17850');
}
function postOffice(){
  wall();header();
  box(10,43,126,69,'#bc7b4e',wood);
  for(let i=0;i<5;i++)for(let j=0;j<3;j++){
    const x=14+i*24,y=47+j*20;
    r(x,y,22,18,'#604138');r(x+2,y+3,18,15,'#87553d');
    if((i+j)%2===0)letter(x+5,y+6,1);
    else {r(x+3,y+12,16,6,'#db9d5e');r(x+5,y+14,9,2,'#fff0b4');}
  }
  plank(8,103,130);postman(72,47,4);box(6,119,136,44,'#30706b');plank(1,116,145);
  letter(55,102,3);r(52,111,7,10,honey);r(87,111,7,10,honey);
  plate(13,129,120,34);paper(149,42,479,119);
}
function letterPage(){
  wall();header();paper(9,41,620,119);
  for(let y=53;y<146;y+=13){r(18,y,4,8,y%2?'#c95a44':'#568e90');}
  r(34,77,570,1,'#eac790');letter(579,53);
}
function apps(){
  wall();header();
  for(let j=0;j<6;j++){
    let x=14+103*j;
    paper(x,46,94,82);pin(x+6,52,'#de7757');pin(x+80,52,'#de7757');
    cut(x+11,93,72,25,pine);
  }
  plank(4,126,632);plate(135,137,370,33);
}
function preferences(){
  wall();header();
  for(let x of [13,327]){
    paper(x,44,299,114);pin(x+10,51);pin(x+280,51);
    r(x+18,98,264,2,'#e8c591');
  }
}
function voice(){
  wall();header();
  for(let x of [7,232]){
    plate(x,40,219,125);windowSeat(x+14,85,54);
    plank(x+7,135,105);r(x+111,54,2,93,'#38665f');
  }
  plate(457,40,177,125);
}
function reply(){
  wall();windowSeat(14,93,14);plank(4,121,113);plate(4,132,114,32);
  plate(119,2,516,166);letter(593,10,1);
}

function landscape(dark){
  const bands=dark?['#111b34','#1b2d4d','#29466a','#415b81','#805779']:['#64bbdc','#7dd3ea','#a0e6eb','#c6efe4','#fff3ba'];
  r(0,0,640,172,bands[0]);[48,63,78,88].forEach((y,j)=>r(0,y,640,120,bands[j+1]));
  if(dark){
    for(let i=0;i<58;i++){
      const x=(15+211*i)%640,y=(77+17*i)%77;
      r(x,y,2,2,i%2?'#7e98bb':'#d6f0e4');
      if(i%6===0){r(x-2,y,6,2,cream);r(x,y-2,2,6,cream);}
    }
    stamp(31,20,['....####....','...####.....','..####......','.####.......','.####.......','.####.......','.#####.....#','..#####...##','..##########','...########.','.....####...'],{'#':'#ffdd96'},3);
  }else{
    cut(37,49,25,25,'#ffbf5a',5);cut(39,51,21,21,'#fff49a',4);
    for(const x of [13,552]){
      r(x,74,52,6,'#fff9d9');r(x+9,69,28,6,cream);r(x+14,66,17,5,cream);
    }
    for(const [x,y] of [[600,54],[586,62],[72,55]])stamp(x,y,['##..##','..##..'],{'#':'#397a7b'});
  }
  for(let j=0;j<41;j++){
    const x=j*16,y=81+(j*37%23);
    r(x,y,15,71,dark?'#2a3859':'#78acac');
    r(x+2,y-3,8,4,dark?'#2a3859':'#78acac');
  }
  for(let j=0;j<27;j++){
    const x=j*25,y=92+((j*7)%17);
    r(x,y,23,59,dark?'#192c46':'#568a91');
    r(x+5,y-5,12,5,dark?'#192c46':'#568a91');
    for(let h=0;h<5;h++)for(let k=0;k<3;k++)r(x+4+k*6,y+5+h*7,3,4,
        (h*k+j*2+h)%4===0?(dark?'#ffbe70':cream):(dark?'#2e4865':'#7bb7b5'));
  }
  r(0,132,640,40,dark?'#111f31':'#43745c');
  plank(-3,139,646);r(0,150,640,22,dark?'#362837':'#814333');
  r(0,155,640,2,dark?'#52333a':'#ae6340');
  for(let x=0;x<640;x+=31)r(x,157,2,15,dark?'#251f30':'#653d32');
  plant(33,141,dark);books(53,141);
  postman(586,80,3,dark?5:0);letter(573,121);
  if(dark){
    const z=['####','..#.','.#..','####'];
    stamp(601,79,z,{'#':mint},2);stamp(610,65,z,{'#':mint},3);
    box(550,6,84,30,'#152e3e','#324c5a');
  }else header();
  plate(227,139,186,32);
  for(const x of [238,393])pin(x,151);
  const top=dark?7:37,bottom=144;
  cut(94,top+3,452,bottom-top+2,dark?'#19192d':'#512d33',6);
  box(94,top,452,bottom-top,dark?'#985743':'#b96840',wood);
  r(99,top+2,442,3,dark?'#e8a459':'#ffdb8e');
  box(100,top+6,440,bottom-top-12,dark?'#11252e':'#16393b');
  const t=top+11,h=bottom-t-11;
  for(const x of [109,208,340,439]){
    box(x,t,92,h,dark?'#1b3a46':'#275752','#0a1b27');
    r(x+4,t+2,84,2,dark?'#3a6270':'#589479');
    r(x+2,t+Math.floor(h/2),88,Math.floor(h/2)-3,dark?'#142e38':'#204745');
    for(const a of [x-2,x+88]){
      box(a,t+Math.floor(h/2)-6,6,13,'#d09856','#111c2b');r(a+2,t+Math.floor(h/2)-3,2,2,cream);
    }
  }
  for(let y of [t+Math.floor(h/2)-16,t+Math.floor(h/2)+16]){
    cut(314,y-4,12,12,'#aa623d',2);cut(314,y-6,12,12,'#ffca62',2);r(317,y-4,5,2,'#fff4c0');
  }
}
// A run occupies one 16-bit word: high byte is length, low byte is the palette index.
const headerLines=['// Generated by npm run art.','#pragma once','#include <stdint.h>','namespace OfficeScene {'];
let bytes=0;
for(const [name,paint] of Object.entries({workplace,postOffice,letterPage,apps,preferences,voice,reply,
  day:()=>landscape(false),night:()=>landscape(true)})){
  c.clearRect(0,0,640,172);paint();
  const pixels=c.getImageData(0,0,640,172).data;
  const palette=new Map(), words=[];
  for(let i=0;i<pixels.length;i+=4){
    assert.equal(pixels[i+3],255);
    const col=((pixels[i]>>3)<<11)|((pixels[i+1]>>2)<<5)|(pixels[i+2]>>3);
    if(!palette.has(col))palette.set(col,palette.size);
    const index=palette.get(col),prev=words.length-1;
    if(prev>=0 && (words[prev]&255)===index && words[prev]<0xff00)words[prev]+=256;
    else words.push(256+index);
  }
  assert(palette.size<=256 && words.reduce((a,v)=>a+(v>>8),0)===640*172);
  const data=[palette.size,...palette.keys(),...words,0];
  bytes+=2*data.length;
  headerLines.push('constexpr uint16_t '+name+'[] = {');
  for(let j=0;j<data.length;j+=24)headerLines.push(data.slice(j,j+24).map(v=>'0x'+v.toString(16)).join(',')+',');
  headerLines.push('};');
}
headerLines.push('}');
writeFileSync('firmware/PetStation/office_scenes.h',headerLines.join('\n')+'\n');
console.log('Interior assets:',bytes,'bytes');
// Documentation uses the same painter and fixed sample data, never a live session.
const preview=createCanvas(1280,688), ctx=preview.getContext('2d');
ctx.imageSmoothingEnabled=false;
for(let floor=0;floor<2;floor++){
  OfficeArt.makePainter(c).paint({status:[1,2,0,3,1,0,0,1,0,5,5],connected:true,unread:3,floor},3,
    new Date(2026,11,22,floor?20:10,28),!!floor);
  ctx.drawImage(screen,0,floor*344,1280,344);
}
writeFileSync('docs/office-preview.png',preview.toBuffer('image/png'));
