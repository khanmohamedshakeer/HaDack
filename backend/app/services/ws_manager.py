"""WebSocket signaling and authorized remote-session relay manager."""

from collections import defaultdict
from typing import Any, Dict

from fastapi import WebSocket


class SessionConnectionManager:
    """Manages authenticated operator and device WebSocket connections per session."""

    def __init__(self) -> None:
        # session_id -> role ("operator" | "device") -> WebSocket
        self._rooms: Dict[str, Dict[str, WebSocket]] = defaultdict(dict)

    async def connect(self, session_id: str, role: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._rooms[session_id][role] = websocket

    def disconnect(self, session_id: str, role: str) -> None:
        room = self._rooms.get(session_id)
        if not room:
            return
        room.pop(role, None)
        if not room:
            self._rooms.pop(session_id, None)

    def get_peer_status(self, session_id: str) -> Dict[str, bool]:
        room = self._rooms.get(session_id, {})
        return {
            "operator_connected": "operator" in room,
            "device_connected": "device" in room,
        }

    async def send_to_role(self, session_id: str, target_role: str, payload: Dict[str, Any]) -> bool:
        room = self._rooms.get(session_id)
        if not room or target_role not in room:
            return False
        ws = room[target_role]
        await ws.send_json(payload)
        return True

    async def broadcast_room(self, session_id: str, payload: Dict[str, Any]) -> None:
        room = self._rooms.get(session_id, {})
        for ws in list(room.values()):
            try:
                await ws.send_json(payload)
            except Exception:
                pass


ws_manager = SessionConnectionManager()
