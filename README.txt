EDIXA ALL FEATURES + HOST-ONLY ATTENDANCE + TAB VISIBILITY

FEATURES
WebRTC video calls, mic and camera on/off, screen share, live chat,
host/attendee rooms, attendee join/exit alerts, attendee tab hidden/active
alerts, attendance status and 3-second refresh, attendance CSV export.

RENDER DEPLOY
1. Back up your current EDIXA repository before replacing files.
2. Upload main.py, index.html, requirements.txt, Procfile to GitHub.
3. Render Build Command: pip install -r requirements.txt
4. Render Start Command: gunicorn --workers 1 --threads 20 --bind 0.0.0.0:$PORT main:app
5. Render Environment: Set SECRET_KEY to a long random secret, stable across deploys.
6. Deploy latest commit.
7. Host selects Host; attendees select Attendee.
9. Use HTTPS for camera/mic and screen share.

LOCAL
pip install -r requirements.txt
Set SECRET_KEY environment variable, then python main.py
Open http://localhost:5000

LIMITATIONS
Prototype, not production-ready. No PIN or real authentication: anyone can choose Host role.
Attendance is hidden from Attendee role and role-based API sessions restrict
attendee requests, but THIS IS NOT SECURE ACCESS CONTROL.
Add verified host accounts before using with real attendees.
Rooms and attendance stored in memory and reset on restart. Use one worker.
No persistent database. STUN-only WebRTC can fail behind strict NAT/firewalls;
a TURN server is needed for reliable cross-network calling. Small rooms only.
Tab visibility does not identify other apps or prove attendee misconduct.
Browser close/disconnect detection may be delayed. Phone-to-laptop not tested.
Attendees must be informed of activity monitoring. Do not use sensitive data.

AUTO CLASS CODE:
1. Select Host role.
2. Click Generate Class Code. A random six-character code appears in Room.
3. Share code with attendees. Attendees enter it in Room and click Join.
4. Host clicks Join using the same code.
Class codes are stored in memory and expire when the server restarts.
Anyone can choose Host role in this no-PIN prototype; not secure for real classes.

FIRST ACCOUNT HOST - LOGIN UPDATE
- The first registered username/password becomes Host automatically.
- Every subsequent registration becomes Attendee automatically.
- Host alone can generate class codes and view attendance/CSV.
- No host PIN; use the account password to log in.
- SQLite account data is stored in EDIXA_DB_PATH (default edixa_users.sqlite3).
- IMPORTANT: Render ephemeral filesystem may erase accounts on redeploy/restart.
  Configure persistent disk and EDIXA_DB_PATH to its mounted path, or use
  a managed database before public use. Do NOT rely on first-account claim
  in an unprotected public deployment: whoever registers first becomes host.
- Set a stable SECRET_KEY in Render Environment.
- Register host privately before sharing the public URL.
- No email verification, rate limiting, password reset, or hardened auth yet.

GUEST ACCESS
- Enter a display name in Username and click Continue as Guest.
- Guest needs a valid host-generated class code to join.
- Guest can use video, microphone, screen sharing, and live chat.
- Guest cannot generate codes or access host attendance/CSV.
- Guest session is temporary; logout or browser session expiry ends access.
- Guests are included in attendance as role Guest, and tab visibility alerts.
- Guest identity is NOT verified; do not use for sensitive classes.

SCREEN SHARING APPROVAL
- Host can screen-share immediately.
- Attendee/Guest Share Screen button sends a request to the host.
- Host sees Approve/Reject buttons in Host Attendance panel.
- On approval, attendee/guest is prompted by browser to select a screen.
- Host can send Stop share to revoke; user can stop locally.
- If host is absent, the request remains pending and sharing does not start.
- IMPORTANT: This is application-level UI approval, NOT a secure media-level
  authorization boundary. A modified client can bypass the UI and send WebRTC
  tracks. Production enforcement needs an authenticated media server/SFU.

AUTOMATIC ROLE MIGRATION
- On app startup, existing SQLite users.role values are updated:
  teacher -> host, student -> attendee. Guest remains guest.
- Migration is idempotent; repeated deployments are safe.
- Existing login sessions refresh role from the users database on requests.
- Keep the same EDIXA_DB_PATH and persistent database to retain accounts.
- Back up the SQLite database before deploying.
- If your Render service has no persistent disk, accounts may reset on restart.

ROOM CREATOR IS HOST (LATEST BEHAVIOR)
- ANY registered account or Guest can click Generate Class Code.
- The person/session creating a room is the Host for THAT room only.
- Everyone else joining that code is Attendee (or Guest).
- Host can see attendance/CSV and approve screen-sharing for that room.
- Old account roles do NOT grant Host access. Role is assigned per room.
- Room creator must remain in the same login/guest session.
- Room ownership and codes are memory-only; server restart resets both.
- Earlier first-account Host rule has been superseded.

SCREEN SHARE APPROVAL BUG FIX
1. Attendee/Guest clicks Share Screen (sends request).
2. Host clicks Approve.
3. Attendee/Guest sees Start Screen Share button.
4. Attendee/Guest clicks it and chooses the screen in browser prompt.
The browser requires a fresh user gesture for getDisplayMedia().
This fixes the automatic-capture-after-WebSocket-approval issue.
Desktop HTTPS browser recommended; mobile screen capture may not be supported.

SCREEN SHARE FIX V2
- Approval now shows a separate, prominent Start Approved Screen Share button.
- User clicks it directly to trigger browser capture permission.
- Local screen preview and visible error messages added.
- If getDisplayMedia is missing (common on Android browsers), the app explains
  the limitation instead of showing only an approval tick.
- Test on desktop Chrome/Edge over HTTPS first.
