function releaseTest(){
    clearInterval(discoveryState.timerId);
    discoveryState.timerId=null;
    discoveryState.sessionId=null;
    el('discoveryContainer').classList.add('hidden');
    for(const id of ['testSubject','btnDiscoveryStart','btnKioskStartTest']) el(id).disabled=false;
}
function showQuestion(data){
    const q=data.current_question;
    if(!q)throw Error('No question returned.');
    Object.assign(discoveryState,{sessionId:data.session_id,questionId:q.question_id,selectedOptionId:null,
        deadline:Date.now()+data.remaining_seconds*1000});
    el('discoveryResult').classList.add('hidden');
    el('discoveryContainer').classList.remove('hidden');
    el('discoveryProgress').textContent=(data.questions_answered+1)+'/'+data.total_questions;
    el('discoveryQuestion').textContent=q.area+' · '+q.question;
    const next=el('btnDiscoverySubmit');
    next.textContent=data.questions_answered===4?'Finish test':'Next question';
    next.disabled=true;
    const options=el('discoveryOptions');
    options.replaceChildren();
    for(const opt of q.options){
        const b=add(options,'button',opt.id+'. '+opt.text,'hubField w-full text-left');
        b.onclick=()=>{
            discoveryState.selectedOptionId=opt.id;
            for(const item of options.children){
                item.style.background=item===b?'#373993':'';
                item.setAttribute('aria-pressed',String(item===b));
            }
            next.disabled=false;
        };
    }
    const tick=()=>{
        const left=Math.max(0,Math.ceil((discoveryState.deadline-Date.now())/1000));
        el('discoveryTimer').textContent=left+'s';
        if(!left && !discoveryState.pending){
            releaseTest();
            log('Test timed out. No completed score.','error');
            showToast('Time is up. Start a new attempt.',true);
        }
    };
    clearInterval(discoveryState.timerId);
    discoveryState.timerId=setInterval(tick,250);
    tick();
}
async function startDiscoveryTest(kiosk=false){
    if(missingStudent() || discoveryState.pending)return;
    const subject=el('testSubject').value, id=Number(chooser.value);
    if(!subject)return showToast('Choose a subject first.',true);
    discoveryState.pending=true;
    discoveryState.isKiosk=kiosk;
    for(const name of ['testSubject','btnDiscoveryStart','btnKioskStartTest','studentSelect'])el(name).disabled=true;
    try{
        let test;
        if(kiosk){
            Object.assign(kioskState,{certificateData:null,learningProfile:null,deliveryData:null,deliveryLogs:[],sessionId:null});
            const created=await kioskAPI('/session/create','POST',{user_id:id,student_name:kioskState.studentName,parent_phone:kioskState.parentPhone});
            kioskState.sessionId=created.data.session_id;
            const started=await kioskAPI('/discovery/start?session_id='+kioskState.sessionId+'&subject='+encodeURIComponent(subject),'POST');
            test=started.data.test_data;
            updateKioskStatus(['Kiosk session started · '+subject]);
        } else {
            test=await callHub('/discovery-test/start','Start '+subject+' · #'+id,{method:'POST',body:{user_id:id,subject}});
        }
        showQuestion(test);
        el('discoveryContainer').scrollIntoView({block:'nearest'});
        log(subject+' · student #'+id+' · 5 questions, 120 seconds');
    } catch(err){
        releaseTest();
        showToast(err.message,true);
        log(err.message,'error');
    } finally {discoveryState.pending=false;chooser.disabled=false;}
}
async function submitDiscoveryAnswer(){
    const s=discoveryState;
    if(!s.sessionId || !s.selectedOptionId || s.pending)return;
    s.pending=true;
    chooser.disabled=true;
    const next=el('btnDiscoverySubmit');
    next.disabled=true;
    for(const b of el('discoveryOptions').children)b.disabled=true;
    const body={session_id:s.isKiosk?kioskState.sessionId:s.sessionId,question_id:s.questionId,selected_option_id:s.selectedOptionId};
    try{
        const response=s.isKiosk?(await kioskAPI('/discovery/answer','POST',body)).data:
            await callHub('/discovery-test/answer','Save answer '+el('discoveryProgress').textContent,{method:'POST',body});
        const result=response.results || response.next_question || response;
        if(!result.completed){showQuestion(result);return;}
        releaseTest();
        if(s.isKiosk){
            kioskState.workflowStatus='test_completed';
            updateKioskStatus(['Test completed · Generate a certificate when ready.']);
        }
        const panel=el('discoveryResult');
        panel.classList.remove('hidden');
        panel.replaceChildren();
        add(panel,'h3',result.subject+' · '+result.correct_count+'/5 correct · '+result.completed_in_seconds+'s','text-lg font-semibold');
        for(const r of result.review){
            add(panel,'p',(r.passed?'✓ ':'× ')+r.question,'mt-3 '+(r.passed?'text-teal-300':'text-orange-300'));
            add(panel,'p','Your answer: '+r.selected+(r.passed?'':' · Correct answer: '+r.correct),'hubInfo');
        }
        add(panel,'p',result.recommendations.join('\n'),'mt-4');
        log('Test saved · '+result.subject+' · '+result.correct_count+'/5 correct','ok');
        panel.scrollIntoView({block:'nearest'});
    }catch(err){
        showToast(err.message,true);
        next.disabled=false;
        for(const b of el('discoveryOptions').children)b.disabled=false;
    }finally{s.pending=false;chooser.disabled=false;}
}
async function kioskAPI(endpoint,method='GET',body){
    return callHub('/admissions-kiosk'+endpoint,'Kiosk · '+endpoint.split('?')[0],{method,body});
}
function updateKioskStatus(lines){
    el('kioskStatus').classList.remove('hidden');
    el('kioskStatusContent').textContent=lines.join('\n');
    el('kioskStatusContent').style.whiteSpace='pre-wrap';
}
function startKioskDiscoveryTest(){return startDiscoveryTest(true);}

