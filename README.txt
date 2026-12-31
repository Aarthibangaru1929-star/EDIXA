EDIXA Live Classroom - integrated demo

Features: teacher/student room, WebRTC video/audio, screen sharing, chat, join/exit alerts, tab visibility, attendance CSV.

Local: pip install -r requirements.txt
       uvicorn main:app --reload
Open http://127.0.0.1:8000

Render build: pip install -r requirements.txt
Render start: uvicorn main:app --host 0.0.0.0 --port $PORT

Teacher generates a six-digit code and joins first; students join the SAME PUBLIC URL and code.
Screen share requires a compatible browser and user permission. Mobile screen sharing may not be supported.
Attendance is session-only in server memory, and disappears when room empties, app restarts, or instance changes. Download CSV before leaving. Refresh attendance before CSV download.
Role selection is not authenticated; anyone can claim to be teacher. Do not use for real student records until authentication, secure persistence, and consent/privacy controls are implemented.
WebRTC uses a public STUN server only. Some network combinations need a TURN server; mesh calling does not scale well to large classes.
Tab visibility detects hidden/visible class tab only, not which other app was opened or whether a student is attentive.
This is a prototype, not a production-ready classroom service.
