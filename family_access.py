"""Local operator utility. Confirm the guardian relationship independently first."""
import re
from app.api.family import init,store,active_link,notice,time,supabase
from getpass import getpass

def main():
    init()
    sid=int(input('Student ID from Directory: '))
    phone=getpass('Verified parent WhatsApp number with + and country code: ').strip()
    if not re.fullmatch(r'\+[1-9]\d{7,14}',phone):
        raise SystemExit('Use an international phone number.')
    action=input('Type grant or revoke: ').strip()
    if action=='revoke':
        with store() as db:
            print('Pairings removed:',db.execute('DELETE FROM pairing WHERE phone=? AND student=?',(phone,sid)).rowcount)
        return
    if action!='grant':
        return
    parent=int(input('Linked parent ID from Records > Profile: '))
    if not active_link(parent,sid):
        raise SystemExit('No matching active parent link.')
    student=supabase.table('users').select('username').eq('id',sid).eq('role','student').eq('is_active',True).execute().data
    if not student:
        raise SystemExit('Student is not active.')
    print('This allows automatic academic replies for',student[0]['username'],'to WhatsApp ending',phone[-4:])
    if input('Type VERIFIED after checking consent and phone ownership: ')!='VERIFIED':
        return
    with store() as db:
        db.execute('INSERT OR REPLACE INTO pairing VALUES(?,?,?,?)',(phone,sid,parent,time.time()))
    notice('Directory','Verified WhatsApp pairing for student ID '+str(sid))
    print('Enabled for future messages.')
if __name__=='__main__':
    main()

