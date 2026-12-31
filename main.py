import csv, io, json, os, hmac, secrets, threading
from datetime import datetime, timezone
from flask import Flask, jsonify, request, session, Response, send_from_directory
from flask_sock import Sock
app=Flask(__name__)
app.secret_key=os.environ.get('SECRET_KEY') or secrets.token_hex(32)
sock=Sock(app)
lock=threading.RLock(); rooms={}; attendance={}
def stamp(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
def is_teacher(): return session.get('teacher') is True
def notify(room, message, teachers_only=False, exclude=None):
    with lock: peers=list(rooms.get(room,{}).items())
    for pid,p in peers:
        if pid==exclude or (teachers_only and p['role']!='teacher'): continue
        try:p['ws'].send(json.dumps(message))
        except Exception:pass
@app.get('/')
def index():return send_from_directory('.', 'index.html')
@app.post('/teacher/login')
def login():
    pin=os.environ.get('TEACHER_PIN','')
    submitted=str((request.get_json(silent=True) or {}).get('pin',''))
    if not pin:return jsonify(error='Set TEACHER_PIN in Render Environment'),503
    if not hmac.compare_digest(pin,submitted):return jsonify(error='Incorrect PIN'),403
    session['teacher']=True
    return jsonify(success=True)
@app.get('/teacher/status')
def teacher_status():return jsonify(teacher=is_teacher())
@app.post('/teacher/logout')
def logout():session.pop('teacher',None);return jsonify(success=True)
@app.get('/attendance/<room>')
def list_attendance(room):
    if not is_teacher():return jsonify(error='Teacher login required'),403
    with lock:return jsonify(list(attendance.get(room,{}).values()))
@app.get('/attendance/<room>/csv')
def csv_export(room):
    if not is_teacher():return jsonify(error='Teacher login required'),403
    with lock:rows=list(attendance.get(room,{}).values())
    out=io.StringIO();fields=['name','role','status','activity','join_time','exit_time','hidden_count'];w=csv.DictWriter(out,fieldnames=fields);w.writeheader()
    for row in rows:
        safe={k:("'"+str(row[k]) if str(row[k]).startswith(('=','+','-','@')) else row[k]) for k in fields}
        w.writerow(safe)
    return Response(out.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename="edixa_attendance.csv"'})
@sock.route('/ws')
def ws_room(ws):
    room=pid=name=None
    try:
        data=json.loads(ws.receive() or '{}')
        if data.get('type')!='join':return
        room=str(data.get('room','')).strip()[:60];pid=str(data.get('id','')).strip()[:100];name=str(data.get('name','')).strip()[:80]
        role='teacher' if data.get('role')=='teacher' and is_teacher() else 'student'
        if not room or not pid or not name:return
        with lock:
            peers=rooms.setdefault(room,{})
            if pid in peers:return
            previous=[{'id':key,'name':p['name']} for key,p in peers.items()]
            peers[pid]={'ws':ws,'name':name,'role':role}
            attendance.setdefault(room,{})[pid]={'name':name,'role':role,'status':'Present','activity':'Active','join_time':stamp(),'exit_time':'','hidden_count':0}
        ws.send(json.dumps({'type':'welcome','peers':previous,'role':role}))
        notify(room,{'type':'joined','id':pid,'name':name},exclude=pid,teachers_only=True)
        while True:
            raw=ws.receive()
            if raw is None:break
            try:msg=json.loads(raw)
            except (ValueError,TypeError):continue
            kind=msg.get('type')
            if kind in ('offer','answer','candidate'):
                target=str(msg.get('to',''))
                with lock:p=rooms.get(room,{}).get(target)
                if p:
                    try:p['ws'].send(json.dumps({'type':kind,'from':pid,'data':msg.get('data')}))
                    except Exception:pass
            elif kind=='chat':
                text=str(msg.get('text',''))[:1000].strip()
                if text:notify(room,{'type':'chat','name':name,'text':text})
            elif kind=='visibility' and role=='student':
                hidden=msg.get('hidden') is True
                with lock:
                    row=attendance.get(room,{}).get(pid)
                    if row:
                        row['activity']='Tab Hidden' if hidden else 'Active'
                        if hidden:row['hidden_count']+=1
                notify(room,{'type':'visibility','name':name,'hidden':hidden},teachers_only=True)
    except Exception as exc:app.logger.info('WebSocket ended: %s',exc)
    finally:
        if room and pid:
            with lock:
                peer=rooms.get(room,{}).get(pid)
                removed=bool(peer and peer['ws'] is ws)
                if removed:
                    del rooms[room][pid]
                    row=attendance.get(room,{}).get(pid)
                    if row:row.update(status='Left',activity='Disconnected',exit_time=stamp())
            if removed:notify(room,{'type':'left','id':pid,'name':name},teachers_only=True)
if __name__=='__main__':app.run(host='0.0.0.0',port=int(os.environ.get('PORT','5000')),threaded=True)
