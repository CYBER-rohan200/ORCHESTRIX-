from unittest.mock import patch,Mock
from tempfile import TemporaryDirectory
from pathlib import Path
from types import SimpleNamespace
from datetime import datetime,timezone
from app.api import family as f,hub
from whatsapp_service import LOCKED_WHATSAPP_TO as phone
import time
def check():
    with TemporaryDirectory() as tmp,patch.object(f,'DB',Path(tmp)/'test.db'):
        f.init()
        with f.store() as db:
            db.execute('insert into school_route values(1,?,1,0)',(phone,))
        m=SimpleNamespace(direction='inbound',from_='whatsapp:+15550000001',to='whatsapp:+15550000002',body='All students',sid='test',date_created=datetime.now(timezone.utc))
        c=Mock()
        f.process(m,c,m.to)
        c.messages.create.assert_not_called()
        m.from_='whatsapp:'+phone
        m.sid='approved'
        f.process(m,c,m.to)
        c.messages.create.assert_called_once()
        assert c.messages.create.call_args.kwargs['to']==m.from_
        assert '30 students' in c.messages.create.call_args.kwargs['body']
        assert '2/2' in f.roster_answer('all students page 2')
        row=next(iter(f.load().values()))
        assert row['name'] in f.roster_answer('attendance ID '+str(row['id']))
        assert hub.summary(row)['recipients']==[phone]
        m.body='STOP';m.sid='stop';f.process(m,c,m.to)
        assert not hub.summary(row)['recipients']
        print('Verified roster, paging, single student answers, restricted routing and stop with mock Twilio')
if __name__=='__main__':
    assert phone=='+919398885042'
    check()
    f.init()
    with f.store() as db:
        db.execute('insert into school_route values (1,?,1,?)',(phone,time.time()))
    print('School route active:',f.school_phone()==phone)

