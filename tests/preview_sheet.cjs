// Convert the test display's native RGB565 buffers to a lossless preview.
const fs=require('node:fs'),path=require('node:path');
const {createCanvas}=require('@napi-rs/canvas');
const [folder,output,...screens]=process.argv.slice(2);
const list=screens.length?screens:['night','day','pupu','kimi','mac','board','detail','apps','prefs','voice','reply','floor2'];
const columns=list.length<=5?1:2;
const sheet=createCanvas(columns*650-10,Math.ceil(list.length/columns)*182-10);
const pen=sheet.getContext('2d');
pen.fillStyle='#302937';
pen.fillRect(0,0,sheet.width,sheet.height);
for(const [index,name] of list.entries()) {
  const pixels=fs.readFileSync(path.join(folder,name+'.rgb'));
  if(pixels.length!==640*172*2)throw Error(name);
  const frame=pen.createImageData(640,172);
  for(let p=0;p<640*172;p++){
    const n=pixels.readUInt16LE(p*2);
    frame.data.set([(n>>11)*255/31,((n>>5)&63)*255/63,(n&31)*255/31,255],4*p);
  }
  pen.putImageData(frame,650*(index%columns),182*Math.floor(index/columns));
}
fs.writeFileSync(output,sheet.toBuffer('image/png'));
