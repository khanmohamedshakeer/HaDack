# HaDack Threat Model & Consent Guarantees

## Security Controls

- **No Covert Access:** Screen sharing requires both in-app device-owner approval and the Android OS `MediaProjection` system consent dialog with a persistent foreground service notification.
- **Single-Use, Short-Lived Invitations:** Invitation tokens are generated via `secrets.token_urlsafe(32)`, stored only as SHA-256 hashes, expire automatically, and are invalidated immediately on first use (approve or decline).
- **Log Redaction:** `audit_service.py` redacts sensitive keys (`invitation_token`, `password`, `token`, `secret`) before persistence.
- **Scoped Device Tokens:** Approved devices receive a JWT scoped strictly to their `device_id` and `session_id`, verified on WebSocket connection.
- **Consent Enforcement on Signaling:** The WebSocket relay checks `screen_sharing_consented` and `remote_support_consented` from the database before forwarding frames or navigation actions.
