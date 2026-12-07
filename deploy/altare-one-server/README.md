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

Build and deploy this as **one Altare Docker App** in Frankfurt. The GitHub
Actions workflow publishes the image to GitHub Container Registry when the
deployment branch changes.

Image:
```
ghcr.io/<lowercase-github-owner>/catarsis-altare:latest
```

After the first successful GitHub Actions build, make the
`catarsis-altare` package public in GitHub Packages, or configure a private
registry credential in Altare.

Altare Docker App settings:

- Port: `8080`.
- Enable **Update automatically** after the first image is published so new
  images are picked up from GHCR.
- Data folder: `/app/data` (this is essential for Figura SQLite, signing
  secret, logs and avatars to survive image updates).
- Start command: leave the image default, or set
  `python deploy/altare-one-server/app.py`.
- Primary public port: the one allocated by Altare; no second public port is
  needed.
- Region: Frankfurt.
- Resources: start with the full free pool assigned to this one app
  (6 GB RAM, 150% CPU, 10 GB disk).

The gateway listens on `PORT` when supplied and otherwise on `8080`.
The Figura backend stays private on `127.0.0.1:25372`.

Set these environment variables in Altare:

- `PANEL_USER` — panel login, for example `admin`.
- `PANEL_PASSWORD` — a long unique password. Do not commit it to GitHub.
- `FIGURA_PORT` — optional; defaults to `25372`.
- `ASSETS_UPDATE_INTERVAL_HOURS` — recommended `0` initially to avoid
  depending on outbound GitHub asset sync during first boot.

All other Figura settings are loaded from the repository's `.env.example`
defaults and can be overridden with Altare environment variables.

## Persistence warning

Figura stores SQLite at `data/users.db`, signing material at `data/.jwt_secret`,
and avatars under `data/avatars`. The Docker App's persistent data folder must be set to `/app/data`. Before
deploying updates, take an Altare backup/snapshot. Never change or remove the
data-folder setting and never wipe `/app/data`.

## Current limitations

The panel is an initial local control panel, not yet connected to the Altare
management API. It can show local process status and restart Figura or the
placeholder bot. Altare resource graphs, deploy history, GitHub deployment
controls, and real bot commands are later stages.

The placeholder bot is intentionally inert. Replace it with the real bot only
after its repository and required environment variables are supplied.
