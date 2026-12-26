import requests
import json
import uuid
try:
    bin_id = str(uuid.uuid4())
    filename = 'test.pdf'
    with open('pdfs/learning_dna_certificates/test.pdf', 'rb') as f:
        resp = requests.post(f'https://filebin.net/{bin_id}/{filename}', data=f)
    print('filebin:', resp.status_code, resp.text)
    if resp.status_code == 201:
        print('Direct link:', f'https://filebin.net/{bin_id}/{filename}')
except Exception as e:
    print('filebin error:', e)
