# CATARSIS — Altare gateway with remote Figura on Render

Altare hosts only the CATARSIS panel, HTTP/WebSocket gateway, and the temporary
Discord bot placeholder. **The Figura backend process and its source code are
not included in the Altare Docker image.**

## Services on Altare

- CATARSIS control panel at `/`.
- HTTP and WebSocket reverse proxy to the remote Figura service.
- Temporary Discord bot placeholder (does not connect to Discord).

## Figura on Render

1. Create a Render Blueprint from this repository and choose branch
   `feature/figura-render`.
2. The root `render.yaml` creates `figura-unchained-backend` in Frankfurt.
3. Wait until Render reports the service as Live.
4. Verify `https://<service-name>.onrender.com/health` returns HTTP 200
   and JSON containing `"status": "ok"`.
5. Copy the service URL without a trailing slash.

## Altare configuration

Set these variables in the Altare app:

- `FIGURA_BACKEND_URL` — required; for example
  `https://figura-unchained-backend.onrender.com`.
- `PANEL_USER` — panel login.
- `PANEL_PASSWORD` — a long unique password; never commit it to GitHub.
- `BOT_SERVER_NAME` — optional label shown in the panel.

The gateway listens on the app's allocated port (default `8080`). No separate
Figura port is required on Altare. After setting the variables, redeploy the
Altare app using the image built from this branch.

In Figura Cloud IP, use the public CATARSIS domain without an explicit port.
The gateway forwards Figura HTTP and WebSocket requests to Render.

## Panel monitoring

The panel checks Render's `/health` endpoint and displays the remote backend
address, HTTP status, and availability. A successful health check confirms
HTTP reachability only; it does not by itself prove a successful Minecraft
WebSocket session. Use the WebSocket diagnostics in `/_catarsis/status` to
inspect client connection attempts.

The remote Figura process must be restarted from the Render dashboard. The
Altare panel cannot restart a process running on Render.

## Free Render limitations

Render's free web service can sleep after inactivity, so the first connection
after idle time may take a while or time out. Its local filesystem is
ephemeral. User database, signing secret, and avatars can be lost on redeploy
or restart. This deployment is for connectivity testing; do not use it as
permanent storage for production user data without adding persistent storage
or an external database.

## Altare image

The Dockerfile copies only:
- `deploy/altare-one-server/app.py`
- `deploy/altare-one-server/bot_placeholder.py`
- `deploy/altare-one-server/requirements.txt`

It deliberately does not copy `server.py`, Figura modules, `.env.example`,
or the root backend requirements into the Altare image.
