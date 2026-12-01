# HaDack System Architecture

**HaDack** (Advanced Android Cybersecurity Research Platform) is a consent-driven, auditable remote testing and security assessment platform for authorized Android test devices.

## Five Core Components

1. **HaDack Dashboard (`dashboard/`)** — React + TypeScript + Vite + Tailwind CSS operator console for device management, session creation, live screen viewing, security research, vulnerability triage, and audit logs.
2. **HaDack Backend (`backend/`)** — FastAPI + SQLAlchemy + PostgreSQL + WebSockets + JWT API handling operator authentication, single-use invitation tokens (SHA-256 hashed), device authorization, signaling, and audit logging.
3. **HaDack Android Client (`android-client/`)** — Kotlin + Jetpack Compose client enforcing explicit device-owner approval, Android `MediaProjection` system consent for screen sharing, and scoped `AccessibilityService` navigation only when explicitly authorized.
4. **HaDack Security Research Engine (`backend/app/services/research_engine.py`)** — Rule-based evaluator for Android OS/API level, security patch currency, debug surface, SELinux, encryption, lock screen, Play Protect, verified boot, and third-party permission hygiene.
5. **HaDack Reporting Engine (`backend/app/services/report_engine.py`)** — ReportLab PDF generator producing forensic assessment reports with severity breakdowns, evidence records, and remediation steps.
