const assert=require('node:assert/strict');
const {createCanvas}=require('@napi-rs/canvas');
require('../web/art.js');
const c=createCanvas(640,172), art=OfficeArt.makePainter(c.getContext('2d'));
const order=OfficeArt.people.map(p=>p[2]);
assert.deepEqual(order,'codex claude agy mini hermes-fc hermes-wsl workbuddy gemini kimi qwen doubao'.split(' '));
assert.deepEqual(OfficeArt.people[5],['pupu','pupu','hermes-wsl','pupu']);
assert.equal(OfficeArt.people[4][3],'Hermes · 服务器');
const faces=new Set();
for(let i=0;i<11;i++){
  const img=createCanvas(60,66);
  OfficeArt.makePainter(img.getContext('2d')).portrait(i,0,3,3);
  faces.add(img.toDataURL());
}
assert.equal(faces.size,11);
for(let floor of [0,1])for(let state=0;state<8;state++)for(let dark of [true,false]){
  const targets=art.paint({floor,status:order.map(()=>state),unread:7},3,new Date(),dark);
  assert.equal(targets.filter(t=>t.id.startsWith('pet')).length,6-floor);
  for(const t of targets)assert(t.x>=0&&t.y>=0&&t.x+t.w<=640&&t.y+t.h<=172);
}
console.log('OK: 11 unique portraits, 2 floors, 8 states, day and night.');
