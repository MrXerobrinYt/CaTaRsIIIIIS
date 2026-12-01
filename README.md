# Figura Unchained Backend

Python `aiohttp` backend for the Figura Unchained addon. It provides the HTTP API, WebSocket relay, account authentication, avatar storage, badges, reports, and Figura asset delivery.

## Requirements

- Python 3.11+
- pip
- A writable data directory
- Optional: Docker / Docker Compose

## Local setup

```bash
git clone https://github.com/MrXerobrinYt/CaTaRsIIIIIS.git
cd CaTaRsIIIIIS
python -m venv .venv
```

Activate the environment:

- Windows PowerShell: `.venv\\Scripts\\Activate.ps1`
- Linux/macOS: `source .venv/bin/activate`

Install and configure:

```bash
pip install -r requirements.txt
cp .env.example .env
python server.py
```

On Windows, copy the example with `Copy-Item .env.example .env`.

The default local address is `http://127.0.0.1:55000`. Set `PORT` in `.env` to change it.

## Main endpoints

| Endpoint | Purpose |
| --- | --- |
| `GET /` | Informational landing page showing the host address |
| `GET /health`, `GET /api/health` | Health check |
| `GET /api/version` | Backend/addon compatibility information |
| `GET /api/limits` | Configured client limits |
| `GET /api/motd` | Message of the day |
| `POST /api/auth/register` | Register an offline UUID account |
| `POST /api/auth/login` | Authenticate an account |
| `GET /api/{uuid}` | Figura user profile |
| `GET /api/avatar/{uuid}` | Download avatar |
| `PUT /api/avatar` | Upload avatar |
| `POST /api/equip` | Equip endpoint retained for addon compatibility |
| `POST /api/temp_badges` | Update badge |
| `POST /api/report` | Submit an avatar report |
| `GET /ws` | WebSocket relay |
| `GET /assets/{version}/...` | Figura assets |

The server also keeps compatibility aliases for legacy addon routes. The WebSocket packet format and HTTP response shapes must remain compatible with the addon; validate changes against the supported Figura addon versions before release.

## Configuration

All required settings are listed in `.env.example`. Important settings:

- `REQUIRE_AUTH=true`: require account registration and login.
- `MIN_ADDON_VERSION`: minimum accepted Figura Unchained addon version.
- `AVATAR_DIR`: directory for uploaded compressed NBT avatars.
- `TRUSTED_PROXIES` and `CUSTOM_REAL_IP_HEADER`: only trust forwarded client IP headers from known proxy networks.
- `ASSETS_UPDATE_INTERVAL_HOURS=0`: disable periodic asset synchronization.
- `HTTPS_PROXY`: optional outbound proxy for GitHub asset requests.

Do not commit `.env`, tokens, private keys, or the `data/` directory. Keep `IDENTITY_KEY` and `GITHUB_TOKEN` in the hosting provider's secret/environment settings.

## Data and persistence

The backend stores its SQLite database, generated secrets, logs, admin session token, and avatars under `data/` (avatar files are placed in `AVATAR_DIR`). Back up this directory before migrations or deployments.

A hosting platform's ephemeral filesystem is not persistent storage. On Render Free, local SQLite data and avatars can be lost when the service restarts or is redeployed. Use a persistent disk or an external database/object store for durable production data. The `render.yaml` comments describe the paid disk option.

## Docker

```bash
docker compose up --build -d
```

Docker Compose mounts a named volume at `/app/data` and reads environment values from `.env`.

## Render

Connect the repository to Render as a Blueprint and let it read `render.yaml`, or configure a Python Web Service manually:

- Build: `pip install -r requirements.txt`
- Start: `python server.py`
- Health check path: `/health`

Set secrets and any deployment-specific proxy settings in the Render dashboard. For persistent user accounts and avatars, attach a persistent disk mounted at the configured data directory. Do not assume the free service filesystem survives restarts.

## Backups

Create a SQLite snapshot and avatar-file backup:

```bash
python backup.py
```

The archive is written to `backups/` (or to the directory passed as the first argument). It contains the SQLite database, avatar files, and JWT signing secret. The script uses SQLite's online backup API so committed WAL data is included. Avatar files are copied separately; stop avatar uploads/deletes during the backup if you require the database and avatar directory to represent exactly the same instant. The archive is created with owner-only permissions where supported.

Backups contain account data and a signing secret. Store them outside the web root, restrict access, and encrypt them before uploading to external storage. Keep multiple dated copies on storage that is independent from the application host. Keep deployment environment secrets (for example `IDENTITY_KEY` and GitHub access tokens) separately in the hosting provider's secret manager.

To restore, stop the backend, extract the archive in a protected temporary location, then replace the corresponding `data/users.db`, `data/avatars/`, and `data/.jwt_secret` entries. Preserve file ownership and permissions, then start the backend. Do not restore an archive over a running database.

## Tests

Run the standard-library test suite:

```bash
python -m unittest discover -s tests -v
```

## Administration

`admin.py` is a local file-command helper for the running backend. It reads the generated session token from `data/.admin_session` and writes command files under `data/`. Run it from the project directory on the same host/filesystem as the backend. Do not expose the `data/` directory or its contents publicly.
