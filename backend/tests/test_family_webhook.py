from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi import FastAPI
from fastapi.testclient import TestClient
from twilio.request_validator import RequestValidator

from app.api import family
from whatsapp_service import LOCKED_WHATSAPP_TO


def test_cold_start_attendance(tmp_path, monkeypatch):
    url = 'https://example.org/whatsapp-webhook'
    token = 'test-only'
    number = 'whatsapp:+15550000002'
    account = 'AC' + '1' * 32
    sid = 'SM' + '2' * 32
    for key, value in dict(TWILIO_ACCOUNT_SID=account, TWILIO_AUTH_TOKEN=token,
                           TWILIO_WHATSAPP_NUMBER=number, FAMILY_INBOX='on',
                           PUBLIC_BASE_URL='https://example.org').items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(family, 'DB', tmp_path / 'test.sqlite3')
    monkeypatch.setattr(family, 'CLOUD', True)
    family.init()
    store = MagicMock()
    store.table.return_value.select.return_value.eq.return_value.execute.return_value.data = [
        dict(enabled=True, valid=0)]
    store.table.return_value.upsert.return_value.execute.side_effect = [
        SimpleNamespace(data=[{'sid':sid}]), SimpleNamespace(data=[])]
    monkeypatch.setattr(family, 'supabase', store)
    monkeypatch.setattr(family, 'load', lambda: {1:dict(id=1, name='Nikhil Test',
        username='nikhil_test', days=[dict(date='2025-01-01', status='PRESENT')], results=[])})
    twilio = MagicMock()
    monkeypatch.setattr(family, 'Client', lambda *args, **kwargs: twilio)
    message = SimpleNamespace(sid=sid, direction='inbound', to=number, from_='whatsapp:'+LOCKED_WHATSAPP_TO,
                              body='Send attendance of nikhil', date_created=datetime.now(timezone.utc))
    twilio.messages.return_value.fetch.return_value = message
    app = FastAPI()
    app.include_router(family.router)
    client = TestClient(app)
    data = dict(AccountSid=account, MessageSid=sid, To=number)
    assert client.post('/whatsapp-webhook', data=data).status_code == 403
    signature = RequestValidator(token).compute_signature(url, data)
    for _ in range(2):
        assert client.post('/whatsapp-webhook', data=data, headers={'X-Twilio-Signature':signature}).status_code == 200
    message.from_ = 'whatsapp:+15550000003'
    family.process(message, twilio, number)
    twilio.messages.create.assert_called_once()
    reply = twilio.messages.create.call_args.kwargs
    assert reply['to'] == 'whatsapp:'+LOCKED_WHATSAPP_TO
    assert 'Nikhil' in reply['body'] and '100.0%' in reply['body']
