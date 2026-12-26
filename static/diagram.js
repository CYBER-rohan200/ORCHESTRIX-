// Draw model-generated lesson steps locally. Only text is taken from the response.
function drawLesson(concept,steps){
    const canvas=document.createElement('canvas');
    const water=/water cycle|hydrolog|evaporation.*precipitation/i.test(concept);
    const nodes=steps.slice(0,6);
    const height=water?560:110+Math.ceil(nodes.length/2)*152;
    canvas.width=1800;canvas.height=height*2;
    const ctx=canvas.getContext('2d');
    ctx.scale(2,2);
    const navy='#122c4a',teal='#007a79',blue='#364cba';
    function rect(x,y,w,h,r,c){
        ctx.fillStyle=c;ctx.beginPath();ctx.roundRect(x,y,w,h,r);ctx.fill();
    }
    function circle(x,y,r,c){
        ctx.fillStyle=c;ctx.beginPath();ctx.arc(x,y,r,0,2*Math.PI);ctx.fill();
    }
    function arrow(x,y,a,b,c){
        ctx.save();ctx.translate(x,y);ctx.rotate(Math.atan2(b-y,a-x));
        const length=Math.hypot(b-y,a-x);
        ctx.strokeStyle=c;ctx.lineWidth=5;ctx.lineCap='round';
        ctx.beginPath();ctx.moveTo(0,0);ctx.lineTo(length,0);ctx.lineTo(length-13,-9);
        ctx.moveTo(length,0);ctx.lineTo(length-13,9);ctx.stroke();ctx.restore();
    }
    function label(text,x,y,size=22,c=navy,width=810){
        ctx.fillStyle=c;ctx.font='600 '+size+'px system-ui';ctx.fillText(text,x,y,width);
    }
    rect(0,0,900,height,0,'#eef6ff');
    if(water){
        label('The water cycle',36,54,32);
        circle(120,152,45,'#ffbb43');
        for(let n=0;n<12;n++){
            const a=n*Math.PI/6;
            circle(120+60*Math.cos(a),152+60*Math.sin(a),4,'#ed9d23');
        }
        for(const [x,y,r] of [[480,146,38],[543,124,61],[604,146,42],[661,144,51],[713,156,37]])circle(x,y,r,'#b8d4ec');
        rect(455,148,285,43,20,'#b8d4ec');
        ctx.fillStyle='#84bfae';ctx.beginPath();ctx.moveTo(356,466);ctx.lineTo(703,262);ctx.lineTo(900,388);ctx.lineTo(900,520);ctx.closePath();ctx.fill();
        ctx.fillStyle='#549a88';ctx.beginPath();ctx.moveTo(560,468);ctx.lineTo(832,319);ctx.lineTo(900,347);ctx.lineTo(900,520);ctx.closePath();ctx.fill();
        rect(0,439,900,125,0,'#236eae');
        for(let x=0;x<900;x+=46)circle(x,441,24,'#236eae');
        for(let x=490;x<660;x+=30)arrow(x,209,x-24,286,blue);
        for(let x=120;x<300;x+=62)arrow(x,394,x,311,teal);
        arrow(282,269,426,160,teal);
        arrow(708,353,525,427,'#e5fcff');
        label('1   Evaporation',82,291,23,teal);
        label('2   Condensation',470,51);
        label('3   Precipitation',676,239,21,blue);
        label('4   Collection',66,494,26,'white');
        label('Runoff',701,390,20,navy);
        label('Sunlight heats water',35,239,17);
    }else{
        label(concept,34,54,28);
        nodes.forEach((step,i)=>{
            const row=Math.floor(i/2), reverse=row%2===1;
            const x=(reverse?1-i%2:i%2)*444+28, y=92+row*152;
            const color=i%2===0?blue:teal;
            rect(x,y,400,116,16,'white');circle(x+37,y+58,22,color);
            label(String(i+1),x+30,y+66,22,'white');
            const words=step.trim().split(/\s+/),chunks=[''];
            ctx.font='600 20px system-ui';
            for(const word of words){
                if(chunks.length<3 && ctx.measureText(chunks.at(-1)+' '+word).width>303)chunks.push('');
                chunks[chunks.length-1]+=' '+word;
            }
            chunks.forEach((v,n)=>label(v.trim(),x+74,y+66+(n-(chunks.length-1)/2)*26,20,navy,306));
            if(i+1<nodes.length){
                if(i%2) arrow(x+200,y+122,x+200,y+145,teal);
                else if(reverse) arrow(x-5,y+58,x-37,y+58,teal);
                else arrow(x+405,y+58,x+437,y+58,teal);
            }
        });
    }
    return canvas.toDataURL('image/png');
}
