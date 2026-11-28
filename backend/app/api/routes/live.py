import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.events import manager
from app.core.security import decode_token

router = APIRouter()


@router.websocket("/ws/live")
async def live(ws: WebSocket, token: str | None = None):
    """Real-time feed: truck positions, dispatch and incident events.
    Authenticate with ?token=<access token>."""
    payload = decode_token(token or "")
    if not payload or payload.get("type") != "access":
        await ws.close(code=4401)
        return
    await manager.connect(ws)
    try:
        await ws.send_json({"event": "hello", "data": {"clients": manager.client_count}})
        while True:
            # Keep the socket alive; clients may send pings.
            try:
                await asyncio.wait_for(ws.receive_text(), timeout=30)
            except TimeoutError:
                await ws.send_json({"event": "ping", "data": {}})
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        await manager.disconnect(ws)
