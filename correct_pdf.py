import os,time
from app.api import family as f
from twilio.rest import Client
from datetime import datetime, timezone
phone=f.school_phone()
assert phone=='+919398885042'
client=Client(os.environ['TWILIO_ACCOUNT_SID'],os.environ['TWILIO_AUTH_TOKEN'])
sender='whatsapp:'+os.environ['TWILIO_WHATSAPP_NUMBER'].split(':')[-1]
dest='whatsapp:'+phone
q='Nikhil summary pdf'
msgs=client.messages.list(from_=dest,to=sender,limit=15)
msg=next((m for m in msgs if (m.body or '').lower().strip()==q.lower() and m.direction=='inbound'),None)
if not msg or (datetime.now(timezone.utc)-msg.date_created).total_seconds()>86000:
    raise SystemExit('No recent matching inbound request')
out=client.messages.list(from_=sender,to=dest,limit=15)
if any(m.date_created>=msg.date_created and int(m.num_media or 0)>0 for m in out):
    raise SystemExit('Already answered')
body=f.roster_answer(q)
assert body.startswith(b'%PDF')
with f.store() as db:
    if not db.execute('insert or ignore into processed values(?,?)',('corrected-'+msg.sid,int(time.time()))).rowcount:
        raise SystemExit('Correction already attempted')
assert f.school_phone()==phone
sent=f.deliver(body,client,sender,dest,lambda:'whatsapp:'+str(f.school_phone()))
for i in range(8):
    if sent.status in ['delivered','read','failed','undelivered']:break
    time.sleep(2)
    sent=client.messages(sent.sid).fetch()
print('Twilio:',sent.status,sent.error_code)
f.notice('WhatsApp','Summary PDF · ending 5042 · '+sent.status)


