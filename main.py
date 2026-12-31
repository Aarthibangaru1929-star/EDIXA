from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pathlib import Path
import secrets
app=FastAPI(title='EDIXA Video Classroom')
BASE=Path(__file__).resolve().parent
rooms={}
@app.get('/')
def home(): return FileResponse(BASE/'index.html')
@app.websocket('/ws/{room}')
async def signal(ws:WebSocket,room:str):
    if not room.isdigit() or len(room)!=6:
        await ws.close(code=1008);return
    await ws.accept()
    peers=rooms.setdefault(room,{})
    if len(peers)>=8:
        await ws.send_json({'type':'error','message':'Demo room is full'});await ws.close();return
    uid=secrets.token_hex(8)
    try:
        await ws.send_json({'type':'welcome','id':uid,'peers':list(peers)})
        peers[uid]=ws
        for pid,p in list(peers.items()):
            if pid!=uid: await p.send_json({'type':'joined','id':uid})
        while True:
            data=await ws.receive_json()
            target=data.get('to')
            if data.get('type') in ('offer','answer','candidate') and target in peers and target!=uid:
                await peers[target].send_json({'type':data['type'],'from':uid,'payload':data.get('payload')})
    except (WebSocketDisconnect,RuntimeError,ValueError): pass
    finally:
        peers.pop(uid,None)
        for p in list(peers.values()):
            try: await p.send_json({'type':'left','id':uid})
            except Exception: pass
        if not peers: rooms.pop(room,None)
