import os,time
from app.api import family as f
from twilio.rest import Client
from datetime import datetime, timezone
phone=f.school_phone()
assert phone=='+919398885042'
client=Client(os.environ['TWILIO_ACCOUNT_SID'],os.environ['TWILIO_AUTH_TOKEN'])
sender='whatsapp:'+os.environ['TWILIO_WHATSAPP_NUMBER'].split(':')[-1]
dest='whatsapp:'+phone
q='Give me attendance of nikhil'
msgs=client.messages.list(from_=dest,to=sender,limit=15)
msg=next((m for m in msgs if (m.body or '').lower().strip()==q.lower() and m.direction=='inbound'),None)
if not msg or (datetime.now(timezone.utc)-msg.date_created).total_seconds()>86000:
    raise SystemExit('No recent matching inbound request')
out=client.messages.list(from_=sender,to=dest,limit=15)
if any(m.date_created>=msg.date_created and 'nikhil' in (m.body or '').lower() and 'attendance:' in m.body.lower() for m in out):
    raise SystemExit('Already answered')
body=f.roster_answer(q)
assert 'nikhil' in body.lower() and 'Attendance:' in body and 'Last record' in body
with f.store() as db:
    if not db.execute('insert or ignore into processed values(?,?)',('corrected-'+msg.sid,int(time.time()))).rowcount:
        raise SystemExit('Correction already attempted')
assert f.school_phone()==phone
sent=client.messages.create(to=dest,from_=sender,body=body)
for i in range(8):
    if sent.status in ['delivered','read','failed','undelivered']:break
    time.sleep(2)
    sent=client.messages(sent.sid).fetch()
print('Twilio:',sent.status,sent.error_code)
f.notice('WhatsApp','Attendance correction · ending 5042 · '+sent.status)

