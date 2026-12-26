for(const canvas of document.querySelectorAll('.sky')){
 const ctx=canvas.getContext('2d'), wide=canvas.closest('.landing');
 let w,h,px=0,py=0,frame;
 const stars=Array.from({length:160},()=>[Math.random(),Math.random(),Math.random()*2]);
 const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
 canvas.parentElement.addEventListener('pointermove',e=>{
    const b=canvas.getBoundingClientRect();
    px=(e.clientX-b.left)/w-.5;py=(e.clientY-b.top)/h-.5;
 });
 function draw(now){
   if(!w||!h)return;
   const t=reduce?0:now/4200;
   ctx.clearRect(0,0,w,h);
   for(const [x,y,r] of stars){
      ctx.fillStyle='rgba(207,227,255,'+(.25+.18*Math.sin(x*66+t*4))+')';
      ctx.fillRect(x*w,y*h,r,r);
   }
   ctx.save();
   const R=wide?Math.min(w*.155,h*.195):Math.min(w*.16,h*.42);
   ctx.translate(w*(wide?.365:.79)+px*12,h*(wide?.72:.51)+py*10);
   ctx.rotate(-.36);
   const glow=ctx.createRadialGradient(0,0,R*.45,0,0,2.1*R);
   glow.addColorStop(0,'#6a63df90');glow.addColorStop(1,'#6854ef00');
   ctx.fillStyle=glow;ctx.fillRect(-R*2.2,-R*2.2,R*4.4,R*4.4);
   for(let n=0;n<3;n++){
     ctx.strokeStyle='#b7e9ff40';ctx.lineWidth=.8;
     ctx.beginPath();ctx.ellipse(0,0,R*(1.48+n*.33),R*(.52+n*.17),0,0,Math.PI*2);ctx.stroke();
     let a=t*(.6+n*.1)+n*2.36;
     ctx.fillStyle=['#a3ffe9','#ddd8ff','#95deff'][n];
     ctx.beginPath();ctx.arc(R*(1.48+n*.33)*Math.cos(a),R*(.52+n*.17)*Math.sin(a),3+n,0,Math.PI*2);ctx.fill();
   }
   const grad=ctx.createLinearGradient(-R,-R,R,R);
   grad.addColorStop(0,'#9cffd8');grad.addColorStop(.34,'#60e8fa');grad.addColorStop(.66,'#938bff');grad.addColorStop(1,'#ec90fa');
   ctx.strokeStyle=grad;
   for(let i=0;i<85;i++){
     let v=i/84*Math.PI;
     ctx.beginPath();
     for(let j=0;j<=104;j++){
       const a=j*Math.PI/52, b=a+t*.5;
       const k=R*Math.sin(v)*(1+.095*Math.sin(b*3+v*4));
       const x=k*Math.cos(a), y=R*Math.cos(v)*.96+k*(.43*Math.sin(a)+.21*Math.sin(2*b+v));
       if(j)ctx.lineTo(x,y);else ctx.moveTo(x,y);
     }
     ctx.lineWidth=.9;ctx.globalAlpha=.24+.45*Math.pow(Math.cos(v*4+t),2);ctx.stroke();
   }
   ctx.restore();
   if(!reduce)frame=requestAnimationFrame(draw);
 }
 new ResizeObserver(()=>{
   cancelAnimationFrame(frame);
   w=canvas.clientWidth;h=canvas.clientHeight;
   const scale=Math.min(devicePixelRatio,2);
   canvas.width=w*scale;canvas.height=h*scale;
   ctx.setTransform(scale,0,0,scale,0,0);draw(performance.now());
 }).observe(canvas);
}
function openWorkspace(section){
 switchView('hub');
 const frame=document.querySelector('#view-hub iframe');
 const jump=()=>{
   const doc=frame.contentDocument;
   const selector=doc.getElementById('studentSelect');
   if(section!=='coachPanel' && !selector?.value){
      frame.contentWindow.scrollTo(0,0);
      selector?.focus();
      frame.contentWindow.showToast?.('Choose a student to continue.');
      if(selector)selector.addEventListener('change',()=>doc.getElementById(section)?.scrollIntoView({block:'start'}),{once:true});
   }else doc.getElementById(section)?.scrollIntoView({block:'start',behavior:'smooth'});
 };
 jump();frame.addEventListener('load',jump,{once:true});
}
