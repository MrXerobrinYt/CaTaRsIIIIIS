# Figura Unchained Backend

This branch contains only the standalone Figura Unchained backend. CATARSIS, the Discord bot, and the Altare gateway are maintained separately on `main`.

## Render deployment

1. Open Render and choose **New → Blueprint**.
2. Select repository `MrXerobrinYt/CaTaRsIIIIIS`.
3. Set branch to `figura-backend-render`.
4. Render reads `render.yaml` and creates the Python web service.
5. Wait for the service to become **Live** and test `https://YOUR-SERVICE.onrender.com/health`.

Build command: `pip install -r requirements.txt`.
Start command: `python server.py`.
Health check: `/health`.

After confirming the backend works, its URL can be entered in CATARSIS as `FIGURA_BACKEND_URL=https://YOUR-SERVICE.onrender.com`. This branch does not change the active Figura server or Altare configuration by itself.

## Data persistence warning

The backend stores its SQLite database, JWT signing secret, logs, admin session file, and avatars in `data/`. Render Free has an ephemeral filesystem and may sleep when idle; data can be lost on restart or redeploy. For persistent accounts and avatars, attach a persistent disk mounted at `/opt/render/project/src/data` (paid Render feature) before production use. Back up `data/` before migrating.

## Local development

```bash
python -m venv .venv
# activate the environment
pip install -r requirements.txt
cp .env.example .env
python server.py
```

Run the backend tests with `python -m unittest discover -s tests -v` when the test suite is present. Never commit `.env`, `data/`, backups, access tokens, or private signing keys.
