from pathlib import Path
from datetime import datetime, timezone
import sqlite3, secrets, time
from fastapi import FastAPI, HTTPException, Header
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

app = FastAPI(title='EDIXA Classroom')
BASE = Path(__file__).resolve().parent
DB = BASE / 'edixa.db'

def connect():
    con = sqlite3.connect(DB, timeout=15)
    con.row_factory = sqlite3.Row
    return con

def init():
    with connect() as c:
        c.execute('CREATE TABLE IF NOT EXISTS classes (code TEXT PRIMARY KEY, title TEXT NOT NULL, teacher_token TEXT NOT NULL, created REAL NOT NULL)')
        c.execute('CREATE TABLE IF NOT EXISTS students (token TEXT PRIMARY KEY, code TEXT NOT NULL, name TEXT NOT NULL, joined REAL NOT NULL, last_seen REAL NOT NULL, status TEXT NOT NULL, visible INTEGER NOT NULL)')
init()

class ClassRequest(BaseModel):
    title: str = Field(min_length=1, max_length=80)

class JoinRequest(BaseModel):
    code: str = Field(pattern=r'^\d{6}$')
    name: str = Field(min_length=1, max_length=60)

class StatusRequest(BaseModel):
    visible: bool = True

def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()

@app.get('/')
def home():
    return FileResponse(BASE / 'index.html', media_type='text/html')

@app.post('/api/classes')
def create(req: ClassRequest):
    title = req.title.strip()
    if not title: raise HTTPException(400, 'Enter a class name')
    token = secrets.token_urlsafe(32)
    with connect() as c:
        for _ in range(30):
            code = str(secrets.randbelow(900000) + 100000)
            try:
                c.execute('INSERT INTO classes VALUES (?,?,?,?)', (code,title,token,time.time()))
                return {'code':code,'title':title,'teacher_token':token}
            except sqlite3.IntegrityError:
                continue
    raise HTTPException(503,'Could not create class')

@app.post('/api/join')
def join(req: JoinRequest):
    name = req.name.strip()
    if not name: raise HTTPException(400,'Enter your name')
    with connect() as c:
        cl = c.execute('SELECT title FROM classes WHERE code=?',(req.code,)).fetchone()
        if not cl: raise HTTPException(404,'Class code not found')
        token = secrets.token_urlsafe(32)
        now = time.time()
        c.execute('INSERT INTO students VALUES (?,?,?,?,?,?,?)',(token,req.code,name,now,now,'Connected',1))
    return {'student_token':token,'title':cl['title'],'code':req.code,'name':name}

@app.post('/api/heartbeat')
def heartbeat(req: StatusRequest, x_student_token: str = Header(default='')):
    with connect() as c:
        row = c.execute('SELECT status FROM students WHERE token=?',(x_student_token,)).fetchone()
        if not row: raise HTTPException(401,'Unknown session')
        if row['status']=='Left': raise HTTPException(409,'Already left')
        c.execute('UPDATE students SET last_seen=?,visible=?,status=? WHERE token=?',(time.time(),int(req.visible),'Connected' if req.visible else 'Tab hidden',x_student_token))
    return {'ok':True}

@app.post('/api/leave')
def leave(x_student_token: str = Header(default='')):
    with connect() as c:
        c.execute("UPDATE students SET status='Left',last_seen=? WHERE token=?",(time.time(),x_student_token))
    return {'ok':True}

@app.get('/api/classes/{code}/attendance')
def attendance(code: str, x_teacher_token: str = Header(default='')):
    with connect() as c:
        cl = c.execute('SELECT title,teacher_token FROM classes WHERE code=?',(code,)).fetchone()
        if not cl: raise HTTPException(404,'Class not found')
        if not secrets.compare_digest(cl['teacher_token'],x_teacher_token): raise HTTPException(403,'Teacher access required')
        rows = c.execute('SELECT name,joined,last_seen,status,visible FROM students WHERE code=? ORDER BY joined',(code,)).fetchall()
    now=time.time()
    students=[]
    for r in rows:
        status = r['status']
        if status!='Left' and now-r['last_seen']>35: status='Disconnected'
        students.append({'name':r['name'],'joined':iso(r['joined']),'status':status,'duration_minutes':round(((r['last_seen'] if status=='Left' else now)-r['joined'])/60,1)})
    return {'title':cl['title'],'code':code,'students':students}
