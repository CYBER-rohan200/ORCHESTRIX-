from types import SimpleNamespace as NS
from unittest.mock import Mock,patch
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime,timezone
from app.api import family as f
def run():
 with TemporaryDirectory() as tmp,patch.object(f,'DB',Path(tmp)/'test.db'):
    f.init()
    u=dict(id=2,name='Test student',username='test',days=[dict(date='2024-01-01',status='LATE'),dict(date='2024-01-02',status='ABSENT')],results=[dict(submission_date='2024-01-01',subject='Math',marks=80)],school_id=1)
    assert '50.0%' in f.answer(u,'Attendance?')
    assert '80.0%' in f.answer(u,'math marks')
    assert 'school for review' in f.answer(u,'bus route?')
    client=Mock()
    msg=NS(from_='whatsapp:+15550101010',sid='a',direction='inbound',date_created=datetime.now(timezone.utc),body='marks',to='whatsapp:+15550101011')
    f.process(msg,client,msg.to)
    client.messages.create.assert_not_called()
    with f.store() as db:
        db.execute('INSERT INTO pairing VALUES(?,?,?,?)',('+15550101010',2,1,0))
    with patch.object(f,'active_link',return_value=True),patch.object(f,'load',return_value={2:u}) as reader:
        msg.sid='b'
        client.messages.create.return_value.status='queued'
        f.process(msg,client,msg.to)
        f.process(msg,client,msg.to)
        reader.assert_called_once_with(2)
        client.messages.create.assert_called_once()
        assert client.messages.create.call_args.kwargs['to']==msg.from_
        assert f.snapshot()[0]['overall']==65
        f.invalidate()
        u['results'][0]['marks']=90
        assert f.snapshot()[0]['overall']==70
        assert '80.0% → 90.0%' in f.inbox()['events'][0][3]
    print('Family inbox, scoped replies, deduplication, charts and change tracking passed')
if __name__=='__main__':run()


