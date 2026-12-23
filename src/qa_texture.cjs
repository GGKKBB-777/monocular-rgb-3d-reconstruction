const pw=require('playwright'),fs=require('fs'),crypto=require('crypto'),path=require('path'),{pathToFileURL}=require('url');
const before=process.argv.includes('--before'),sha=s=>crypto.createHash('sha256').update(s).digest('hex');
(async()=>{
 const b=await pw.chromium.launch({channel:'chrome',headless:true,args:['--enable-unsafe-swiftshader']});
 try{
  const page=await b.newPage({viewport:{width:1440,height:980}}),errors=[],out={},truth={};
  page.on('pageerror',e=>errors.push(String(e)));page.on('console',m=>{if(m.type()==='error')errors.push(m.text())});
  await page.goto(pathToFileURL(path.resolve('index.html')).href);
  for(let i=0;i<17;i++){
   await page.selectOption('#choose',{index:i});await page.waitForFunction(()=>!!data);
   const r=await page.evaluate(()=>{
    const check={};
    for(let j of [1,0,2,3,4]){
     $('view').selectedIndex=j;render();
     check['right'+j]=$('right').toDataURL();
     if(j===1)check.fail=$('left').toDataURL();
     for(const id of ['left','right']) if($(id).getContext('webgl2').getError())throw Error('GL error '+id);
    }
    $('view').selectedIndex=0;render();
    return {key:row.case,check,left:$('left').toDataURL(),samples:data.fail.p.length/3,faces:data.truth.g?.length/3||0}
   });
   for(const [key,url] of Object.entries(r.check))out[r.key+'/'+key]=sha(url);
   if(r.samples!==50000||(!before&&!r.faces))throw Error(r.key);
   truth[r.key]={hash:sha(r.left),faces:r.faces};
   if(!before&&[0,6,8,13].includes(i)){
    await page.locator('.pair').screenshot({path:'texture_'+r.key+'.png'});
    if(i===0){
     await page.click('#front');await page.locator('#left').hover();await page.mouse.wheel(0,-1140);
     await page.waitForFunction(()=>zoom>3);
     await page.locator('.pair').screenshot({path:'texture_zoom.png'});
     await page.click('#reset');
    }
   }
  }
  if(errors.length)throw Error(errors.join('\n'));
  if(before)fs.writeFileSync('viewer_pixels_before.json',JSON.stringify({out,truth}));
  else{
   const prev=JSON.parse(fs.readFileSync('viewer_pixels_before.json'));
   const failed=Object.keys(out).filter(k=>prev.out[k]!==out[k]);
   if(failed.length)throw Error('Pixel changes '+failed.join(', '));
   for(let k in truth)if(truth[k].hash!==prev.truth[k].hash)throw Error('Left view changed '+k);
   console.log('Matched',Object.keys(out).length,'canvases. Textured triangles:',Object.fromEntries(Object.entries(truth).map(([k,v])=>[k,v.faces])));
  }
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
