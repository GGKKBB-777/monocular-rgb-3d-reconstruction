'use strict';
const $=id=>document.getElementById(id), pct=x=>x==null?'—':(100*x).toFixed(2)+'%',fmt=(x,n=3)=>x==null?'—':x.toFixed(n);
const dec=(s,T=Uint8Array)=>{let b=atob(s),a=new Uint8Array(b.length);for(let i=0;i<b.length;i++)a[i]=b.charCodeAt(i);return new T(a.buffer)};
let data,row,az=.54,el=.31,zoom=1,dx=0,dy=0;
// Separate WebGL program and buffers for the original textured simulation.
// Keep the evaluation samples and all A rendering on the existing program.
function truthRenderer(gl){
 const program=gl.createProgram(),vao=gl.createVertexArray();
 function attach(type,src){
  const s=gl.createShader(type);gl.shaderSource(s,src);gl.compileShader(s);
  if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));
  gl.attachShader(program,s);gl.deleteShader(s)
 }
 attach(gl.VERTEX_SHADER,`#version 300 es
 layout(location=0) in vec3 position;
 uniform mat3 rot;
 uniform vec2 scale,pan;
 out vec3 world;
 void main(){
   world=position;
   vec3 u=rot*world;
   gl_Position=vec4(u.xy*scale+pan,-u.z/1000.,1.);
 }`);
 attach(gl.FRAGMENT_SHADER,`#version 300 es
 precision highp float;
 in vec3 world;
 uniform vec3 origin,eye;
 uniform float objectScale;
 uniform int kind,material;
 uniform highp sampler2D pattern;
 out vec4 frag;
 void main(){
   // The simulator assigns a single face normal to every triangle.
   vec3 n=normalize(cross(dFdx(world),dFdy(world)));
   if(!gl_FrontFacing)n=-n;
   vec3 p=(world-origin)/objectScale;
   vec3 a=abs(n);
   vec2 uv;
   if(kind==1){
     bool side=a.x>=max(a.y,a.z);
     bool cap=a.z>max(a.x,a.y);
     uv=vec2(side?-p.y/64.:p.x/86.,cap?-p.y/74.:-p.z/124.)+.5;
   }else if(a.z>.84){
     uv=vec2(p.x,-p.y)/80.+.5;
   }else{
     uv=vec2(atan(p.x,-p.y)/3.14159265359,-p.z/130.)+.5;
   }
   // Remove whole repeats from derivatives at the azimuth seam.
   vec2 du=dFdx(uv),dv=dFdy(uv);
   vec3 col=textureGrad(pattern,uv,du-round(du),dv-round(dv)).rgb*255.;
   if(kind==2){
     col=vec3(182.,43.,31.)+sin(1.6*p.x+.09*p.z)*vec3(14.,6.,3.)+.23*(col-110.);
     col.g+=clamp(p.z,0.,45.)*1.4;
   }
   if((kind==3&&p.z>57.)||(kind==4&&p.z>50.))col=vec3(199.,199.,190.)+.32*(col-120.);
   if(material==1)col=vec3(99.,158.,141.)+.055*(col-100.);
   if(material==2)col=vec3(99.,158.,141.);
   vec3 light=normalize(vec3(-.4,-.65,.78));
   col*=.78+.22*max(0.,dot(n,light));
   if(material>=3){
     vec3 view=normalize(eye-world);
     float glint=pow(max(0.,dot(normalize(view+light),n)),24.);
     float streak=(reflect(-view,n).x-.22)/.21;
     if(material==4){
       float fresnel=pow(1.-clamp(dot(view,n),0.,1.),3.);
       col=vec3(12.,18.,28.)*.85+.15*col+fresnel*115.;
     }
     col+=glint*160.+exp(-streak*streak)*94.;
   }
   frag=vec4(clamp(col/255.,0.,1.),1.);
 }`);
 gl.linkProgram(program);
 if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
 const pos=gl.createBuffer(),faces=gl.createBuffer(),texture=gl.createTexture();
 const loc=k=>gl.getUniformLocation(program,k);
 gl.bindVertexArray(vao);
 gl.bindBuffer(gl.ARRAY_BUFFER,pos);gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,3,gl.FLOAT,false,0,0);
 gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,faces);gl.bindVertexArray(null);
 gl.bindTexture(gl.TEXTURE_2D,texture);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
 const ext=gl.getExtension('EXT_texture_filter_anisotropic');
 if(ext)gl.texParameterf(gl.TEXTURE_2D,ext.TEXTURE_MAX_ANISOTROPY_EXT,Math.min(8,gl.getParameter(ext.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));
 let loaded;
 return (obj,rotation,sx,sy)=>{
  const back=gl.getParameter(gl.CURRENT_PROGRAM);
  gl.useProgram(program);gl.bindVertexArray(vao);
  if(loaded!==obj){
   gl.bindBuffer(gl.ARRAY_BUFFER,pos);gl.bufferData(gl.ARRAY_BUFFER,obj.p,gl.STATIC_DRAW);
   gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,obj.g,gl.STATIC_DRAW);
   gl.bindTexture(gl.TEXTURE_2D,texture);
   gl.texImage2D(gl.TEXTURE_2D,0,gl.RGB8,obj.w,obj.h,0,gl.RGB,gl.UNSIGNED_BYTE,obj.pixels);
   gl.generateMipmap(gl.TEXTURE_2D);
   gl.uniform1i(loc('pattern'),0);
   gl.uniform3fv(loc('origin'),obj.offset);gl.uniform1f(loc('objectScale'),obj.scale);
   gl.uniform1i(loc('kind'),({box:1,cube:1,milk:1,apple:2,bottle:3,can:4})[obj.kind]||0);
   gl.uniform1i(loc('material'),({weak:1,plain:2,gloss:3,glass:4})[obj.material]||0);
   loaded=obj
  }
  gl.uniformMatrix3fv(loc('rot'),false,rotation);
  gl.uniform2f(loc('scale'),sx,sy);gl.uniform2f(loc('pan'),dx,dy);
  gl.uniform3f(loc('eye'),520*rotation[2],520*rotation[5],520*rotation[8]);
  gl.drawElements(gl.TRIANGLES,obj.g.length,gl.UNSIGNED_INT,0);
  gl.bindVertexArray(null);gl.useProgram(back)
 }
}
function window3d(canvas){
 const gl=canvas.getContext('webgl2',{antialias:true,preserveDrawingBuffer:true});
 if(!gl){$('msg').textContent='当前浏览器未启用 WebGL 2。可使用下方原片、深度图与 PLY 文件。';return ()=>{}}
 const pg=gl.createProgram();
 function shader(type,src){
  const s=gl.createShader(type);gl.shaderSource(s,src);gl.compileShader(s);
  if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));
  gl.attachShader(pg,s)
 }
 shader(gl.VERTEX_SHADER,'#version 300 es\nin vec3 p;in vec3 c;uniform mat3 rot;uniform vec2 scale;uniform vec2 pan;uniform float radius;out vec3 color;void main(){vec3 u=rot*p;gl_Position=vec4(u.xy*scale+pan,-u.z/1000.,1.);gl_PointSize=radius;color=c;}');
 shader(gl.FRAGMENT_SHADER,'#version 300 es\nprecision highp float;in vec3 color;out vec4 frag;void main(){frag=vec4(color,1.);}');
 gl.linkProgram(pg);if(!gl.getProgramParameter(pg,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(pg));
 gl.useProgram(pg);gl.enable(gl.DEPTH_TEST);gl.clearColor(.063,.118,.173,1);
 const loc=n=>gl.getUniformLocation(pg,n);
 function attr(n,type,normalized){
  const a=gl.getAttribLocation(pg,n),b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.enableVertexAttribArray(a);
  gl.vertexAttribPointer(a,3,type,normalized,0,0);return b
 }
 const pos=attr('p',gl.FLOAT,false),col=attr('c',gl.UNSIGNED_BYTE,true),ind=gl.createBuffer();
 const drawTruth=canvas.id==='left'?truthRenderer(gl):null;
 let last=null;
 function stream(b,a,target=gl.ARRAY_BUFFER){gl.bindBuffer(target,b);gl.bufferData(target,a,gl.STATIC_DRAW)}
 function draw(obj){
  if(last!==obj){stream(pos,obj.p);stream(col,obj.c);if(obj.g)stream(ind,obj.g,gl.ELEMENT_ARRAY_BUFFER);last=obj}
  gl.uniform1f(loc('radius'),obj.r||1);
  if(obj.g)gl.drawElements(gl.TRIANGLES,obj.g.length,gl.UNSIGNED_INT,0);
  else gl.drawArrays(obj.line?gl.LINES:gl.POINTS,0,obj.p.length/3)
 }
 canvas.oncontextmenu=e=>e.preventDefault();
 canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);canvas.style.cursor='grabbing'};
 canvas.onpointerup=()=>canvas.style.cursor='';
 canvas.onpointermove=e=>{
  if(!canvas.hasPointerCapture(e.pointerId)||!e.buttons)return;
  if(e.buttons===2||e.shiftKey){dx+=2*e.movementX/canvas.clientWidth;dy-=2*e.movementY/canvas.clientHeight}
  else{az-=e.movementX*.009;el=Math.max(-1.571,Math.min(1.571,el+e.movementY*.009))}
  render()
 };
 canvas.onwheel=e=>{e.preventDefault();zoom=Math.min(8,Math.max(.2,zoom*Math.exp(-e.deltaY*.001)));render()};
 return (obj,rig)=>{
  let ratio=Math.min(2,window.devicePixelRatio||1),w=Math.round(canvas.clientWidth*ratio),h=Math.round(canvas.clientHeight*ratio);
  if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
  gl.viewport(0,0,w,h);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
  const co=Math.cos(az),si=Math.sin(az),up=Math.sin(el),flat=Math.cos(el);
  const rotation=[co,-si*up,si*flat,si,co*up,-co*flat,0,flat,up];
  gl.uniformMatrix3fv(loc('rot'),false,rotation);
  let k=zoom*Math.min(w,h)/(rig?585:101);gl.uniform2f(loc('scale'),k/w,k/h);gl.uniform2f(loc('pan'),dx,dy);
  if(obj.pixels)drawTruth(obj,rotation,k/w,k/h);
  else{obj.r=Math.max(1.4,k*obj.size/2);draw(obj)}
  if(rig)draw(rig)
 }
}
const A=window3d($('left')),B=window3d($('right'));
function trajectory(){
 const p=[],c=[],active=+$('frame').value;
 function line(a,b,col){p.push(...a,...b);c.push(...col,...col)}
 cameras.forEach((m,i)=>{
  const a=m.C_mm,t=m.R[2],b=cameras[i%16===15?i-15:i+1].C_mm;
  line(a,b,[83,149,179]);line(a,a.map((x,j)=>x+t[j]*(i===active?510:39)),i===active?[255,193,50]:[124,239,198]);
  const end=a.map((x,j)=>x+t[j]*36);
  for(let sign of [-1,1])line(a,end.map((x,j)=>x+sign*10*m.R[0][j]),[101,195,198])
 });
 return {p:new Float32Array(p),c:new Uint8Array(c),line:true}
}
function render(){
 if(!data)return;
 let i=$('view').selectedIndex,rig=$('rig').checked?trajectory():null;
 A(i===1?data.fail:data.truth,rig);B(data.modes[i],rig);
 $('lt').textContent=i===1?'真值 · 覆盖判定':'真值 · 原始仿真模型';
 $('rt').textContent='方案 A · '+$('view').value;
 $('notice').textContent=row.recall<.02?'仅有少量边缘碎片':'';
 $('legend').innerHTML=i===1?'左窗 · 50,000 个采样点　<span style="color:#008b79">■ 已恢复</span>　<span style="color:#db4336">■ 匹配缺失</span>　■ 灰色未见　<span style="color:#c98c00">■ 视差不足</span>　　 右窗　0 <span class="scale"></span> ≥ 1 mm，按顶点着色':'左窗为原始网格和仿真纹理，右窗为方案 A 的实际输出。两窗使用相同坐标和比例。';
}
function display(key,d){
 if(row.case!==key)return;
 const p=dec(d.p,Float32Array),x=dec(d.x,Float32Array),g=dec(d.g,Uint32Array),c=dec(d.c),state=dec(d.state);
 const cloud=dec(d.cloud,Float32Array),colors=dec(d.colors),norm=dec(d.norm,Float32Array),ve=dec(d.ve,Float32Array);
 const states=new Uint8Array(p.length),heat=new Uint8Array(c.length),shade=new Uint8Array(c.length);
 const palette=[[42,192,168],[255,78,66],[249,192,70],[150,156,169]];
 for(let i=0;i<state.length;i++)states.set(palette[state[i]],3*i);
 for(let i=0;i<ve.length;i++){
  const u=Math.min(1,ve[i])*2;
  const l=.48+.51*Math.max(0,-.36*norm[3*i]-.60*norm[3*i+1]+.71*norm[3*i+2]);
  shade.set([198*l,224*l,241*l],3*i);
  heat.set(u<1?[41+200*u,207+4*u,182-85*u]:[241+7*(u-1),211-125*(u-1),97-25*(u-1)],3*i);
 }
 const t=d.truth;
 const truth={...t,p:dec(t.p,Float32Array),g:dec(t.g,Uint32Array),pixels:dec(t.pixels)};
 data={truth,fail:{p,c:states,size:2.85},
  modes:[{p:x,c,g,size:1},{p:x,c:heat,g,size:1},{p:x,c:shade,g,size:1},{p:cloud,c:colors,size:1.05},
  {p:cloud.filter((_,j)=>j%48<3),c:colors.filter((_,j)=>j%48<3),size:1.75}]};
 $('choose').disabled=false;render()
}
function root(){return (row.case.startsWith('gain_')?'tests/':'results/')+row.case}
function input(){return row.case.startsWith('gain_')?root()+'/inputs':'inputs/'+row.case}
function frame(){
 const id=+$('frame').value,m=cameras[id];
 $('rawFile').href=$('raw').src=input()+'/'+m.file;
 $('depthFile').href=$('depth').src=root()+'/views/'+m.file;
 $('frameLabel').textContent='帧 '+String(id).padStart(2,'0')+' / 47';
 $('pose').textContent='方位 '+m.azimuth_deg+'°　仰角 '+m.elevation_deg+'°　半径 520 mm';
 if($('rig').checked)render()
}
function select(i){
 row=results[i];data=null;$('choose').selectedIndex=i;$('choose').disabled=true;
 const r=row;
 $('msg').textContent=r.case.startsWith('gain_')?'补充诊断 · 右窗及下方原片使用局部增强 RGB，匹配阈值不变。颜色误差包含增强引起的变化。':'';
 Array.from(document.querySelectorAll('tbody tr')).forEach((el,j)=>el.classList.toggle('sel',i===j));
 $('stats').innerHTML=[['完整率 · 1 mm',pct(r.recall)],['表面准确率',pct(r.precision)],['平均误差 · mm',fmt(r.mae_mm)],['P95 · mm',fmt(r.p95_mm)],['颜色 MAE · 255',fmt(r.rgb_mae,1)]].map(([a,b])=>'<div><small>'+a+'</small><b>'+b+'</b></div>').join('');
 let svg='',line='';
 for(let y of [0,25,50,75,100])svg+='<path stroke="#dfe6e9" d="M38 '+(151-y*1.26)+'H418"/><text x="1" y="'+(155-y*1.26)+'">'+y+'</text>';
 r.curve.forEach((o,i)=>{let x=42+i*74,y=151-o.recall*126;line+=x+','+y+' ';svg+='<circle cx="'+x+'" cy="'+y+'" r="4" fill="#12827a"/><text text-anchor="middle" x="'+x+'" y="173">'+o.mm+'</text><text text-anchor="middle" x="'+x+'" y="'+(y-10)+'">'+(o.recall*100).toFixed(1)+'</text>'});
 $('chart').innerHTML='<g fill="#526d76" font-size="12">'+svg+'<polyline fill="none" stroke="#12827a" stroke-width="2" points="'+line+'"/></g>';
 const vec=a=>a?a.map(v=>v.toFixed(2)).join(' × '):'—';
 $('details').innerHTML='真值尺寸　'+vec(r.true_size)+' mm<br>网格包围盒　'+vec(r.size)+' mm<br>中心偏差　'+fmt(r.center_mm)+' mm　 ·　双向 Chamfer　'+fmt(r.chamfer_mm)+' mm<br>可观测区域恢复率　'+pct(r.recovered_observable)+'　 ·　法向一致性　'+fmt(r.normal_abs_cos)+'<br>网格三角面　'+r.faces.toLocaleString()+'　 ·　重建耗时　'+fmt(r.seconds,2)+' s';
 $('links').innerHTML=[['surface.ply','网格 PLY'],['points.ply','点云 PLY'],['metrics.json','实验指标']].map(([path,t])=>'<a href="'+root()+'/'+path+'" download>'+t+'</a>').join('')+'<a href="'+input()+'/cameras.json">相机参数</a>';
 frame();let s=document.createElement('script');s.src='web/'+r.case+'.js?v=texture1';
 s.onload=()=>s.remove();s.onerror=()=>{$('msg').textContent='模型读取失败，请保持 web 目录与本页相邻。';$('choose').disabled=false};
 document.body.appendChild(s)
}
results.forEach((r,i)=>{
 $('choose').add(new Option(String(i+1).padStart(2,'0')+'　'+r.label,r.case));
 const tr=document.querySelector(i<14?'tbody':'#diag tbody').insertRow();
 [r.label,pct(r.recall),pct(r.observable),pct(r.precision),fmt(r.f1),fmt(r.mae_mm),fmt(r.p95_mm),fmt(r.center_mm),fmt(r.rgb_mae,1),fmt(r.seconds,2)].forEach(t=>tr.insertCell().textContent=t);
 tr.style.setProperty('--pc',100*r.recall+'%');tr.onclick=()=>{select(i);window.scrollTo(0,0)}
});
$('choose').onchange=e=>select(e.target.selectedIndex);$('frame').oninput=frame;
$('view').onchange=$('rig').onchange=render;
function pose(a,b){az=a;el=b;dx=dy=0;zoom=1;render()}
$('reset').onclick=()=>{$('rig').checked=false;pose(.54,.31)};$('front').onclick=()=>pose(0,0);$('top').onclick=()=>pose(0,Math.PI/2);
window.addEventListener('resize',render);select(0);
