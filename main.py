import csv
import io
import json
import os
import threading
from datetime import datetime, timezone
from flask import Flask, Response, jsonify, request, send_from_directory
from flask_sock import Sock

app = Flask(__name__)
sock = Sock(app)
lock = threading.RLock()
rooms = {}  # room -> {peer_id: {ws,name,role}}
records = {}  # room -> {peer_id: record}

def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')

def broadcast(room, data, exclude=None):
    message = json.dumps(data)
    with lock:
        recipients = [(pid, p['ws']) for pid,p in rooms.get(room, {}).items() if pid != exclude]
    for pid, ws in recipients:
        try:
            ws.send(message)
        except Exception:
            pass

@app.get('/')
def home():
    return send_from_directory('.', 'index.html')

@app.get('/attendance/<room>')
def attendance(room):
    with lock:
        rows = list(records.get(room, {}).values())
    return jsonify(rows)

@app.get('/attendance/<room>/csv')
def attendance_csv(room):
    with lock:
        rows = list(records.get(room, {}).values())
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=['name','role','status','join_time','exit_time','tab_hidden_count'])
    writer.writeheader()
    writer.writerows(rows)
    return Response(out.getvalue(), mimetype='text/csv', headers={'Content-Disposition':'attachment; filename="edixa_attendance.csv"'})

@sock.route('/ws')
def classroom(ws):
    room = peer_id = None
    try:
        raw = ws.receive()
        if not raw:
            return
        data = json.loads(raw)
        if data.get('type') != 'join':
            return
        room = str(data.get('room','')).strip()[:60]
        peer_id = str(data.get('id','')).strip()[:100]
        name = str(data.get('name','')).strip()[:80]
        role = data.get('role')
        if not room or not peer_id or not name or role not in ('teacher','student'):
            ws.send(json.dumps({'type':'error','message':'Invalid join details'}))
            return
        with lock:
            peers = rooms.setdefault(room,{})
            if peer_id in peers:
                ws.send(json.dumps({'type':'error','message':'Duplicate peer ID'}))
                return
            existing = [{'id':pid,'name':p['name'],'role':p['role']} for pid,p in peers.items()]
            peers[peer_id] = {'ws':ws,'name':name,'role':role}
            records.setdefault(room,{})[peer_id] = {'name':name,'role':role,'status':'Present','join_time':now(),'exit_time':'','tab_hidden_count':0}
        ws.send(json.dumps({'type':'welcome','peers':existing}))
        broadcast(room,{'type':'peer-joined','id':peer_id,'name':name,'role':role},peer_id)
        while True:
            raw = ws.receive()
            if raw is None:
                break
            try:
                message = json.loads(raw)
            except (ValueError, TypeError):
                continue
            kind = message.get('type')
            if kind in ('offer','answer','candidate'):
                target = str(message.get('to',''))
                with lock:
                    recipient = rooms.get(room,{}).get(target)
                if recipient:
                    payload = {'type':kind,'from':peer_id,'data':message.get('data')}
                    try:
                        recipient['ws'].send(json.dumps(payload))
                    except Exception:
                        pass
            elif kind == 'chat':
                text = str(message.get('text',''))[:1000].strip()
                if text:
                    broadcast(room,{'type':'chat','name':name,'text':text,'time':now()})
            elif kind == 'visibility':
                hidden = bool(message.get('hidden'))
                if hidden:
                    with lock:
                        rec = records.get(room,{}).get(peer_id)
                        if rec:
                            rec['tab_hidden_count'] += 1
                broadcast(room,{'type':'visibility','name':name,'hidden':hidden})
    except Exception as exc:
        app.logger.info('WebSocket disconnected: %s', exc)
    finally:
        if room and peer_id:
            with lock:
                peer = rooms.get(room,{}).get(peer_id)
                if peer and peer['ws'] is ws:
                    del rooms[room][peer_id]
                    rec = records.get(room,{}).get(peer_id)
                    if rec:
                        rec['status']='Left'
                        rec['exit_time']=now()
                    removed = True
                else:
                    removed = False
            if removed:
                broadcast(room,{'type':'peer-left','id':peer_id,'name':name})

if __name__ == '__main__':
    port = int(os.environ.get('PORT', '5000'))
    app.run(host='0.0.0.0',port=port,debug=False,threaded=True)
