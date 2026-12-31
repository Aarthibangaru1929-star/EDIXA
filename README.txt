EDIXA ALL-IN-ONE CLASSROOM - INTEGRATED PROTOTYPE

Includes:
- WebRTC peer-to-peer video calls, mic/camera toggles, screen sharing
- WebSocket live chat, student join/exit alerts and tab visibility alerts
- Teacher/student role selector (NOT authenticated)
- Attendance auto refresh every 3 seconds and CSV download

Local run:
1. Python 3.10+ recommended
2. pip install -r requirements.txt
3. python main.py
4. Visit http://localhost:5000 in your browser
5. Join same room from a second browser/device. For remote camera use HTTPS.

Render deployment (Web Service):
Build command: pip install -r requirements.txt
Start command: gunicorn --workers 1 --threads 20 --bind 0.0.0.0:$PORT main:app

IMPORTANT LIMITATIONS:
- Standalone prototype. BACK UP existing EDIXA files; do not overwrite them blindly.
- No secure login. Any user can select Teacher, read attendance, or download CSV.
- Attendance/chat/rooms stored only in memory; restart clears data.
- Use exactly ONE Gunicorn worker for in-memory rooms.
- WebRTC uses public STUN only. Some networks require a TURN relay for reliable video.
- WebRTC multi-peer mesh is for small demo rooms, not large classes.
- Browser permissions and secure HTTPS context required for camera and screen share.
- Tab visibility only reports when classroom tab is hidden; it cannot identify other apps.
- Unexpected disconnects may take time to register. End-to-end cross-device tests are still needed.
- This is NOT production-ready and should not be used with sensitive student data.
