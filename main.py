import csv, io, json, os, secrets, threading, sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timezone
from flask import Flask, jsonify, request, session, Response, send_from_directory
from flask_sock import Sock
app=Flask(__name__)
app.secret_key=os.environ.get('SECRET_KEY') or secrets.token_hex(32)
sock=Sock(app)
lock=threading.RLock(); rooms={}; attendance={}; class_codes=set(); room_hosts={}; share_requests={}; share_grants=set()
def stamp(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
def identity():
    return ('user',session['user_id']) if session.get('user_id') else (('guest',session['guest_id']) if session.get('guest_id') else None)
def is_host(room):
    return identity() is not None and room_hosts.get(room)==identity()
def notify(room, message, hosts_only=False, exclude=None):
    with lock: peers=list(rooms.get(room,{}).items())
    for pid,p in peers:
        if pid==exclude or (hosts_only and p['role']!='host'): continue
        try:p['ws'].send(json.dumps(message))
        except Exception:pass
@app.get('/')
def index():return send_from_directory('.', 'index.html')
DB_PATH=os.environ.get('EDIXA_DB_PATH','edixa_users.sqlite3')
def db():
    conn=sqlite3.connect(DB_PATH,timeout=20)
    conn.execute('CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, role TEXT NOT NULL)')
    return conn

def migrate_roles():
    """Idempotent SQLite role migration, run on application startup."""
    conn=db()
    try:
        conn.execute('BEGIN IMMEDIATE')
        conn.execute("UPDATE users SET role='host' WHERE role='teacher'")
        conn.execute("UPDATE users SET role='attendee' WHERE role='student'")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

migrate_roles()

@app.before_request
def refresh_account_role():
    """Update old signed sessions from the authoritative account database."""
    user_id=session.get('user_id')
    if user_id is None:
        return
    conn=db()
    try:
        row=conn.execute('SELECT username,role FROM users WHERE id=?',(user_id,)).fetchone()
    finally:
        conn.close()
    if row:
        session['username']=row[0]
        session['role']='attendee'
    else:
        session.clear()

@app.post('/auth/register')
def register():
    data=request.get_json(silent=True) or {}
    username=str(data.get('username','')).strip().lower()
    password=str(data.get('password',''))
    if not 3<=len(username)<=80 or not 8<=len(password)<=256:
        return jsonify(error='Username 3-80 characters; password at least 8 characters'),400
    with lock:
        conn=db()
        try:
            conn.execute('BEGIN IMMEDIATE')
            first=conn.execute('SELECT COUNT(*) FROM users').fetchone()[0]==0
            role='attendee'
            cur=conn.execute('INSERT INTO users(username,password_hash,role) VALUES(?,?,?)',(username,generate_password_hash(password),role))
            conn.commit()
            session.clear();session.update(user_id=cur.lastrowid,role=role,username=username)
        except sqlite3.IntegrityError:
            conn.rollback();return jsonify(error='Username already registered'),409
        finally:conn.close()
    return jsonify(username=username,role='attendee')

@app.post('/auth/login')
def account_login():
    data=request.get_json(silent=True) or {}
    username=str(data.get('username','')).strip().lower()
    password=str(data.get('password',''))
    conn=db()
    try:row=conn.execute('SELECT id,password_hash,role FROM users WHERE username=?',(username,)).fetchone()
    finally:conn.close()
    if not row or not check_password_hash(row[1],password):return jsonify(error='Invalid login'),401
    session.clear();session.update(user_id=row[0],role=row[2],username=username)
    return jsonify(username=username,role='attendee')

@app.post('/auth/guest')
def guest_login():
    data=request.get_json(silent=True) or {}
    name=str(data.get('name','')).strip()[:80]
    if len(name)<2:return jsonify(error='Enter a guest name (at least 2 characters)'),400
    session.clear()
    session.update(guest_id=secrets.token_hex(12),role='guest',username=name)
    return jsonify(username=name,role='guest')

@app.get('/auth/me')
def account_me():
    return jsonify(username=session.get('username'),role='guest' if session.get('guest_id') else ('attendee' if session.get('user_id') else None))

@app.post('/auth/logout')
def account_logout():
    session.clear();return jsonify(success=True)

@app.get('/host/status')
def host_status():return jsonify(host=False)
@app.post('/host/logout')
def logout():session.clear();return jsonify(success=True)
@app.post('/class/create')
def create_class():
    if not identity():return jsonify(error='Login or guest access required'),403
    with lock:
        while True:
            code=''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(6))
            if code not in class_codes:
                class_codes.add(code)
                room_hosts[code]=identity()
                break
    return jsonify(code=code)

