# CATARSIS — Altare gateway with external Figura backend

Altare hosts the CATARSIS panel, HTTP/WebSocket gateway, and a temporary
Discord bot placeholder. The Figura backend runs separately at the existing
address and is not included in the Altare Docker image.

## Existing Figura backend

Keep the current Figura Cloud IP unchanged:

`arch-family.sryze.cc`

The gateway connects to the same backend through its HTTPS origin:

`https://arch-family.sryze.cc`

The panel checks `/health` and reads the backend's online count, version,
and asset state. It also records incoming requests and WebSocket proxy
attempts. A successful HTTP health check proves reachability, not a complete
Minecraft WebSocket session.

## Altare configuration

Set these variables in the Altare app:

- `FIGURA_BACKEND_URL=https://arch-family.sryze.cc` — required; no trailing slash.
- `PANEL_USER` — panel login.
- `PANEL_PASSWORD` — a long unique password; never commit it to GitHub.
- `BOT_SERVER_NAME` — optional label shown in the panel.

The gateway listens on the app's allocated port. No extra Figura port is
needed for this reverse-proxy setup. After setting the variables, redeploy
the Altare app using the image built from this branch.

Keep the Figura Cloud IP in the Figura addon set to the existing address
`arch-family.sryze.cc` if clients connect directly to that backend. If you
intend clients to pass through the CATARSIS gateway instead, use the public
CATARSIS HTTPS domain in the addon; do not change this until that route has
been tested end-to-end.

## Panel monitoring

The panel refreshes every 10 seconds and displays:
- external backend availability and HTTP status;
- online player count, backend version, and asset state (when returned by /health);
- WebSocket attempts, latest state, path, and error;
- the last incoming request received by the gateway.

A WebSocket status of `not_tested` is normal until a Figura client attempts
to connect through the CATARSIS gateway. The remote Figura process must be
restarted on its own hosting provider; the Altare panel cannot restart it.

## Altare image

The Dockerfile copies only:
- `deploy/altare-one-server/app.py`
- `deploy/altare-one-server/bot_placeholder.py`
- `deploy/altare-one-server/requirements.txt`

It deliberately does not copy `server.py`, Figura modules, `.env.example`,
or the root backend requirements into the Altare image.
