const get=id=>document.getElementById(id);
const palette=get('palette'),query=get('commandQuery'),options=get('commands');
const commands={'Dashboard':'dashboard','Agentic Hub':'hub','People directory':'users','AI Coach':'coachPanel','Attendance, alerts & reports':'reportPanel','Discovery test':'discoveryPanel','Certificate kiosk':'kiosk'};
function go(id){
 palette.close();
 if(['dashboard','hub','users'].includes(id))switchView(id);
 else if(Object.values(commands).includes(id))openWorkspace(id);
}
function list(){
 options.replaceChildren();
 for(const [name,id] of Object.entries(commands)){
 if(!name.toLowerCase().includes(query.value.toLowerCase().trim()))continue;
 const b=document.createElement('button');b.textContent=name;b.onclick=()=>go(id);options.append(b)
 }
 if(query.value.trim()){
   for(const u of accounts.filter(a=>[a.username,a.email,a.id].join(' ').toLowerCase().includes(query.value.trim().toLowerCase())).slice(0,6)){
    const b=document.createElement('button');b.textContent=u.username+' · '+u.role+' #'+u.id;
    b.onclick=()=>{go('users');scope.value=u.role!=='student'?'other':u.is_active===false?'removed':'student';get('campus').value='';search.value=u.username;renderRoster()};
    options.append(b)
   }
 }
 if(!options.children.length)options.textContent='No matching tool. Try “report” or “coach”.';
}
get('searchTools').onclick=()=>{query.value='';list();palette.showModal();query.focus()};
query.oninput=list;
query.onkeydown=e=>{if(e.key==='Enter')options.querySelector('button')?.click()};
document.addEventListener('keydown',e=>{
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'&&!document.querySelector('dialog[open]')){e.preventDefault();get('searchTools').click()}
});
get('collapse').onclick=()=>{
 const compact=document.body.classList.toggle('compact');
 get('collapse').setAttribute('aria-expanded',String(!compact));
 get('collapse').textContent=compact?'»':'«  Collapse';
};
document.querySelectorAll('aside a,aside button').forEach(b=>b.title=b.textContent.trim());
const stats=['statRemoved','statStudents','statAdmins'].map(get);
function updateStats(){
 stats.forEach(s=>s.classList.toggle('pending',s.textContent==='--'));
 const [removed,active]=stats.map(s=>Number(s.textContent));
 if(!Number.isFinite(active+removed))return;
 get('ratio').value=active;get('ratio').max=active+removed||1;
 get('ratioText').textContent=active+' of '+(active+removed)+' student accounts active';
}
const monitor=new MutationObserver(updateStats);stats.forEach(s=>monitor.observe(s,{childList:true}));updateStats();
const frame=document.querySelector('#view-hub iframe');
const dest=(location.hash||sessionStorage.getItem('tool')||'').slice(1);
sessionStorage.removeItem('tool');
if(Object.values(commands).includes(dest))go(dest);


window.addEventListener('hashchange',()=>{
 const target=location.hash.slice(1)||'dashboard';
 if(Object.values(commands).includes(target))go(target);
});
