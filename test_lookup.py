from app.api import family as f
from unittest.mock import patch
students=f.load()
with patch.object(f,'load',return_value=students):
    q='Give me attendance of nikhil'
    r=f.roster_answer(q)
    assert 'Attendance:' in r and 'nikhil' in r.casefold(),r[:45]
    n=next(u for u in students.values() if u['name'] in r)
    assert f.roster_answer('attendance ID '+str(n['id']))==r
    assert 'Average marks' in f.roster_answer("Nikhil's marks?")
    assert 'Attendance:' in f.roster_answer('NIKHIL JOSHI attendance')
    assert 'check the student' in f.roster_answer('Nikhil attendance ID 99999')
    assert 'Which student' in f.roster_answer('Nikhil and Arjun attendance')
    students[-1]=dict(n,id=-1,name='Nikhil Example',username='nikhil_example')
    assert 'Which student' in f.roster_answer(q)
    assert f.roster_answer('attendance ID '+str(n['id']))==r
    print('Live lookup and ambiguity checks passed')

