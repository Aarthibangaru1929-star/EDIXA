EDIXA ALL FEATURES + TEACHER-ONLY ATTENDANCE + TAB VISIBILITY

FEATURES
WebRTC video calls, mic and camera on/off, screen share, live chat,
teacher/student rooms, student join/exit alerts, student tab hidden/active
alerts, attendance status and 3-second refresh, attendance CSV export.

RENDER DEPLOY
1. Back up your current EDIXA repository before replacing files.
2. Upload main.py, index.html, requirements.txt, Procfile to GitHub.
3. Render Build Command: pip install -r requirements.txt
4. Render Start Command: gunicorn --workers 1 --threads 20 --bind 0.0.0.0:$PORT main:app
5. Render Environment: Set TEACHER_PIN to a strong private password.
6. Render Environment: Set SECRET_KEY to a long random secret, stable across deploys.
7. Deploy latest commit.
8. Teacher selects Teacher, unlocks with PIN; students select Student.
9. Use HTTPS for camera/mic and screen share.

LOCAL
pip install -r requirements.txt
Set TEACHER_PIN and SECRET_KEY environment variables, then python main.py
Open http://localhost:5000

LIMITATIONS
Prototype, not production-ready. Teacher PIN protects attendance API/CSV and
teacher websocket role, but is not a complete account/identity system.
Rooms and attendance stored in memory and reset on restart. Use one worker.
No persistent database. STUN-only WebRTC can fail behind strict NAT/firewalls;
a TURN server is needed for reliable cross-network calling. Small rooms only.
Tab visibility does not identify other apps or prove student misconduct.
Browser close/disconnect detection may be delayed. Phone-to-laptop not tested.
Students must be informed of activity monitoring. Do not use sensitive data.
