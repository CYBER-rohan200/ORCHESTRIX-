from app.api import family as f
from unittest.mock import patch,Mock
import pymupdf
rows=f.load()
with patch.object(f,'load',return_value=rows):
    pdf=f.roster_answer('Nikhil summary pdf')
    with pymupdf.open(stream=pdf,filetype='pdf') as doc:
        text=' '.join(page.get_text() for page in doc).casefold()
        assert 'nikhil' in text and 'attendance' in text and 'marks' in text
        print('Summary PDF verified',len(doc),'pages')
    assert 'Attendance:' in f.roster_answer('Give me attendance of nikhil')
    assert isinstance(f.roster_answer('Nikhil summary text only'),str)
    assert f.roster_answer('Nikhil attendance PDF').startswith(b'%PDF')
    assert f.intent('how many days away from school for Nikhil')[1]=='attendance'
    c=Mock()
    with patch('whatsapp_service.publish_pdf',return_value='https://example.org/sample.pdf'):
        f.deliver(pdf,c,'from','to',lambda:'to')
        assert 'media_url' in c.messages.create.call_args.kwargs and 'body' not in c.messages.create.call_args.kwargs
    print('Format and delivery checks passed')
