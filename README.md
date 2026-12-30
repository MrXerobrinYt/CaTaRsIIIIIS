# CATARSIS

CATARSIS is the Altare control panel and gateway, paired with a Discord bot and the existing external Figura Unchained backend.

- Gateway and panel: Python 3.11 / aiohttp.
- Discord bot: Node.js / discord.js 14. It provides `/panel`, Squad role self-service, RPM application forms, and administrator review.
- Figura Backend remains at `https://arch-family.sryze.cc`; the gateway proxies HTTP and WebSocket traffic to `FIGURA_BACKEND_URL`.

The Altare image is built from `deploy/altare-one-server/Dockerfile.altare` (the GitHub Actions Altare image workflows use this file). The root `Dockerfile` remains the standalone Figura Backend image. It packages the gateway and real bot; the standalone Figura backend source remains in the repository for maintenance but is not copied into the Altare image.

Set secrets in Altare environment variables, not in Git. Mount persistent storage at `/app/data`; pending applications are stored in `/app/data/bot`. Set `FIGURA_BACKEND_URL=https://arch-family.sryze.cc` and keep the Figura Cloud IP unchanged during the initial gateway test. For the GUFF registration panel, optionally set `INTRO_CHANNEL_ID` and `FAQ_CHANNEL_ID` to the IDs of the `ознакомление` and `faq-чсв` text channels. If omitted, the bot looks up those exact channel names when `/panel` is posted.

Local checks: `python -m unittest discover -s tests -v`, `node --check bot/src/index.js`, and `npm ci --prefix bot && npm test --prefix bot`.
