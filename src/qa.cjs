const pw=require('playwright'),{pathToFileURL}=require('url'),path=require('path');
(async()=>{
const b=await pw.chromium.launch({channel:'chrome',headless:true,args:['--enable-unsafe-swiftshader']});
try{
const page=await b.newPage({viewport:{width:1440,height:980}});
const errors=[];page.on('pageerror',e=>errors.push(String(e)));page.on('console',m=>{if(m.type()==='error')errors.push(m.text())});
await page.goto(pathToFileURL(path.resolve('index.html')).href);
await page.waitForFunction(()=>!!data);
await page.screenshot({path:'preview.png'});
if(await page.locator('#chart polyline').getAttribute('points').then(t=>parseFloat(t.split(',')[1])>55))throw Error('chart scale');
await page.selectOption('#view',{index:1});await page.locator('.pair').screenshot({path:'errors.png'});
for(let i=0;i<17;i++){
 await page.selectOption('#choose',{index:i});await page.waitForFunction(()=>!!data);
 await page.selectOption('#view',{index:i%5});await page.locator('#frame').fill(String(47-i));
 await page.waitForFunction(()=>document.querySelector('#raw').naturalWidth===384&&document.querySelector('#depth').naturalWidth===384);
 console.log(i,await page.evaluate(()=>[row.case,data.modes[0].g.length/3,document.querySelector('#msg').innerText]));
 if(i===6||i===10||i===14){await page.selectOption('#view',{index:0});await page.locator('.pair').screenshot({path:'view'+i+'.png'})}
}
await page.click('#top');await page.click('#rig');await page.click('#reset');
await page.mouse.move(370,360);await page.mouse.down();await page.mouse.move(530,370);await page.mouse.up();await page.mouse.wheel(0,150);
if(errors.length)throw Error(JSON.stringify(errors));
}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
