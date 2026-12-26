import urllib.request, urllib.error, json

req = urllib.request.Request(
    'http://127.0.0.1:8000/admissions-kiosk/workflow/complete',
    method='POST',
    data=json.dumps({
        'user_id': 2,
        'student_name': 'Test',
        'parent_phone': '+919398885042',
        'simulated_answers': ['A', 'B', 'C', 'A', 'B'],
        'delivery_mode': 'secure_link'
    }).encode(),
    headers={'Content-Type': 'application/json'}
)

try:
    response = urllib.request.urlopen(req)
    print("Success:")
    print(json.dumps(json.loads(response.read().decode()), indent=2))
except urllib.error.HTTPError as e:
    print(f"Error {e.code}:")
    try:
        print(json.dumps(json.loads(e.read().decode()), indent=2))
    except json.JSONDecodeError:
        print(e.read().decode())
