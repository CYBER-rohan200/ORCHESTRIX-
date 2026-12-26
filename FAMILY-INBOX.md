# ORCHESTRIX family inbox

The bell displays recent student edits and Twilio WhatsApp questions while the local FastAPI service runs. The service polls Twilio about every seven seconds and the dashboard checks for notifications every eight seconds while visible. Only new inbound messages since server startup are processed. Do not rely on it for messages sent during downtime. Use one server worker. Set FAMILY_INBOX=off in the server environment to stop polling on restart.

## Enable a verified parent

1. Confirm the guardian’s identity, consent, phone ownership and relationship to the specific child outside WhatsApp. The demo parent account has broad links, so a database link alone does not grant access.
2. In Directory open the child’s Records and Profile. Note the student ID and linked parent ID.
3. On the trusted school computer, open PowerShell in fastapi_backend and run

       .\venv\Scripts\python.exe family_access.py

4. Enter the student ID and the parent’s international WhatsApp number including + and country code. Choose grant and enter the parent ID. Review the displayed student and last four digits. Confirm only after verifying the pairing. Use revoke for a changed phone number or withdrawn consent.
5. If using the Twilio sandbox the parent must join it first. Ask the parent to send a new message such as “How was attendance this month?” Watch the bell and confirm receipt on the parent’s device. Messages sent before verification are never replayed. STOP disables future replies for that number. Standard Twilio fees may apply.

Replies cover recorded grades, subjects, attendance, recent absence dates and basic study advice. For multiple verified children use a full name. Unsupported questions go to staff for review. A submitted reply is not proof of delivery. Check Twilio logs before resending anything.

## Operations

The academic source remains Supabase. The local data/family.sqlite3 file contains sensitive pairing data, message text, snapshots and processed message IDs. Restrict file access and keep it out of source control. The bell shows up to 40 recent events. Feed cleanup on insert keeps up to 500 entries and removes entries older than 30 days. Protect the school computer. Keep the server on localhost. The existing project’s demo authentication and administrator roles require a production security review before public deployment.

Use the dashboard selector for a single student or all active students. Each student's overall is the average of marks and attendance. Cohort scores average the student percentages with data for the selected metric. Late counts as attended. The chart reads all recorded dates. The academic snapshot refreshes after app changes and periodically while a dashboard is open.

