# CATARSIS — one-server Altare deployment

This directory contains the single-server deployment entry point for the CATARSIS
stack. The intended layout is one Altare server, one public TCP port, and one
Python supervisor/gateway process tree.

## Included services

- Existing Figura Unchained backend from the repository root (`server.py`).
- Temporary Discord bot placeholder (`bot_placeholder.py`). It does not log in
  to Discord and does not need a token.
- CATARSIS control panel served by the gateway at `/`.
- Figura HTTP API and WebSocket traffic proxied without changing their paths.

Arch Family is deliberately not included.

## Routing

- `/` — CATARSIS Panel (HTTP Basic Auth).
- `/_catarsis/status` — local process status (panel authentication required).
- `/_catarsis/restart/figura` — restart Figura (panel authentication required).
- `/_catarsis/restart/bot` — restart the placeholder bot (panel authentication required).
- `/api/*`, `/assets/*`, `/ws`, `/health` — proxied to the existing Figura backend.
- `/_catarsis/health` — gateway health check for Altare.

The gateway listens on Altare's allocated public port. Figura listens only on
127.0.0.1:25372. This preserves Figura's original request paths and WebSocket
endpoint; do not prefix its API with `/figura`.

## Altare settings

Use one Python 3.11 server in Frankfurt. Set its startup command to:

```bash
python deploy/altare-one-server/app.py
```

The process must listen on `0.0.0.0` and the port Altare allocates. The entry
point accepts either `PORT` (App Hosting) or `SERVER_PORT` (server template).

Set these environment variables in Altare:

- `PANEL_USER` — panel login, for example `admin`.
- `PANEL_PASSWORD` — a long unique password. Do not commit it to GitHub.
- `CATARSIS_DATA_DIR` — optional; defaults to the repository's `data` folder.
- `FIGURA_PORT` — optional; defaults to `25372`.
- `ASSETS_UPDATE_INTERVAL_HOURS` — recommended `0` initially to avoid
  depending on outbound GitHub asset sync during first boot.

All other Figura settings are loaded from the repository's `.env.example`
defaults and can be overridden with Altare environment variables.

## Persistence warning

Figura stores SQLite at `data/users.db`, signing material at `data/.jwt_secret`,
and avatars under `data/avatars`. The working directory and `data` folder must
survive restarts and code updates. Before deploying updates, take an Altare
backup/snapshot and verify the data directory is persistent for the selected
Altare server type. Never wipe `data` during deployment.

## Current limitations

The panel is an initial local control panel, not yet connected to the Altare
management API. It can show local process status and restart Figura or the
placeholder bot. Altare resource graphs, deploy history, GitHub deployment
controls, and real bot commands are later stages.

The placeholder bot is intentionally inert. Replace it with the real bot only
after its repository and required environment variables are supplied.