@app.get('/attendance/<room>')
def list_attendance(room):
    if not is_host(room):return jsonify(error='Room creator only'),403
    with lock:return jsonify(list(attendance.get(room,{}).values()))
@app.get('/attendance/<room>/csv')
def csv_export(room):
    if not is_host(room):return jsonify(error='Room creator only'),403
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
        role='host' if is_host(room) else ('guest' if session.get('guest_id') else 'attendee')
        if not identity() or not room or not pid or not name:return
        with lock:
            if room not in class_codes:
                ws.send(json.dumps({'type':'error','message':'Invalid or expired class code'}))
                return
        with lock:
            peers=rooms.setdefault(room,{})
            if pid in peers:return
            previous=[{'id':key,'name':p['name']} for key,p in peers.items()]
            peers[pid]={'ws':ws,'name':name,'role':role}
            attendance.setdefault(room,{})[pid]={'name':name,'role':role,'status':'Present','activity':'Active','join_time':stamp(),'exit_time':'','hidden_count':0}
        ws.send(json.dumps({'type':'welcome','peers':previous,'role':role}))
        notify(room,{'type':'joined','id':pid,'name':name},exclude=pid,hosts_only=True)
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
            elif kind=='share-request' and role in ('attendee','guest'):
                with lock:
                    share_requests[(room,pid)]=True
                notify(room,{'type':'share-request','id':pid,'name':name},hosts_only=True)
            elif kind=='share-decision' and role=='host':
                target=str(msg.get('to',''))
                approved=msg.get('approved') is True
                with lock:
                    valid=share_requests.pop((room,target),None)
                    target_peer=rooms.get(room,{}).get(target)
                    if valid and target_peer:
                        if approved:share_grants.add((room,target))
                        else:share_grants.discard((room,target))
                if valid and target_peer:
                    try:target_peer['ws'].send(json.dumps({'type':'share-decision','approved':approved}))
                    except Exception:pass
                    notify(room,{'type':'share-status','name':target_peer['name'],'approved':approved},hosts_only=True)
            elif kind=='share-stop':
                with lock:share_grants.discard((room,pid))
            elif kind=='share-revoke' and role=='host':
                target=str(msg.get('to',''))
                with lock:
                    share_grants.discard((room,target))
                    target_peer=rooms.get(room,{}).get(target)
                if target_peer:
                    try:target_peer['ws'].send(json.dumps({'type':'share-revoke'}))
                    except Exception:pass
            elif kind=='chat':
                text=str(msg.get('text',''))[:1000].strip()
                if text:notify(room,{'type':'chat','name':name,'text':text})
            elif kind=='visibility' and role in ('attendee','guest'):
                hidden=msg.get('hidden') is True
                with lock:
                    row=attendance.get(room,{}).get(pid)
                    if row:
                        row['activity']='Tab Hidden' if hidden else 'Active'
                        if hidden:row['hidden_count']+=1
                notify(room,{'type':'visibility','name':name,'hidden':hidden},hosts_only=True)
    except Exception as exc:app.logger.info('WebSocket ended: %s',exc)
    finally:
        if room and pid:
            with lock:
                peer=rooms.get(room,{}).get(pid)
                removed=bool(peer and peer['ws'] is ws)
                if removed:
                    del rooms[room][pid]
                    share_requests.pop((room,pid),None)
                    share_grants.discard((room,pid))
                    row=attendance.get(room,{}).get(pid)
                    if row:row.update(status='Left',activity='Disconnected',exit_time=stamp())
            if removed:notify(room,{'type':'left','id':pid,'name':name},hosts_only=True)
if __name__=='__main__':app.run(host='0.0.0.0',port=int(os.environ.get('PORT','5000')),threaded=True)
