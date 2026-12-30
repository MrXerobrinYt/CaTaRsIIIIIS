# CATARSIS on Altare

Altare runs the CATARSIS panel, HTTP/WebSocket gateway, and the real Discord bot in one container. Figura remains on `https://arch-family.sryze.cc`.

Build using `deploy/altare-one-server/Dockerfile.altare` (this is the Dockerfile used by the Altare image workflows); mount persistent storage at `/app/data`.

Required environment variables:
- `FIGURA_BACKEND_URL=https://arch-family.sryze.cc`
- `PANEL_USER`, `PANEL_PASSWORD`
- `DISCORD_TOKEN`, `CLIENT_ID`, `GUILD_ID`
- `ROLE_ID`, `APPROVED_ROLE_ID`, `APPLICATION_CHANNEL_ID`
- `BOT_SERVER_NAME=Altare`, `BOT_DATA_DIR=/app/data/bot`
- Optional: `INTRO_CHANNEL_ID` and `FAQ_CHANNEL_ID` for clickable `ознакомление` and `faq-чсв` channel mentions in `/panel`. If omitted, the bot searches for channels with those exact names.

Keep secrets in Altare's environment settings. Enable Server Members Intent in Discord, invite the bot with `bot` and `applications.commands` scopes, grant only the needed permissions, and move its highest role above roles it assigns.

The panel reports the bot process status. Container logs show Discord login and slash-command registration. Figura health is checked at `/health`; WebSocket state updates after a client attempts to connect through the gateway. Keep the existing Figura Cloud IP unchanged while testing.
