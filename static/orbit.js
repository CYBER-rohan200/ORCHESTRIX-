const $=id=>document.getElementById(id),hub=!!$('coachPanel'),fleet=$('fleet'),frame=document.querySelector('#view-hub iframe')
const reduced=matchMedia('(prefers-reduced-motion: reduce)')
const tools=[
 ['AI Coach','wand-magic-sparkles','coachPanel','Ask questions using student records or lesson material. Generate diagrams and study plans.','Coach|Teaching illustration|Index lesson'],
 ['Reports','chart-bar','reportPanel','Check attendance, review alerts and generate a PDF. Review the recipient before sending.','summary|report|alert|Share PDF|WhatsApp|Check Twilio'],
 ['Discovery','list-check','discoveryPanel','Choose a subject, start a timed test and record the responses.','Start |Save answer|Kiosk · /discovery'],
 ['Kiosk','desktop','kiosk','Create, preview and share certificates. Review delivery logs.','Kiosk ·']
]
let events=[],selected=0,view=hub?'grid':'network',zoom=1,x=0,y=0,drag
const states=['Idle','Running','Completed','Failed']
function status(i){
 const rows=events.filter(e=>e.agent===i&&e.number)
 const done=new Set()
 for(const r of rows){
 if(r.level==='sent'&&!done.has(r.number))return 1
 done.add(r.number)
 }
 return !rows.length?0:rows[0].level==='error'?3:2
}
fleet.innerHTML='<div class="bar"><div><small class="over">HUB / SESSION</small><h3>Agent network</h3></div><div class="seg">'+['grid','list','network'].map((m,i)=>'<button title="'+m+' view" aria-label="'+m+' view" data-layout="'+m+'"><i class="fas fa-'+['th-large','list','project-diagram'][i]+'"></i></button>').join('')+'</div></div><div id="viewport"><div id="plane"><svg aria-hidden="true" viewBox="0 0 400 230" preserveAspectRatio="none">'+[ [90,52],[310,52],[90,178],[310,178]].map(([a,b])=>'<path d="M200 115 Q'+a+' 115 '+a+' '+b+'"/>').join('')+'</svg><b id="center"><span class="emblem"></span></b>'+tools.map(([name,icon,,desc],i)=>'<button class="node" data-agent="'+i+'" title="'+desc+'"><i class="fas fa-'+icon+'"></i><strong>'+name+'</strong><span></span><small>'+desc+'</small></button>').join('')+'</div></div><div class="bar" id="controls"><small>Tool access · session requests</small><div><button aria-label="Zoom out">−</button><button>Fit</button><button aria-label="Zoom in">+</button></div></div>'
const panel=document.createElement('dialog')
panel.className='drawer';panel.setAttribute('aria-labelledby','detailTitle')
panel.innerHTML='<div class="bar"><small class="over">ORCHESTRIX / SESSION</small><button class="mini" aria-label="Close details">×</button></div><h2 id="detailTitle"></h2><p id="about"></p><button id="openTool" class="cta"></button><h3>Recent activity</h3><div id="history"></div>'
document.body.append(panel)
panel.querySelector('button').onclick=()=>panel.close()
function timeline(root,items){
 const rows=items.slice(0,40).map(e=>{
 const row=document.createElement('p');row.textContent=e.text;row.dataset.level=e.level;return row
 })
 if(!rows.length){root.textContent='No activity in this session yet.';return}
 root.replaceChildren(...rows)
}
function detail(i){
 selected=i
 const tool=tools[i]
 $('detailTitle').textContent=tool?.[0]||'Notifications'
 $('about').textContent=tool?tool[3]:'Latest events from this browser session.'
 $('openTool').hidden=!tool
 $('openTool').textContent='Open '+(tool?.[0]||'')+' ↗'
 $('openTool').onclick=()=>{
 panel.close()
 if(hub)$(tool[2]).scrollIntoView({block:'start'})
 else openWorkspace(tool[2])
 }
 refresh()
 panel.showModal()
}
const nodes=[...fleet.querySelectorAll('.node')],paths=[...fleet.querySelectorAll('path')]
nodes.forEach((n,i)=>{
 n.onclick=()=>{
  if(!hub||view!=='grid')return detail(i)
  selected=i
  refresh()
  const target=$(tools[i][2])
  target.tabIndex=-1
  target.focus({preventScroll:true})
  target.scrollIntoView({block:'start',behavior:reduced.matches||document.body.classList.contains('stillUI')?'instant':'smooth'})
 }
 if(hub){
  const info=document.createElement('button')
  info.className='agentInfo'
  info.title='Details and activity for '+tools[i][0]
  info.setAttribute('aria-label',info.title)
  info.innerHTML='<i class="fas fa-circle-info"></i>'
  info.onclick=()=>detail(i)
  const wrap=document.createElement('div')
  wrap.className='launchTile'
  n.before(wrap);wrap.append(n,info)
  n.querySelector('small').textContent=['Ask coach','View reports','Take test','Open kiosk'][i]+' ↗'
 }
})
function tileMode(){
 if(!hub)return
 nodes.forEach(n=>{
 const wrap=n.closest('.launchTile')
 if(view==='grid'&&!wrap){
  const home=n._tile
  n.before(home);home.prepend(n)
 }else if(view!=='grid'&&wrap){
  n._tile=wrap;wrap.replaceWith(n)
 }
 })
}
function transform(){ $('plane').style.transform='translate('+x+'px,'+y+'px) scale('+zoom+')' }
function layout(mode){
 view=mode;tileMode();fleet.dataset.mode=view
 fleet.querySelectorAll('[data-layout]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.layout===view)))
 $('controls').hidden=view!=='network'
}
fleet.querySelectorAll('[data-layout]').forEach(b=>b.onclick=()=>layout(b.dataset.layout))
layout(view)
$('controls').querySelectorAll('button').forEach((b,i)=>b.onclick=()=>{
 if(i===1){zoom=1;x=y=0}else zoom=Math.min(2,Math.max(.7,zoom+(i-1)*.15))
 transform()
})
const vp=$('viewport')
vp.onpointerdown=e=>{
 if(view!=='network'||e.target.closest('button'))return
 drag=[e.clientX-x,e.clientY-y];vp.setPointerCapture(e.pointerId)
}
vp.onpointermove=e=>{
 if(!drag)return
 x=Math.max(-vp.clientWidth/2,Math.min(vp.clientWidth/2,e.clientX-drag[0]))
 y=Math.max(-110,Math.min(110,e.clientY-drag[1]));transform()
}
vp.onlostpointercapture=()=>drag=null
function refresh(){
 nodes.forEach((n,i)=>{
 const st=status(i)
 n.dataset.state=st;n.querySelector('span').textContent=states[st]
 n.classList.toggle('chosen',selected===i);paths[i].classList.toggle('busy',st===1);paths[i].classList.toggle('chosen',selected===i)
 })
 if(hub||selected>=0)timeline($('history'),events.filter(e=>selected<0||e.agent===selected))
 if(hub)return
 timeline($('recent'),events.slice(0,8))

}
let watcher
function attach(){
 const log=hub?$('logs'):frame.contentDocument?.getElementById('logs')
 if(!log)return
 watcher?.disconnect()
 function read(){
 events=Array.from(log.children,row=>{
 const text=row.textContent,match=text.match(/#(\d+) (.+)/)
 return {text,level:row.dataset.level,time:+row.dataset.time,number:match?.[1],duration:Number(text.match(/· (\d+) ms$/)?.[1]),agent:match?tools.findIndex(t=>new RegExp('^('+t[4]+')','i').test(match[2])):-1}
 }).reverse()
 refresh()
 }
 watcher=new MutationObserver(read);watcher.observe(log,{childList:true});read()
}
function ambient(){
 const canvas=$('orb'),ctx=canvas.getContext('2d')
 const dots=Array.from({length:1800},(_,i)=>[i*2.39996,Math.acos(1-2*i/1800)])
 let visible=false,raf=0,then=0
 function draw(now){
 raf=0
 if(!visible||document.hidden)return
 const still=document.body.classList.contains('stillUI')
 if(!still&&now-then<33){raf=requestAnimationFrame(draw);return}
 then=now
 const t=still?0:now*.00022
 ctx.clearRect(0,0,600,420)
 ctx.save();ctx.translate(300,210);ctx.rotate(-.37)
 for(let j=0;j<3;j++){
 ctx.strokeStyle='#76deff50';ctx.beginPath();ctx.ellipse(0,0,187+j*30,54+j*14,0,0,Math.PI*2);ctx.stroke()
 ctx.fillStyle='#afffff';ctx.beginPath();ctx.arc((187+j*30)*Math.cos(t*2+j*2),(54+j*14)*Math.sin(t*2+j*2),4,0,7);ctx.fill()
 }
 for(const [a,b] of dots){
 const r=132+15*Math.sin(4*a+3*b+t),z=Math.sin(b)*Math.sin(a+t)
 ctx.globalAlpha=.55+.42*z;ctx.fillStyle=z>.1?'#86efff':'#9379ff'
 ctx.fillRect(r*Math.sin(b)*Math.cos(a+t),r*Math.cos(b)+z*22,2+z,2+z)
 }
 ctx.restore();if(!still)raf=requestAnimationFrame(draw)
 }
 canvas.width=600;canvas.height=420
 function run(){cancelAnimationFrame(raf);raf=requestAnimationFrame(draw)}
 new IntersectionObserver(([e])=>{visible=e.isIntersecting;run()}).observe(canvas)
 document.addEventListener('visibilitychange',run);window.addEventListener('motionchange',run)
}
function motion(){
 const quiet=reduced.matches||navigator.hardwareConcurrency<=2
 document.body.classList.toggle('stillUI',quiet)
 window.dispatchEvent(new Event('motionchange'))
}
motion();reduced.addEventListener('change',motion);window.addEventListener('storage',motion)
if(!hub){
 $('bell').onclick=()=>detail(-1)
 $('daystamp').textContent=document.querySelector('.today').textContent
 function greet(){const name=$('displayName').textContent;$('who').textContent=name==='Account'?'':', '+name}
 greet();new MutationObserver(greet).observe($('displayName'),{childList:true})
 const crumb=document.querySelector('.today')
 function crumbs(){crumb.textContent='ORCHESTRIX  /  '+$('viewTitle').textContent}
 crumbs();new MutationObserver(crumbs).observe($('viewTitle'),{childList:true})
 document.querySelectorAll('#view-dashboard>.grid>div').forEach((card,i)=>{
 const number=card.querySelector('p'),history=[]
 const trace=document.createElement('span')
 trace.className='trace';card.append(trace)
 function sample(){
 const value=Number(number.textContent)
 if(!Number.isFinite(value)||value===history.at(-1))return
 const initial=history.at(-1)??0
 history.push(value);if(history.length>24)history.shift()
 if(history.length>1){
 const peak=Math.max(1,...history)
 const line=history.map((v,j)=>[j*64/(history.length-1),21-v/peak*19].join(',')).join(' ')
 trace.innerHTML='<svg viewBox="0 0 64 24" aria-hidden="true"><polyline fill="none" stroke="#8de9ff" stroke-width="2" points="'+line+'"/></svg>'
 trace.title='Observed totals this session · '+history.join(' → ')
 }
 if(document.body.classList.contains('stillUI'))return
 const start=performance.now()
 function animate(now){
 const f=Math.min(1,(now-start)/360)
 if(f<1){
 number.dataset.count=Math.round(initial+(value-initial)*(1-(1-f)**3))
 requestAnimationFrame(animate)
 }else delete number.dataset.count
 }
 requestAnimationFrame(animate)
 }
 new MutationObserver(sample).observe(number,{childList:true});sample()
 const group=['other','student','removed'][i]
 card.tabIndex=0;card.role='button';card.title='View '+(i===0?'admins and parents':card.innerText.trim().split('\n')[0])
 card.onclick=()=>{switchView('users');$('campus').value='';document.querySelector('[data-scope="'+group+'"]').click()}
 card.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();card.click()}}
 })
 frame.addEventListener('load',attach)
 const reveal=new IntersectionObserver(rows=>rows.forEach(r=>{
 if(!r.isIntersecting)return
 reveal.unobserve(r.target)
 if(!document.body.classList.contains('stillUI'))r.target.animate([{opacity:.35,translate:'0 10px'},{opacity:1,translate:'0 0'}],{duration:280,easing:'ease-out'})
 }))
 for(const item of document.querySelectorAll('#overviewGrid>section,.quick,#activity'))reveal.observe(item)
 const tiles=$('records')
 new MutationObserver(()=>{
 if(document.body.classList.contains('stillUI'))return
 Array.from(tiles.children).slice(0,10).forEach((tile,index)=>tile.animate([{opacity:.45,translate:'0 6px'},{opacity:1,translate:'0 0'}],{duration:205,delay:index*12,easing:'ease-out'}))
 }).observe(tiles,{childList:true})
 ambient()
}
attach()
document.addEventListener('pointermove',e=>{
 if(e.pointerType!=='mouse'||document.body.classList.contains('stillUI'))return
 const card=e.target.closest('.node,#records>div,#view-dashboard .glass-card,.quick button')
 if(!card)return
 const box=card.getBoundingClientRect()
 card.style.setProperty('--mx',e.clientX-box.left+'px');card.style.setProperty('--my',e.clientY-box.top+'px')
})


