const el = id => document.getElementById(id);
const chooser=el('studentSelect'), turns=el('coachTurns'), output=el('actionOutput');
let historyQuestions=[], studentVersion=0, reportUrl, sequence=0;
function add(root,tag,value='',className='') {
    const node=document.createElement(tag);
    node.className=className;
    node.textContent=value;
    root.append(node);
    return node;
}
function log(message,type='info'){
    const root=el('logs');
    const title = {sent:'START',error:'ERROR',ok:'OK',info:'INFO'}[type] || 'INFO';
    const line = new Date().toLocaleTimeString()+'  '+title+'  '+message;
    const item=add(root,'div',line);
    item.dataset.time=Date.now();
    item.dataset.level=type;
    item.style.color=type==='error'?'#fda4af':type==='ok'?'#5eead4':type==='sent'?'#c4b5fd':'#cbd5e1';
    if(root.children.length>160) root.firstElementChild.remove();
    el('lastEvent').textContent=line;
    el('lastEvent').style.color=item.style.color;
    root.scrollTop=root.scrollHeight;
}
function clearLogs(){el('logs').replaceChildren();el('lastEvent').textContent='';}
async function callHub(path,label,options={}) {
    const request='#'+(++sequence)+' '+label;
    const start=performance.now();
    log(request,'sent');
    try {
        const headers={Authorization:'Bearer '+localStorage.getItem('admin_token')};
        if(options.body && !(options.body instanceof FormData)){
            headers['Content-Type']='application/json';
            options.body=JSON.stringify(options.body);
        }
        const res=await fetch(path,{...options,cache:'no-store',headers});
        const json=res.headers.get('content-type')?.includes('application/json');
        const data=json?await res.json():await res.blob();
        if(!res.ok || data.success===false) {
            const detail=data.detail?.error || data.detail || data.message;
            throw Error('HTTP '+res.status+' · '+(typeof detail==='string'?detail:'Request failed. Check the input and server.'));
        }
        if(!json && data.type!=='application/pdf') throw Error('Unexpected server response');
        log(request+' · HTTP '+res.status+' · '+Math.round(performance.now()-start)+' ms','ok');
        return data;
    } catch(err) {
        log(request+' · '+err.message+' · '+Math.round(performance.now()-start)+' ms','error');
        throw err;
    }
}
function resetContext(){
    studentVersion++;
    turns.replaceChildren();
    output.replaceChildren();
    historyQuestions=[];
    if(reportUrl) URL.revokeObjectURL(reportUrl);
    releaseTest();
    Object.assign(discoveryState,{timerId:null,sessionId:null,isKiosk:false});
    Object.assign(kioskState,{sessionId:null,learningProfile:null,certificateData:null,deliveryData:null,workflowStatus:null,deliveryLogs:[]});
    for(const id of ['discoveryContainer','discoveryResult','kioskStatus']) el(id).classList.add('hidden');
    log(chooser.value?'Selected student #'+chooser.value:'Roster scope');
}
chooser.onchange=resetContext;
el('clearChat').onclick=()=>{turns.replaceChildren();historyQuestions=[];};
for(const b of el('suggestions').children) b.onclick=()=>{el('aiInput').value=b.textContent;el('aiInput').focus();};
el('aiInput').onkeydown=e=>{
    if(e.key==='Enter' && !e.shiftKey && !e.isComposing){e.preventDefault();el('coachForm').requestSubmit();}
};
el('coachForm').onsubmit=async e=>{
    e.preventDefault();
    const input=el('aiInput'), question=input.value.trim(), version=studentVersion;
    if(!question || el('btnCoach').disabled) return;
    const article=add(turns,'article');
    add(article,'strong',question,'text-indigo-200');
    const body=add(article,'div','Retrieving records and lesson material…','answerText');
    turns.scrollTop=turns.scrollHeight;
    input.value='';
    el('clearChat').disabled=true;
    setLoading('btnCoach',true);
    try{
        const data=await callHub('/hub/coach','Coach · '+(chooser.value?'student #'+chooser.value:'roster'),{
            method:'POST',body:{question,student_id:Number(chooser.value)||null,history:historyQuestions.slice(-3)}});
        if(version!==studentVersion)return;
        historyQuestions.push(question);
        body.textContent=data.reply;
        if(data.bars.length){
            add(article,'div',data.metric,'hubInfo');
            const max=data.unit==='%'?100:Math.max(1,...data.bars.map(b=>b[1]));
            for(const [label,value] of data.bars){
                const row=add(article,'div','','chartRow');
                add(row,'span',label);
                const bar=add(row,'progress');
                bar.max=max;bar.value=value;bar.setAttribute('aria-label',label);
                add(row,'span',value+data.unit);
            }
        }
        if(data.diagram.length){
            const flow=add(article,'div','','flow');
            for(const step of data.diagram) add(flow,'div',step);
        }
        if(data.concept){
            const illustrate=add(article,'button','Illustrate '+data.concept,'chip mt-2');
            illustrate.onclick=async()=>{
                illustrate.disabled=true;
                illustrate.textContent='Drawing…';
                const skipped=Date.now()<Number(sessionStorage.getItem('imageQuotaUntil'));
                
                try{
                    if(skipped)throw Error('Image quota reached.');
                    const image=await callHub('/hub/illustration','Teaching illustration',{method:'POST',body:{concept:data.concept}});
                    const img=add(article,'img','','rounded-xl w-full mt-3');
                    img.alt='AI illustration of '+data.concept;
                    img.src='data:'+image.mime+';base64,'+image.content;
                    illustrate.textContent='AI illustration · verify labels against your lesson';
                    img.onload=()=>{turns.scrollTop=img.offsetTop-turns.firstElementChild.offsetTop;};
                }catch(err){
                    if(!skipped && err.message.includes('quota'))sessionStorage.setItem('imageQuotaUntil',String(Date.now()+3600000));
                    try{if(await commonsDiagram(data.concept,article,illustrate))return;}catch{log("Commons search unavailable.","error");}
                    if(data.diagram.length>1 || /water cycle/i.test(data.concept)){
                        const img=add(article,'img','','rounded-xl w-full mt-3');
                        img.alt='Local teaching diagram of '+data.concept;
                        img.onload=()=>{turns.scrollTop=img.offsetTop-turns.firstElementChild.offsetTop;};
                        img.src=drawLesson(data.concept,data.diagram);
                        illustrate.textContent='Local diagram · '+(err.message.includes('quota')?'image quota reached':'image API unavailable');
                        log('Rendered a local diagram for this lesson.');
                    }else{
                        illustrate.textContent=err.message+' · Retry';
                        illustrate.disabled=false;
                    }
                }
            };
        }
        add(article,'div',[data.engine,...data.sources].join(' · '),'hubInfo mt-3');
        log(data.engine+' · '+data.sources.join(' · '),data.engine.startsWith('Local')?'error':'info');
    } catch(err){body.textContent=err.message; if(!input.value) input.value=question;}
    finally {
        el('clearChat').disabled=false;
        setLoading('btnCoach',false,'Ask ↗');
        if(article.isConnected) turns.scrollTop=article.offsetTop-turns.firstElementChild.offsetTop;
    }
};
el('uploadForm').onsubmit=async e=>{
    e.preventDefault();
    const form=new FormData();form.append('file',el('lessonFile').files[0]);
    setLoading('indexFile',true);
    el('uploadStatus').textContent='Indexing…';
    try{
        const data=await callHub('/hub/curriculum','Index lesson',{method:'POST',body:form});
        el('uploadStatus').textContent=data.name+' indexed · '+data.characters+' characters';
    }catch(err){el('uploadStatus').textContent=err.message;}
    finally{setLoading('indexFile',false,'Index file');}
};
async function studentAction(mode){
    if(missingStudent()) return;
    const id=chooser.value, version=studentVersion, base='/hub/'+id+'/';
    const buttons=['btnAttendance','btnAlert','btnPdf'].map(el);
    buttons.forEach(b=>b.disabled=true);
    output.textContent='Reading student records…';
    try{
        const data=await callHub(base+(mode==='report'?'report':'summary'),mode+' · student #'+id);
        if(version!==studentVersion)return;
        if(mode==='report'){
            if(reportUrl) URL.revokeObjectURL(reportUrl);
            reportUrl=URL.createObjectURL(data);
            output.textContent='';
            const link=add(output,'a','Download performance report · '+Math.ceil(data.size/1024)+' KB','underline text-teal-300');
            link.href=reportUrl;link.download='performance-'+id+'.pdf';
            link.click();
            const send=add(output,'button','Send PDF via WhatsApp','chip block mt-3');
            send.onclick=async()=>{
                if(!confirm('Send the current performance PDF for student #'+id+' to '+LOCKED_WHATSAPP_NUMBER+' via WhatsApp?'))return;
                send.disabled=true;
                try{
                    const result=await callHub(base+'share','Share PDF',{method:'POST',body:{recipient:LOCKED_WHATSAPP_NUMBER,alert:'performance-report'}});
                    watchDelivery(result.sid,send);
                }catch(err){send.textContent=err.message;}
            };
            log('PDF generated · student #'+id+' · '+data.size+' bytes');
            return;
        }
        output.textContent=data.name+'\n'+data.description;
        log('Student #'+id+' · '+data.description);
        if(mode==='summary'){
            const strip=add(output,'div','','hubLine mt-3');
            for(const d of data.recent){
                const tile=add(strip,'span',d.date.slice(5)+' '+d.status[0],'summaryDay');
                tile.title=d.date+' · '+d.status;
                if(d.status!=='PRESENT')tile.style.background=d.status==='ABSENT'?'#803341':'#695023';
            }
            if(data.recent.length)add(output,'div','Latest recorded dates (MM-DD) · P present · L late · A absent','hubInfo mt-2');
        } else {
            add(output,'p',data.alert,'mt-3');
            log('Alert review · '+data.alert);
            if(!data.risk)return;
        }
        const attendance=mode==='summary';
        const body=attendance?data.attendance_text:data.alert;
        if(attendance)add(output,'p',body,'mt-3');
        if(!data.recipients.length){
            add(output,'p','WhatsApp unavailable · No verified parent number for this student. Ask the school administrator to verify a pairing.','hubInfo mt-3');
            return;
        }
        for(const phone of data.recipients){
            const send=add(output,'button','Send '+(attendance?'attendance':'alert')+' via WhatsApp · '+phone,'chip waSend mt-3');
            send.onclick=async()=>{
                if(version!==studentVersion||!confirm('Send to '+phone+' via WhatsApp?\n\n'+body))return;
                send.disabled=true;
                send.textContent='Submitting to Twilio…';
                try{
                    const result=await callHub(base+(attendance?'attendance-message':'alert'),'WhatsApp '+mode+' #'+id,{method:'POST',body:{recipient:phone,alert:body}});
                    watchDelivery(result.sid,send);
                }catch(err){send.textContent=err.message;}
            };
        }
    }catch(err){if(version===studentVersion)output.textContent=err.message;}
    finally{buttons.forEach(b=>b.disabled=false);}
}
el('consolePanel').ontoggle=()=>{el('logs').scrollTop=el('logs').scrollHeight;};
callHub('/hub/subjects','Load test subjects').then(items=>{
    for(const subject of items)el('testSubject').add(new Option(subject,subject));
}).catch(err=>showToast(err.message,true));


async function watchDelivery(sid,node){
    node.textContent='Submitted · awaiting delivery';
    for(let i=0;i<12;i++){
        await new Promise(resolve=>setTimeout(resolve,3500));
        try{
            const data=await callHub('/hub/delivery/'+sid,'Check Twilio status');
            node.textContent='WhatsApp · '+data.status+(data.error?' · '+data.error:'');
            log(node.textContent,data.error?'error':'info');
            if(['failed','undelivered','read','delivered'].includes(data.status))return;
        }catch(err){node.textContent='Status unavailable · check Twilio';return;}
    }
}

