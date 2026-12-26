const $=s=>document.querySelector(s);
const auth=$('#auth'),nav=$('#chapters'),menu=$('#hamburger');
function openAuth(mode){
 switchTab(mode);
 if(!auth.open)auth.showModal();
}
function menuState(open){nav.classList.toggle('open',open);menu.setAttribute('aria-expanded',String(open))}
menu.onclick=()=>menuState(!nav.classList.contains('open'));
document.addEventListener('click',e=>{if(e.target!==menu)menuState(false)});
document.addEventListener('keydown',e=>{if(e.key==='Escape')menuState(false)});
$('#closeAuth').onclick=()=>auth.close();
document.querySelectorAll('[data-auth]').forEach(btn=>btn.onclick=()=>openAuth(btn.dataset.auth));
const signed=localStorage.getItem('admin_token');
document.querySelectorAll('[data-enter]').forEach(b=>b.onclick=()=>signed?location.assign('/static/admin.html'):openAuth('login'));
if(signed)document.getElementById("workspaceLink").hidden=false;
if(location.pathname.endsWith('/login.html'))openAuth('login');
const notes=[$('#agentNote').textContent,'The coach combines your question with relevant student or lesson context to explain a concept or suggest a study plan.','Discovery scores a short subject test and turns the responses into feedback for the student.','The report agent organizes attendance and marks into a PDF for your review.'];
const keys=[...document.querySelectorAll('#nodeKeys button')];
keys.forEach((key,i)=>key.onclick=()=>{
 keys.forEach(k=>k.setAttribute('aria-pressed',String(k===key)));
 $('#agentNote').textContent=notes[i];
});
const observer=new IntersectionObserver(entries=>entries.forEach(e=>{
 const a=nav.querySelector('[href="#'+e.target.id+'"]');a?.classList.toggle('current',e.isIntersecting)
}),{rootMargin:'-45% 0px -45% 0px'});
document.querySelectorAll('#journey section').forEach(el=>observer.observe(el));
auth.addEventListener('close',()=>sessionStorage.removeItem('tool'));
for(const tile of document.querySelectorAll('.tiles a, .launch a')){
 tile.onclick=e=>{if(!signed){e.preventDefault();sessionStorage.setItem('tool',tile.hash);openAuth('login')}};
 tile.onpointermove=e=>{
 if(matchMedia('(prefers-reduced-motion: reduce)').matches||e.pointerType==='touch')return;
 const r=tile.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top;
 for(const [k,v] of Object.entries({x:x+'px',y:y+'px',rx:(.5-y/r.height)*6+'deg',ry:(x/r.width-.5)*6+'deg'}))tile.style.setProperty('--'+k,v);
 };
 tile.onpointerleave=()=>tile.removeAttribute('style');
}
for(const field of auth.querySelectorAll('input')){
 const label=field.previousElementSibling;
 label.htmlFor=field.id;
 if(field.type!=='password')continue;
 field.autocomplete=field.id==='login-pass'?'current-password':'new-password';
 const reveal=document.createElement('button');reveal.type='button';reveal.className='reveal';reveal.textContent='Show';
 const name=label.textContent;
 reveal.setAttribute('aria-label','Show '+name);
 reveal.onclick=()=>{
 field.type=field.type==='password'?'text':'password';
 reveal.textContent=field.type==='password'?'Show':'Hide';
 reveal.setAttribute('aria-label',reveal.textContent+' '+name)
 };
 label.before(reveal);
}
for(const form of auth.querySelectorAll('form')){
 const submit=form.onsubmit,button=form.querySelector('[type=submit]'),text=button.textContent;
 form.onsubmit=async e=>{
 e.preventDefault();
 if(form.id==='form-signup'&&$('#signup-pass').value!==$('#signup-confirm').value){feedbackMessage('Passwords must match.');return}
 button.disabled=true;button.textContent='Please wait…';feedbackMessage('');
 try{await submit(e)}finally{button.disabled=false;button.textContent=text}
 }
}
auth.querySelectorAll('#login-tabs button').forEach(b=>b.addEventListener('click',()=>feedbackMessage('')));
import('./scene.js').then(m=>m.launch()).catch(()=>{$('#motion').hidden=true;$('#cosmos').classList.add('still')});