// Dashboard summaries and the private administrator inbox
let inboxRows=[],revision=-1,students=[],lastLoad=0,loading=false,checking=false,source='Connecting to Twilio…'
const seenKey='orchestrixSeen:'+(document.getElementById('displayName')?.textContent || 'hub')
async function familyGet(endpoint){
 const response=await fetch('/family/'+endpoint,{cache:'no-store',headers:{Authorization:'Bearer '+localStorage.getItem('admin_token')}})
 if(!response.ok)throw Error('Unable to load '+endpoint)
 return response.json()
}
function drawPerformance(){
 const student=$('studentChart').value
 const list=students.filter(s=>!student||String(s.id)===student)
 const plot=$('scores')
 plot.replaceChildren()
 for(const key of ['marks','attendance','overall']){
 const data=list.map(s=>s[key]).filter(Number.isFinite)
 const score=data.length?data.reduce((a,b)=>a+b,0)/data.length:null
 const row=document.createElement('div')
 row.className='score'
 row.innerHTML='<div><b></b><strong></strong></div><meter min="0" max="100"></meter><small></small>'
 const label=key[0].toUpperCase()+key.slice(1)
 row.querySelector('b').textContent=label
 row.querySelector('strong').textContent=score===null?'No data':score.toFixed(1)+'%'
 const gauge=row.querySelector('meter')
 gauge.setAttribute('aria-label',label)
 gauge.value=score??0;gauge.hidden=score===null
 row.querySelector('small').textContent=student?'':data.length+' of '+list.length+' students'
 plot.append(row)
 }
}
async function performanceData(){
 if(loading)return
 loading=true
 try{
 const data=await familyGet('performance')
 students=data.students
 const select=$('studentChart'),value=select.value
 select.replaceChildren(new Option('All active students',''),...students.map(s=>new Option(s.name+' · '+s.id,s.id)))
 if(students.some(s=>String(s.id)===value))select.value=value
 drawPerformance()
 $('chartInfo').textContent='Overall averages marks and attendance equally. Late days count as attended. Missing scores are excluded.'
 lastLoad=Date.now()
 }catch{
 $('chartInfo').textContent='Data unavailable or out of date. Retrying…'
 }finally{loading=false}
}
function showInbox(){
 $('about').textContent=source
 const rows=inboxRows.map(([id,stamp,kind,detail])=>({text:new Date(stamp*1000).toLocaleString()+' · '+kind+'\n'+detail,level:kind==='Needs review'?'error':kind==='WhatsApp'?'ok':'info'}))
 timeline($('history'),rows)
 if(!rows.length)$('history').textContent='New profile changes, marks, attendance updates and parent messages will appear here.'
 if(rows.length)localStorage.setItem(seenKey,String(inboxRows[0][0]))
 $('bell').classList.remove('unread')
}
async function checkInbox(){
 if(hub||checking||document.hidden)return
 checking=true
 try{
 const dto=await familyGet('inbox')
 const diff=inboxRows[0]?.[0]!==dto.events[0]?.[0]
 inboxRows=dto.events
 source=dto.connection+' · '+(dto.school?(dto.enabled?'School WhatsApp · ending 5042':'School WhatsApp disabled'):dto.verified+' verified student pairings')
 if(panel.open&&selected<0){if(diff)showInbox();else $('about').textContent=source}
 else $('bell').classList.toggle('unread',(inboxRows[0]?.[0]||0)>Number(localStorage.getItem(seenKey)||0))
 if(dto.revision!==revision||Date.now()-lastLoad>60000){
 revision=dto.revision
 await performanceData()
 }
 }catch{source='Inbox unavailable. Retrying…';if(panel.open&&selected<0)$('about').textContent=source}
 finally{checking=false}
}
if(!hub){
 $('analytics').innerHTML='<small class="over">ALL RECORDED DATES</small><h3>Student performance</h3><select aria-label="Select student for performance" id="studentChart"><option>Loading records…</option></select><div id="scores" aria-live="polite"></div><p id="chartInfo"></p>'
 $('studentChart').onchange=drawPerformance
 $('bell').title='Student changes and parent WhatsApp messages'
 $('bell').setAttribute('aria-label','Student and WhatsApp notifications')
 $('bell').onclick=()=>{detail(-1);showInbox();checkInbox()}
 checkInbox()
 setInterval(checkInbox,8000)
 document.addEventListener('visibilitychange',checkInbox)
 window.addEventListener('orchestrixChange',()=>{lastLoad=0;checkInbox()})
}


