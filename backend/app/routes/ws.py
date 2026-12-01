"""Authenticated WebSocket signaling & authorized remote-support relay."""

import json
import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.session import ResearchSession
from app.security.jwt import decode_access_token
from app.services.audit_service import record_audit_event
from app.services.session_service import terminate_session
from app.services.ws_manager import ws_manager

logger = logging.getLogger("hadack.ws")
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
        logger.warning("WS auth failed: invalid or expired token for session=%s", session_id)
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid token")
        return

    token_type = payload.get("token_type")
    subject_id = payload.get("sub")
    if token_type not in ("operator", "device"):
        logger.warning("WS auth failed: invalid role=%s session=%s", token_type, session_id)
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid token type")
        return

    if token_type == "device" and payload.get("session_id") != session_id:
        logger.warning(
            "WS auth failed: device=%s session scope mismatch expected=%s",
            subject_id,
            session_id,
        )
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Session scope mismatch")
        return

    session = db.query(ResearchSession).filter(ResearchSession.id == session_id).first()
    if not session or session.status != "active":
        logger.warning("WS rejected: session=%s not active (status=%s)", session_id, session.status if session else "missing")
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Session is not active")
        return

    role = token_type
    await ws_manager.connect(session_id, role, websocket)
    peer_status = ws_manager.get_peer_status(session_id)
    logger.info(
        "WS accepted: session=%s role=%s subject=%s presence=%s",
        session_id,
        role,
        subject_id,
        peer_status,
    )
    await ws_manager.broadcast_room(session_id, {"type": "peer_status", **peer_status})

    disconnect_reason = "client_closed"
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

            db.refresh(session)
            if session.status != "active":
                disconnect_reason = f"session_status_{session.status}"
                await websocket.send_json({"type": "session_ended", "status": session.status})
                break

            if msg_type in (
                "webrtc_offer",
                "webrtc_answer",
                "webrtc_ice",
                "request_offer",
                "screen_frame",
                "screen_state",
            ):
                if not session.screen_sharing_consented:
                    await websocket.send_json(
                        {"type": "error", "detail": "Screen sharing has not been consented by device owner."}
                    )
                    continue
                delivered = await ws_manager.send_to_role(
                    session_id, target_role, {**message, "sender": role}
                )
                if msg_type != "screen_frame":
                    logger.info(
                        "WS relay: session=%s %s -> %s type=%s delivered=%s",
                        session_id,
                        role,
                        target_role,
                        msg_type,
                        delivered,
                    )

            elif msg_type == "remote_support_action":
                if role != "operator":
                    await websocket.send_json(
                        {"type": "error", "detail": "Only operators may send support actions."}
                    )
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
                    actor_id=subject_id,
                    action="session.remote_support_action",
                    target_type="session",
                    target_id=session_id,
                    details={"action": message.get("action")},
                )

            elif msg_type == "terminate_session":
                reason = str(message.get("reason") or f"Terminated by {role}")[:255]
                disconnect_reason = f"terminated_by_{role}"
                terminate_session(db, session_id, reason=reason, new_status="terminated")
                record_audit_event(
                    db,
                    actor_type=role,
                    actor_id=subject_id,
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

    except WebSocketDisconnect as exc:
        disconnect_reason = f"ws_disconnect_code_{exc.code}"
    finally:
        ws_manager.disconnect(session_id, role)
        peer_status = ws_manager.get_peer_status(session_id)
        logger.info(
            "WS disconnected: session=%s role=%s reason=%s presence=%s",
            session_id,
            role,
            disconnect_reason,
            peer_status,
        )
        await ws_manager.broadcast_room(session_id, {"type": "peer_status", **peer_status})
