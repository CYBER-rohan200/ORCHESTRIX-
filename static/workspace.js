function openWorkspace(section){
 switchView('hub');
 const frame=document.querySelector('#view-hub iframe');
 const jump=()=>{
   const doc=frame.contentDocument;
   const selector=doc.getElementById('studentSelect');
   const win=frame.contentWindow;
   const panel=doc.getElementById(section);
   if(!panel)return;
   win.scrollTo({top:panel.getBoundingClientRect().top+win.scrollY-parseFloat(win.getComputedStyle(panel).scrollMarginTop),behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});
   if(section!=='coachPanel' && !selector?.value)selector?.focus({preventScroll:true});
 };
 if(frame.contentDocument?.getElementById('studentSelect')) jump();
 else frame.addEventListener('load',jump,{once:true});
}

const stamp=document.createElement('p');
stamp.className='today';
stamp.textContent=new Intl.DateTimeFormat('en-GB',{weekday:'long',day:'numeric',month:'long'}).format(new Date());
document.querySelector('main>header>div').prepend(stamp);
function addInitials(){
 for(const info of document.querySelectorAll('#records>div>div:first-child')){
   info.dataset.initials=info.firstElementChild.textContent.split(/[ _.-]+/).slice(0,2).map(s=>s.charAt(0)).join('').toUpperCase();
 }
}
new MutationObserver(addInitials).observe(document.querySelector('#records'),{childList:true});
addInitials();
