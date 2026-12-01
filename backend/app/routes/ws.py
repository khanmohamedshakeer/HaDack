"""Authenticated WebSocket signaling & authorized remote-support relay."""

import json
from typing import Any, Dict

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.session import ResearchSession
from app.security.jwt import decode_access_token
from app.services.audit_service import record_audit_event
from app.services.session_service import terminate_session
from app.services.ws_manager import ws_manager

router = APIRouter(tags=["WebSocket Signaling"])


@router.websocket("/ws/sessions/{session_id}")
async def session_websocket(
    websocket: WebSocket,
    session_id: str,
    token: str = Query(...),
    db: Session = Depends(get_db),
) -> None:
    """Bidirectional WebRTC signaling & authorized remote-support channel."""
    payload = decode_access_token(token)
    if not payload:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid token")
        return

    token_type = payload.get("token_type")
    if token_type not in ("operator", "device"):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid token type")
        return

    if token_type == "device" and payload.get("session_id") != session_id:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Session scope mismatch")
        return

    session = db.query(ResearchSession).filter(ResearchSession.id == session_id).first()
    if not session or session.status != "active":
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Session is not active")
        return

    role = token_type
    await ws_manager.connect(session_id, role, websocket)
    await ws_manager.broadcast_room(
        session_id,
        {"type": "peer_status", **ws_manager.get_peer_status(session_id)},
    )

    try:
        while True:
            raw_text = await websocket.receive_text()
            try:
                message: Dict[str, Any] = json.loads(raw_text)
            except json.JSONDecodeError:
                await websocket.send_json({"type": "error", "detail": "Malformed JSON payload"})
                continue

            msg_type = message.get("type")
            target_role = "device" if role == "operator" else "operator"

            # Refresh session consent state from DB
            db.refresh(session)
            if session.status != "active":
                await websocket.send_json({"type": "session_ended", "status": session.status})
                break

            if msg_type in ("webrtc_offer", "webrtc_answer", "webrtc_ice", "screen_frame", "screen_state"):
                if not session.screen_sharing_consented:
                    await websocket.send_json(
                        {"type": "error", "detail": "Screen sharing has not been consented by device owner."}
                    )
                    continue
                await ws_manager.send_to_role(session_id, target_role, {**message, "sender": role})

            elif msg_type == "remote_support_action":
                if role != "operator":
                    await websocket.send_json({"type": "error", "detail": "Only operators may send support actions."})
                    continue
                if not session.remote_support_consented:
                    await websocket.send_json(
                        {"type": "error", "detail": "Remote support interaction has not been consented."}
                    )
                    continue
                await ws_manager.send_to_role(session_id, "device", {**message, "sender": role})
                record_audit_event(
                    db,
                    actor_type="operator",
                    actor_id=payload.get("sub"),
                    action="session.remote_support_action",
                    target_type="session",
                    target_id=session_id,
                    details={"action": message.get("action")},
                )

            elif msg_type == "terminate_session":
                reason = str(message.get("reason") or f"Terminated by {role}")[:255]
                terminate_session(db, session_id, reason=reason, new_status="terminated")
                record_audit_event(
                    db,
                    actor_type=role,
                    actor_id=payload.get("sub"),
                    action="session.terminated_ws",
                    target_type="session",
                    target_id=session_id,
                    details={"reason": reason},
                )
                await ws_manager.broadcast_room(
                    session_id,
                    {"type": "session_ended", "status": "terminated", "reason": reason},
                )
                break

            elif msg_type == "ping":
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect(session_id, role)
        await ws_manager.broadcast_room(
            session_id,
            {"type": "peer_status", **ws_manager.get_peer_status(session_id)},
        )
