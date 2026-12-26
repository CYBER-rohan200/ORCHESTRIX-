export async function launch(){
const canvas=document.querySelector('#universe'), reduced=matchMedia('(prefers-reduced-motion: reduce)');
const small=()=>innerWidth<=700, low=small()||navigator.hardwareConcurrency<=4;
const gl=!reduced.matches && canvas.getContext('webgl2',{alpha:true,antialias:false});
let T,renderer,camera,scene,cloud,line,ctx;
if(gl){
 T=await import('./three.module.min.js');
 renderer=new T.WebGLRenderer({canvas,context:gl,alpha:true});
 scene=new T.Scene();camera=new T.PerspectiveCamera(45,1,.1,100);
}else ctx=canvas.getContext('2d');
const n=gl?(low?3200:9400):1600, tau=Math.PI*2;
const pos=new Float32Array(n*3),color=new Float32Array(n*3),size=new Float32Array(n);
const rng=()=>Math.random(), mix=(a,b,f)=>a+(b-a)*f;
const nodes=Array.from({length:36},(_,i)=>[Math.cos(i*2.4)*Math.sqrt(i/32),Math.sin(i*2.4)*Math.sqrt(i/32),rng()-.5]);
const edges=[];
nodes.forEach((a,i)=>nodes.forEach((b,j)=>{if(j>i&&Math.hypot(a[0]-b[0],a[1]-b[1])<.58)edges.push([i,j])}));
const seeds=Array.from({length:n},(_,i)=>{
 const a=rng()*tau,b=rng()*tau,u=rng(),ring=i%7===0, dust=i%9===0;
 const nucleus=i%5===0&&!dust;
 const r=nucleus?.29*Math.sin(b):ring?1.22+.17*(i%3):.78+.2*Math.cos(b)+.07*Math.sin(5*a+b);
 const y=ring?.018*Math.sin(b):.23*Math.sin(b)+.27*Math.sin(3*a+.9*Math.sin(b));
 const c=ring?(.18+.36*(i%3)):.5+.5*Math.cos(a+.8*b);
 color.set(dust?[.38,.53,.74]:[.24+.38*c,.39+.52*(1-c),1],3*i);
 size[i]=dust?1+rng():ring?1.35:1.1+u*u*2.1;
 if(nucleus){color.set([.42,.91,1],3*i);size[i]=1.4+u*2}
 return {x:r*Math.cos(a),y:r*Math.sin(a),z:nucleus?.29*Math.cos(b):y,a,u,dust,ring,b};
});
const wires=new Float32Array(edges.length*6);
if(gl){
 const g=new T.BufferGeometry();
 for(const [key,data,len] of [['position',pos,3],['tint',color,3],['radius',size,1]])g.setAttribute(key,new T.BufferAttribute(data,len));
 cloud=new T.Points(g,new T.ShaderMaterial({transparent:true,depthWrite:false,blending:T.AdditiveBlending,
 uniforms:{scale:{value:1}},vertexShader:'attribute vec3 tint;attribute float radius;varying vec3 v;uniform float scale;void main(){v=tint;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);gl_PointSize=radius*scale;}',
 fragmentShader:'varying vec3 v;void main(){float d=length(gl_PointCoord-.5);gl_FragColor=vec4(v,0.9*(1.-smoothstep(.08,.5,d)));}'}));
 const lg=new T.BufferGeometry();lg.setAttribute('position',new T.BufferAttribute(wires,3));
 line=new T.LineSegments(lg,new T.LineBasicMaterial({color:0x69ccff,transparent:true,depthWrite:false}));
 line.frustumCulled=cloud.frustumCulled=false;scene.add(line,cloud);
}
const keys=[...document.querySelectorAll('#nodeKeys button')],map=document.querySelector('#map');
const tags=keys.map((key,i)=>{
 const el=key.cloneNode(true);el.onclick=()=>key.click();el.onpointerenter=()=>key.click();map.append(el);return el;
});
let width,height,ratio,progress=0,px=0,py=0,x=0,y=0,t=0,frame,last=0,paused=reduced.matches,disposed=false;
const stage=document.querySelector('#agents'),auth=document.querySelector('#auth'),motion=document.querySelector('#motion');
const stop=new AbortController(),opts={signal:stop.signal};
const smooth=(a,b)=>{const v=Math.max(0,Math.min(1,(progress-a)/(b-a)));return v*v*(3-2*v)};
function resize(){
 width=innerWidth;height=innerHeight;ratio=Math.min(devicePixelRatio,low?1.25:1.7);
 if(gl){renderer.setPixelRatio(ratio);renderer.setSize(width,height,false);cloud.material.uniforms.scale.value=ratio*1.32}
 else{canvas.width=width*ratio;canvas.height=height*ratio;ctx.setTransform(ratio,0,0,ratio,0,0)}
 request();
}
function request(){if(!frame&&!document.hidden&&!disposed)frame=requestAnimationFrame(render)}
function render(now){
 frame=0;
 const frozen=paused||auth.open;
 if(!frozen&&now-last<(low||!gl?31:14)){request();return}
 if(!frozen)t+=Math.min(.04,(now-last)/1000);
 last=now;
 x+=(px-x)*.065;y+=(py-y)*.065;
 const network=smooth(.11,.29),agents=smooth(.3,.4),path=smooth(.5,.6),end=smooth(.8,.97),form=network*(1-end);
 const mobile=small(),cx=width*(mobile?.5:.745),cy=height*(mobile?.76:.515);
 const scale=Math.min(width*(mobile?.236:.153),height*(mobile?.133:.25))*(1+network*.23-agents*.16+end*.06);
 const angle=t*.14+progress*3+x*.23,ca=Math.cos(angle),sa=Math.sin(angle);
 const ax=.45+y*.22+.11*Math.cos(t*.5),co=Math.cos(ax),si=Math.sin(ax);
 const tilts=[Math.cos(ax-.49),co,Math.cos(ax+.49)];
 const selected=keys.findIndex(k=>k.getAttribute('aria-pressed')==='true');
 const centers=keys.map((_,i)=>{
 const a=i*tau/4-2.34+Math.sin(t*.43)*.12;
 return [mix(1.19*Math.cos(a),.52*Math.sin(2*i),path),mix(1.1*Math.sin(a),i*.67-1,path),.24*Math.sin(a+t)];
 });
 const points=nodes.map(([a,b,c],i)=>{
 const k=centers[i%4],s=i===selected?.2:.1;
 return [mix(a+.06*Math.sin(t+i),k[0]+s*a,agents),mix(b+.05*Math.cos(t+i),k[1]+s*b,agents),mix(c,k[2],agents)];
 });
 const links=agents>.99?[[0,1],[1,2],[2,3],[3,0],[0,2],[1,3]]:edges;
 const rect=stage.getBoundingClientRect();
 const count=path>.95?3:links.length;
 const alpha=form*(.27+.12*agents);
 if(ctx){ctx.clearRect(0,0,width,height);ctx.globalCompositeOperation='lighter';ctx.strokeStyle='rgba(100,193,255,'+alpha+')';ctx.beginPath()}
 for(let j=0;j<count;j++){
 const [a,b]=links[j];
 for(let q=0;q<2;q++){
 const p=points[q?b:a];
 wires.set(p,6*j+3*q);
 if(ctx)ctx[q?'lineTo':'moveTo'](cx+p[0]*scale,cy+p[1]*scale);
 }}
 if(ctx)ctx.stroke();
 for(let i=0;i<n;i++){
 const s=seeds[i],j=i*3;
 let X,Y,Z;
 if(s.dust){
 X=3.4*Math.cos(s.a)*(s.u+.35);Y=3*Math.sin(s.a+t*.014)*(s.u+.35);Z=s.u;
 }else{
 const h=s.x*ca-s.y*sa,v=s.y*ca+s.x*sa;
 X=h;Y=v*(s.ring?tilts[i%3]:co)-s.z*si;Z=s.z*co+v*si;
 const depth=1+.17*Z;
 X*=depth;Y*=depth;
 if(form>0){
 const p=points[i%36],q=points[i%4];
 let A=p[0]+.06*Math.cos(s.a+t),B=p[1]+.06*Math.sin(s.b+t);
 if(i%6===0){
 const edge=links[i/6%count],a=points[edge[0]],b=points[edge[1]],f=(s.u+t*.32)%1;
 A=mix(a[0],b[0],f);B=mix(a[1],b[1],f);
 }else{
 const sz=(i%4===selected?.25:.16)*(1-path*.35);
 A=mix(A,q[0]+X*sz,agents);B=mix(B,q[1]+Y*sz,agents);
 }
 X=mix(X,A,form);Y=mix(Y,B,form);Z=mix(Z,p[2],form);
 }}
 pos[j]=X+x*.035;pos[j+1]=Y+y*.035;pos[j+2]=Z;
 if(ctx){ctx.fillStyle=i%3?'#55defdb0':'#997effb0';ctx.fillRect(cx+pos[j]*scale,cy+pos[j+1]*scale,size[i],size[i])}
 }
 if(gl){
 camera.position.z=6-2*form;
 camera.fov=Math.atan(height/(2*scale*camera.position.z))*360/Math.PI;
 camera.setViewOffset(width,height,width/2-cx,height/2-cy,width,height);
 cloud.geometry.attributes.position.needsUpdate=true;line.geometry.attributes.position.needsUpdate=true;
 line.geometry.setDrawRange(0,count*2);line.material.opacity=alpha;renderer.render(scene,camera);
 }
 tags.forEach((tag,i)=>{
 const hide=progress<.33||progress>.5||rect.top>height*.32||rect.bottom<height*.7;
 if(tag.hidden!==hide)tag.hidden=hide;
 if(!hide){tag.style.left=cx+points[i][0]*scale+'px';tag.style.top=cy-rect.top+points[i][1]*scale+40+'px';tag.classList.toggle('chosen',i===selected);if(tag.ariaPressed!==String(i===selected))tag.setAttribute('aria-pressed',String(i===selected))}
 });
 if(!frozen)request();
}
function update(p){
 progress=p;canvas.style.opacity=1-.87*(smooth(.69,.78)-smooth(.87,.98));
 canvas.parentElement.style.setProperty('--energy',1-smooth(.11,.26)+smooth(.87,.99));
 canvas.parentElement.style.setProperty('--light',smooth(.1,.34)-smooth(.73,.97));
 document.querySelectorAll('#workflow li').forEach((el,i)=>el.classList.toggle('active',p>=.5+i*.036));
 request()
}
function toggle(){
 motion.textContent=paused?'▶':'Ⅱ';motion.setAttribute('aria-label',paused?'Play animation':'Pause animation');request()
}
motion.onclick=()=>{paused=!paused;toggle()};
reduced.addEventListener('change',()=>{paused=reduced.matches;toggle()},opts);
addEventListener('resize',resize,opts);
addEventListener('pointermove',e=>{if(!paused){px=e.clientX/width-.5;py=e.clientY/height-.5}},opts);
document.addEventListener('visibilitychange',request,opts);auth.addEventListener('close',request,opts);
keys.forEach(k=>k.addEventListener('click',request,opts));
let trigger;
if(window.ScrollTrigger){
 gsap.registerPlugin(ScrollTrigger);
 trigger=ScrollTrigger.create({start:0,end:'max',onUpdate:self=>update(self.progress),onRefresh:self=>update(self.progress)});
}else addEventListener('scroll',()=>update(scrollY/Math.max(1,document.documentElement.scrollHeight-innerHeight)),opts);
resize();toggle();
addEventListener('pagehide',e=>{
 if(e.persisted)return;
 disposed=true;cancelAnimationFrame(frame);stop.abort();trigger?.kill();
 for(const obj of [cloud,line]){obj?.geometry.dispose();obj?.material.dispose()}
 renderer?.dispose();
},{once:true});
}
