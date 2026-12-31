import asyncio
import csv
import io
import json
import secrets
from datetime import datetime, timezone
from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, StreamingResponse

app = FastAPI(title='EDIXA Classroom')
ROOT = Path(__file__).parent
rooms = {}

def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')

def roster(room):
    return [{'id':p['id'],'name':p['name'],'role':p['role'],'visible':p['visible']} for p in room['people'].values()]

async def send(ws, data):
    await ws.send_json(data)

async def broadcast(room, data, exclude=None):
    for pid, p in list(room['people'].items()):
        if pid != exclude:
            try: await send(p['ws'], data)
            except Exception: pass

@app.get('/')
def home():
    return FileResponse(ROOT/'index.html')

@app.get('/camera')
def camera():
    return FileResponse(ROOT/'index.html')

@app.websocket('/ws/{code}')
async def socket(ws: WebSocket, code: str):
    await ws.accept()
    pid = secrets.token_hex(8)
    room = None
    try:
        first = await ws.receive_json()
        if first.get('type') != 'join':
            await send(ws, {'type':'error','message':'Join required'}); return
        name = str(first.get('name','')).strip()[:40]
        role = first.get('role')
        if not name or role not in ('teacher','student') or not (code.isdigit() and len(code)==6):
            await send(ws, {'type':'error','message':'Invalid name, role or room code'}); return
        room = rooms.get(code)
        if room is None:
            if role != 'teacher':
                await send(ws, {'type':'error','message':'Room not found. Teacher must join first.'}); return
            room = rooms[code] = {'people':{},'attendance':{},'created':now()}
        if role == 'teacher' and any(p['role']=='teacher' for p in room['people'].values()):
            await send(ws, {'type':'error','message':'Teacher already in room'}); return
        others = roster(room)
        room['people'][pid] = {'id':pid,'name':name,'role':role,'visible':True,'ws':ws}
        room['attendance'][pid] = {'name':name,'role':role,'joined':now(),'left':'','visible':True}
        await send(ws, {'type':'welcome','id':pid,'code':code,'peers':others})
        await broadcast(room, {'type':'joined','peer':{'id':pid,'name':name,'role':role,'visible':True}}, pid)
        while True:
            data = await ws.receive_json()
            kind = data.get('type')
            if kind == 'signal':
                target = room['people'].get(data.get('to'))
                if target and data.get('signal') in ('offer','answer','candidate'):
                    await send(target['ws'], {'type':'signal','from':pid,'signal':data['signal'],'payload':data.get('payload')})
            elif kind == 'chat':
                text = str(data.get('text','')).strip()[:1000]
                if text: await broadcast(room, {'type':'chat','from':name,'text':text,'time':now()})
            elif kind == 'visibility':
                visible = bool(data.get('visible'))
                room['people'][pid]['visible'] = visible
                room['attendance'][pid]['visible'] = visible
                await broadcast(room, {'type':'visibility','id':pid,'visible':visible})
            elif kind == 'attendance' and role == 'teacher':
                await send(ws, {'type':'attendance','rows':list(room['attendance'].values())})
    except (WebSocketDisconnect, RuntimeError, ValueError, json.JSONDecodeError):
        pass
    finally:
        if room and pid in room['people']:
            room['people'].pop(pid)
            room['attendance'][pid]['left'] = now()
            await broadcast(room, {'type':'left','id':pid,'name':name,'role':role})
            if not room['people']:
                rooms.pop(code, None)
