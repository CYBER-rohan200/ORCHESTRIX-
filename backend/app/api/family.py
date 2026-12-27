"""Local family inbox. Access is granted per student, never by the demo group alone."""
import asyncio
from app.services.format_router import intent,student_reply,document,deliver
import json
import logging
import os
import re
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from twilio.request_validator import RequestValidator
from twilio.rest import Client
from twilio.http.http_client import TwilioHttpClient

from app.api.students import require_admin
from app.services.hub_data import load, summarize, percent, describe
from db import supabase

router=APIRouter()
DB=Path(__file__).resolve().parents[2]/'data'/'family.sqlite3'
CLOUD = os.getenv('RENDER') == 'true'
logger=logging.getLogger(__name__)
status='Connecting'
wake=threading.Event()
refresh=threading.Event()
mutex=threading.Lock()
cache=None
changed=0

@contextmanager
def store():
    con=sqlite3.connect(DB,timeout=5)
    try:
        with con:
            yield con
    finally:
        con.close()

def init():
    with store() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS feed(id INTEGER PRIMARY KEY AUTOINCREMENT, stamp INTEGER, kind TEXT, detail TEXT);
        CREATE TABLE IF NOT EXISTS pairing(phone TEXT, student INTEGER, parent INTEGER, valid REAL, PRIMARY KEY(phone,student));
        CREATE TABLE IF NOT EXISTS processed(sid TEXT PRIMARY KEY, stamp INTEGER);
        CREATE TABLE IF NOT EXISTS school_route(singleton INTEGER PRIMARY KEY CHECK(singleton=1), phone TEXT, enabled INTEGER, valid REAL);
        CREATE TABLE IF NOT EXISTS baseline(id INTEGER PRIMARY KEY, snapshot TEXT);
        """)

def notice(kind,detail):
    with store() as db:
        db.execute('INSERT INTO feed(stamp,kind,detail) VALUES(?,?,?)',(int(time.time()),kind,detail[:2000]))
        db.execute('DELETE FROM feed WHERE stamp<? OR id <= (SELECT max(id)-500 FROM feed)',(time.time()-30*86400,))

def invalidate():
    global changed
    changed+=1
    refresh.set()

@router.get('/family/inbox',dependencies=[Depends(require_admin)])
def inbox():
    with store() as db:
        rows=db.execute('SELECT id,stamp,kind,detail FROM feed ORDER BY id DESC LIMIT 100').fetchall()
        count=db.execute('SELECT count(*) FROM pairing').fetchone()[0]
    return {'school':school_route() is not None,'enabled':bool(school_phone()),'events':rows,'connection':status,'verified':count,'revision':changed}

def snapshot():
    global cache
    with mutex:
        if cache and cache[0]==changed and time.monotonic()-cache[1]<55:
            return cache[2]
        version=changed
        roster=load()
        result=[]
        updates=[]
        with store() as db:
            old=dict(db.execute('SELECT id,snapshot FROM baseline'))
        for sid,u in roster.items():
            s=summarize(u)
            m,a=s['marks'],s['attendance']
            overall=(a+m)/2 if m is not None and a is not None else None
            row=dict(id=sid,name=u['name'],marks=m,attendance=a,overall=overall)
            result.append(row)
            record=[u['username'],u['name'],u['school_id'],m,a,len(s['results']),len(s['days'])]
            if sid in old:
                before=json.loads(old[sid])
                diffs=[]
                if before[:3]!=record[:3]:
                    diffs.append('Profile changed')
                for idx,label in [(3,'Marks'),(4,'Attendance')]:
                    if before[idx]!=record[idx] or before[idx+2]!=record[idx+2]:
                        diffs.append(f'{label} {percent(before[idx])} → {percent(record[idx])}')
                if diffs:
                    notice('Performance',u['name']+' · '+' · '.join(diffs))
            updates.append((sid,json.dumps(record)))
        with store() as db:
            db.executemany('INSERT OR REPLACE INTO baseline VALUES(?,?)',updates)
        cache=(version,time.monotonic(),result)
        return result

@router.get('/family/performance',dependencies=[Depends(require_admin)])
def performance():
    try:
        return {'students':snapshot()}
    except Exception:
        raise HTTPException(503,'Student data unavailable. Please retry.')

def active_link(parent,student):
    link=supabase.table('parent_student_link').select('student_id').eq('parent_id',parent).eq('student_id',student).execute().data
    if not link:
        return False
    return bool(supabase.table('users').select('id').eq('role','parent').eq('id',parent).eq('is_active',True).execute().data)

def answer(u,question):
    q=question.casefold()
    end=datetime.now(timezone(timedelta(hours=5,minutes=30))).date()
    start=''
    if 'yesterday' in q:
        start=str(end-timedelta(days=1))
        end=start
    elif 'today' in q:
        start=str(end)
    elif 'this month' in q:
        start=str(end.replace(day=1))
    elif 'this week' in q:
        start=str(end-timedelta(days=end.weekday()))
    elif 'last week' in q:
        monday=end-timedelta(days=end.weekday())
        start=str(monday-timedelta(days=7))
        end=str(monday-timedelta(days=1))
    else:
        last=re.search(r'last (\d{1,3}) days',q)
        if last:
            start=str(end-timedelta(days=max(0,int(last.group(1))-1)))
    s=summarize(u,start,str(end))
    prefix=u['name']+(' · '+start+' to '+str(end) if start else '')+'\n'
    aliases={'math':'mathematics','maths':'mathematics','cs':'computer science'}
    words=set(re.findall('[a-z]+',q))
    requested=[k for k in s['subjects'] if k.lower() in q or any(aliases.get(w)==k.lower() for w in words)]
    lines=[]
    if re.search(r'absen|attend|attand|attence|attendence|late|present|missed|came to school|days off',q):
        lines.append(describe(s).splitlines()[0])
        if s['days']:
            day=s['days'][-1]
            lines.append(f"Last record {day['date']} · {day['status']}")
            if re.search('absen|missed',q):
                lines.append('Recent absences: '+(', '.join(d['date'] for d in s['days'] if d['status']=='ABSENT')[-118:] or 'none'))
    if requested or re.search('subject|mark|score|grade|exam|test|result',q):
        lines.append(describe(s).splitlines()[1])
        lines.extend(k+' · '+percent(s['subjects'][k]) for k in (requested or list(s['subjects']))[:12])
        rows=[r for r in s['results'] if not requested or r['subject'] in requested]
        if rows:
            last=rows[-1]
            lines.append(f"Latest {last['subject']} · {last['marks']}/100 on {(last['submission_date'] or '')[:10]}")
    if re.search('overall|summary|progress|performance|improv|study|weak|strong|plan|best|worst',q) or (not lines and re.search('how is|doing|details|information',q)):
        lines.append(describe(s))
        if s['subjects']:
            pairs=sorted(s['subjects'].items(),key=lambda r:r[1])
            lines.append('Strongest recorded subject: '+pairs[-1][0]+' '+percent(pairs[-1][1]))
            if len(pairs)>1:
                lines.append('Focus on '+pairs[0][0]+' ('+percent(pairs[0][1])+'). Review missed questions and practise for 15 minutes daily.')
    if not lines:
        return prefix+describe(s)+'\nAsk about grades, subjects or attendance for more detail.'
    return (prefix+'\n'.join(dict.fromkeys('\n'.join(lines).splitlines())))[:1450]

def school_route():
    if CLOUD:
        from whatsapp_service import LOCKED_WHATSAPP_TO
        rows = supabase.table('school_whatsapp_route').select('enabled,valid').eq('id',1).execute().data
        if not rows:
            return LOCKED_WHATSAPP_TO, False, 0
        return LOCKED_WHATSAPP_TO, rows[0]['enabled'], float(rows[0]['valid'])
    with store() as db:
        return db.execute('SELECT phone,enabled,valid FROM school_route WHERE singleton=1').fetchone()

def disable_school():
    if CLOUD:
        supabase.table('school_whatsapp_route').update({'enabled':False}).eq('id',1).execute()
    with store() as db:
        db.execute('UPDATE school_route SET enabled=0')

def school_phone():
    route=school_route()
    return route[0] if route and route[1] else None

def roster_answer(question):
    q=' '.join(re.findall(r'\w+',question.casefold().replace('_',' ')))
    roster=load()
    if not roster:
        return 'No active students.'
    normalized=lambda s:' '.join(re.findall(r'\w+',s.casefold().replace('_',' ')))
    ids=set(re.findall(r'(?:\bid\s*[:#-]?\s*|#)(\d+)\b',question.lower()))
    words=set(q.split())
    exact,partial=[],[]
    for u in roster.values():
        names={normalized(n) for n in (u['name'],u['username']) if n}
        if any(' '+n+' ' in ' '+q+' ' for n in names if n and ' ' in n):
            exact.append(u)
        if any(part in words for n in names for part in n.split() if len(part)>1):
            partial.append(u)
    matches=exact or partial
    if ids:
        by_id=[u for u in roster.values() if str(u['id']) in ids]
        if len(ids)!=1 or not by_id or (matches and by_id[0] not in matches):
            return 'Please check the student name and ID, then send your question with one matching ID.'
        matches=by_id
    if len(matches)>1:
        choices='\n'.join(f"{u['name']} · ID {u['id']}" for u in matches[:8])
        return 'Which student do you mean? Please repeat your question with the student ID.\n'+choices
    if matches:
        return student_reply(matches[0],question,answer)
    if re.search(r'\b(all|roster|class|everyone|school|students)\b',q):
        lines=[]
        for u in sorted(roster.values(),key=lambda u:u['id']):
            s=summarize(u)
            fmt=lambda v:'—' if v is None else percent(v)
            lines.append(f"#{u['id']} {u['username'][:18]} · {fmt(s['marks'])} / {fmt(s['attendance'])}")
        if intent(question)[0]:
            return document('Active students', ['ID and name  /  Average marks  /  Attendance']+lines)
        page=re.search(r'\bpage (\d+)',q)
        index=int(page[1])-1 if page else 0
        pages=(len(lines)+24)//25
        if not 0<=index<pages:
            return f'Choose a page from 1 to {pages}.'
        return (f"ORCHESTRIX · {len(lines)} students · {index+1}/{pages}\nMarks / Attendance\n"+
                '\n'.join(lines[index*25:index*25+25])+
                (f'\nSend “all students page {index+2}” for more.' if index+1<pages else ''))
    return 'Send “all students” for the roster or include a first name or student ID with your question about attendance, marks or progress.'

def voice_question(msg, client):
    if not int(getattr(msg, 'num_media', 0) or 0):
        return ''
    from asyncio import run
    from app.services.voice_whatsapp.service import voice_whatsapp_service

    for media in client.messages(msg.sid).media.list(limit=10):
        if (media.content_type or '').startswith('audio/'):
            url = 'https://api.twilio.com' + media.uri.removesuffix('.json')
            return run(voice_whatsapp_service.transcribe_twilio_media(url))
    return None

def process(msg,client,number):
    sender=msg.from_ or ''
    if msg.direction!='inbound' or msg.to!=number or not re.fullmatch(r'whatsapp:\+[1-9]\d{7,14}',sender):
        return
    phone=sender.split(':')[1]
    body=(msg.body or '').strip()
    if CLOUD:
        from whatsapp_service import LOCKED_WHATSAPP_TO
        if phone != LOCKED_WHATSAPP_TO:
            return
        receipt = supabase.table('school_whatsapp_receipts').upsert(
            {'sid':msg.sid}, on_conflict='sid', ignore_duplicates=True
        ).execute()
        if not receipt.data:
            return
    with store() as db:
        if not db.execute('INSERT OR IGNORE INTO processed VALUES(?,?)',(msg.sid,int(time.time()))).rowcount:
            return
        links=db.execute('SELECT parent,student FROM pairing WHERE phone=? AND valid<=?',(phone,msg.date_created.timestamp())).fetchall()
    mask='••••'+phone[-4:]
    notice('WhatsApp',mask+' · '+(body or '[Attachment]'))
    route=school_route()
    if route:
        if phone!=route[0] or not route[1] or msg.date_created.timestamp()<route[2]:
            notice('Needs review',mask+' · Restricted destination. No records sent.')
            return
        try:
            body = body or voice_question(msg, client)
            if body is None:
                client.messages.create(from_=number,to=sender,body='I could not transcribe that attachment. Please type your question.')
                return
            if body.casefold() in {'stop','unsubscribe','cancel','quit','end'}:
                disable_school()
                notice('WhatsApp',mask+' · School replies disabled.')
                return
            reply=roster_answer(body)
            if school_phone()!=phone:
                return
            sent=deliver(reply,client,number,sender,lambda:'whatsapp:'+str(school_phone()))
            if not sent:
                return
            if isinstance(reply,bytes):
                mask+=' · PDF'
            notice('Reply submitted',mask+' · '+str(sent.status))
        except Exception as exc:
            notice('Needs review',mask+' · Check Twilio before retrying. '+type(exc).__name__)
        return
    if not links:
        notice('Needs review',mask+' · No verified pairing. No student information sent.')
        return
    try:
        body = body or voice_question(msg, client)
        if body is None:
            client.messages.create(from_=number,to=sender,body='I could not transcribe that attachment. Please type your question.')
            return
        if body.lower() in {'stop','unsubscribe','cancel','quit','end'}:
            with store() as db:
                db.execute('DELETE FROM pairing WHERE phone=?',(phone,))
            notice('WhatsApp',mask+' · Automatic replies disabled.')
            return
        matches=[]
        for parent,sid in links:
            if active_link(parent,sid):
                u=load(sid).get(sid)
                if u:
                    matches.append(u)
        if not matches:
            notice('Needs review',mask+' · Inactive or missing link. No reply sent.')
            return
        if len(matches)>1:
            matches=[u for u in matches if any(n.casefold() in body.casefold() for n in (u['name'],u['username']) if n)]
        reply=answer(matches[0],body) if len(matches)==1 else 'Please include the full student name in your question.'
        if len(matches)==1:
            with store() as db:
                if not db.execute('SELECT 1 FROM pairing WHERE phone=? AND student=? AND valid<=?',(phone,matches[0]['id'],msg.date_created.timestamp())).fetchone():
                    return
        sent=client.messages.create(from_=number,to=sender,body=reply)
        notice('Reply submitted',mask+' · '+str(sent.status)+' · '+reply)
    except Exception as exc:
        notice('Needs review',mask+' · Reply could not be confirmed. Check Twilio before replying. '+type(exc).__name__)

def listen(stop):
    global status
    sid=os.getenv('TWILIO_ACCOUNT_SID')
    token=os.getenv('TWILIO_AUTH_TOKEN')
    number='whatsapp:'+(os.getenv('TWILIO_WHATSAPP_NUMBER') or '').split(':')[-1]
    if not sid or not token or number=='whatsapp:' or os.getenv('FAMILY_INBOX','on')=='off':
        status='Inbox disabled'
        return
    client=Client(sid,token,http_client=TwilioHttpClient(timeout=8))
    cursor=datetime.now(timezone.utc)
    while not stop.is_set():
        try:
            batch=[]
            for m in client.messages.stream(to=number,page_size=20):
                if not m.date_created or m.date_created<cursor:
                    break
                batch.append(m)
            for m in reversed(batch):
                process(m,client,number)
            if batch:
                cursor=max(cursor,batch[0].date_created-timedelta(seconds=20))
            status='Twilio inbox connected'
            wake.wait(7)
        except Exception as exc:
            status='Twilio unavailable · retrying'
            logger.warning('Inbox check failed: %s',type(exc).__name__)
            wake.wait(30)
        wake.clear()

def handle_inbound(message_sid, number):
    try:
        client = Client(os.environ['TWILIO_ACCOUNT_SID'], os.environ['TWILIO_AUTH_TOKEN'],
                        http_client=TwilioHttpClient(timeout=8))
        message = client.messages(message_sid).fetch()
        process(message, client, number)
    except Exception as exc:
        logger.error('WhatsApp inbound failed: %s', type(exc).__name__)
        notice('Needs review','WhatsApp inbound failed. Check Twilio and Supabase configuration.')

@router.post('/whatsapp-webhook')
async def incoming(request:Request, background:BackgroundTasks):
    token=os.getenv('TWILIO_AUTH_TOKEN')
    url=os.getenv('PUBLIC_BASE_URL','').rstrip('/')+'/whatsapp-webhook'
    form = await request.form()
    if not token or not RequestValidator(token).validate(url,form,request.headers.get('X-Twilio-Signature','')):
        raise HTTPException(403,'Invalid Twilio signature')
    number = 'whatsapp:' + os.getenv('TWILIO_WHATSAPP_NUMBER','').split(':')[-1]
    sid = form.get('MessageSid','')
    if (os.getenv('FAMILY_INBOX','on') == 'on' and form.get('To') == number
            and form.get('AccountSid') == os.getenv('TWILIO_ACCOUNT_SID')
            and re.fullmatch(r'(SM|MM)[a-fA-F0-9]{32}',sid)):
        background.add_task(handle_inbound, sid, number)
    wake.set()
    return Response('<Response/>',media_type='application/xml')

def install(app):
    app.include_router(router)
    stop=threading.Event()
    @app.on_event('startup')
    def boot():
        global status
        init()
        if CLOUD:
            status = 'Twilio webhook mode' if os.getenv('FAMILY_INBOX','on') == 'on' else 'Inbox disabled'
            return
        threading.Thread(target=listen,args=(stop,),daemon=True).start()
    @app.on_event('shutdown')
    def close():
        stop.set()
        wake.set()

    @app.middleware('http')
    async def changes(request,call_next):
        response=await call_next(request)
        path=request.url.path
        if path.startswith('/students') and request.method in {'POST','PUT','DELETE'} and 200<=response.status_code<300:
            invalidate()
            parts=path.strip('/').split('/')
            action={'POST':'Added','PUT':'Updated','DELETE':'Removed'}[request.method]
            target={'restore':'student restored','contact':'profile','marks':'marks','attendance':'attendance'}.get(parts[2] if len(parts)>2 else '','student')
            try:
                notice('Directory',('Restored student' if target=='student restored' else action+' '+target)+(' · ID '+parts[1] if len(parts)>1 else ''))
            except sqlite3.Error:
                logger.exception('Could not write change event')
        return response

