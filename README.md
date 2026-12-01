# HaDack — Advanced Android Cybersecurity Research Platform

HaDack is a centralized, consent-driven Android cybersecurity research and authorized remote-device testing platform. It connects an operator dashboard on Windows/Linux to 3–5 authorized Android test devices over HTTPS/WSS with explicit device-owner approval, Android `MediaProjection` screen sharing, security configuration auditing, and exportable PDF forensic reports.

## Project Structure

```text
HaDack/
  backend/          # FastAPI API, SQLAlchemy models, Security Research & PDF Reporting Engines
  dashboard/        # React + TypeScript + Vite + Tailwind CSS cybersecurity console
  android-client/   # Kotlin + Jetpack Compose Android client (MediaProjection + Accessibility)
  research/         # Architecture, threat model, and Android security check definitions
  docker-compose.yml
```

## Implemented Milestones

- **Milestone 1 (Backend Foundation & Database):** FastAPI (`HaDack API`), JWT operator auth, bcrypt password hashing, PostgreSQL/SQLAlchemy persistence, rate limiting, structured logging, audit logging, and Swagger docs (`/docs`).
- **Milestone 2 (React Dashboard & Auth):** Dark cybersecurity console with Operator Sign-In/Registration, Overview, Devices, Active Sessions, Security Research, Vulnerability Reports, Audit Logs, and Settings.
- **Milestone 3 (Device Registration & Session Management):** Device registration/heartbeat/revocation, single-use SHA-256 hashed invitation tokens with automatic expiry, explicit device-owner approval/decline workflow (`/invite/<token>`), and session termination/revocation.
- **Milestone 4 & 5 (Android Client & Authorized Screen Streaming):** Kotlin Jetpack Compose client with invitation verification, explicit consent toggles, Android `MediaProjection` foreground service, authenticated WebSocket signaling, and scoped `AccessibilityService` navigation.
- **Milestone 6 (Security Research & Reporting):** Automated Android security posture scoring (`AND-OS-001` through `AND-PERM-001`), vulnerability triage, and ReportLab PDF forensic report export.

## Running on Windows 11 (Local Development)

### 1. Backend (FastAPI)

```powershell
cd e:\haDack\backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Edit .env with your PostgreSQL DATABASE_URL (or omit for local SQLite dev) and a strong SECRET_KEY
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Interactive API documentation is available at `http://127.0.0.1:8000/docs`.

### 2. Dashboard (React + Vite)

```powershell
cd e:\haDack\dashboard
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

### 3. Running Backend Tests

```powershell
cd e:\haDack\backend
.\.venv\Scripts\python.exe -m pytest -v
```

### 4. Android Client

Open `e:\haDack\android-client` in **Android Studio**, sync Gradle, and run on an Android 8.0+ (API 26+) test device or emulator. Use `http://10.0.2.2:8000` when connecting from the Android Emulator to your Windows host.

## Docker Deployment (Linux / Docker Desktop)

```bash
export POSTGRES_PASSWORD="strong-db-password"
export SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(64))')"
docker compose up -d --build
```

- Dashboard: `http://localhost:5173`
- Backend API & Swagger: `http://localhost:8000/docs`
