from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from fastapi import HTTPException
from app.api import family as f, hub as h
def test_send():
 with TemporaryDirectory() as tmp,patch.object(f,'DB',Path(tmp)/'inbox.db'),patch.object(f,'active_link',return_value=True),patch('whatsapp_service.Client') as client:
    f.init()
    row=dict(id=2,name='Example',days=[dict(date='2025-02-01',status='ABSENT')],results=[])
    p='+15550101011'
    try:
        h.notify_parent(row,h.Approval(recipient=p,alert=h.summary(row)['alert']),False)
        raise AssertionError()
    except HTTPException as e:assert e.status_code==409
    client.assert_not_called()
    with f.store() as db:
        db.execute('INSERT INTO pairing VALUES(?,?,?,?)',(p,2,1,0))
    create=client.return_value.messages.create
    create.return_value.sid='dummy'
    create.return_value.status='queued'
    for attendance in (True,False):
        msg=h.summary(row)['attendance_text' if attendance else 'alert']
        assert 'Example' in msg
        h.notify_parent(row,h.Approval(recipient=p,alert=msg),attendance)
        assert create.call_args.kwargs['to']=='whatsapp:'+p
        assert create.call_args.kwargs['body']==msg
    assert create.call_count==2
    print('Twilio mock routing checks passed')
if __name__=='__main__':test_send()
