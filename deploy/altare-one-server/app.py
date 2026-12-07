"""Single-server CATARSIS gateway for Altare.

One public listener serves the control panel and reverse-proxies Figura HTTP
and WebSocket endpoints to the existing aiohttp backend on localhost.
"""
from __future__ import annotations

import asyncio
import base64
import hmac
import os
import signal
import sys
from pathlib import Path
from typing import Optional

from aiohttp import ClientSession, ClientTimeout, WSMsgType, web
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = (ROOT / "data").resolve()
FIGURA_PORT = int(os.getenv("FIGURA_PORT", "25372"))
PUBLIC_PORT = int(os.getenv("PORT") or os.getenv("SERVER_PORT") or "8080")
PANEL_USER = os.getenv("PANEL_USER", "admin")
PANEL_PASSWORD = os.getenv("PANEL_PASSWORD", "")

HOP_HEADERS = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailers", "transfer-encoding", "upgrade", "host",
}

PANEL_HTML = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CATARSIS PANEL</title>
<style>
:root{color-scheme:dark;--bg:#0b1018;--card:#141d2a;--line:#263449;--muted:#91a2b8;--fg:#edf3fa;--blue:#6aa9f5;--green:#48c78e;--red:#ff7373}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(900px 500px at 10% -10%,#1c3450 0,transparent 60%),var(--bg);color:var(--fg);font:15px system-ui,Segoe UI,sans-serif}
main{max-width:980px;margin:42px auto;padding:0 18px}.top{display:flex;justify-content:space-between;align-items:center;gap:16px;margin-bottom:24px}
h1{font-size:25px;margin:0;letter-spacing:.04em}.sub{color:var(--muted);margin-top:5px;font-size:13px}
.pill{border:1px solid var(--line);border-radius:99px;padding:7px 11px;color:var(--muted);font-size:12px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px}
.card{background:linear-gradient(145deg,#182333,#111925);border:1px solid var(--line);border-radius:15px;padding:18px}
.name{font-weight:650;font-size:16px}.meta{color:var(--muted);font-size:12px;margin-top:4px}
.state{margin-top:16px;font-weight:600}.up{color:var(--green)}.down{color:var(--red)}.wait{color:#e6bd68}
.actions{display:flex;gap:8px;margin-top:16px;flex-wrap:wrap}
button{border:1px solid #385273;background:#1b3049;color:#dcecff;border-radius:9px;padding:8px 12px;font:inherit;font-size:12px;cursor:pointer}
button:hover{background:#274464}.foot{color:var(--muted);font-size:12px;margin-top:22px;line-height:1.6}
</style></head><body><main>
<div class="top"><div><h1>CATARSIS PANEL</h1><div class="sub">Single-server control · Altare</div></div><div class="pill" id="overall">Проверка...</div></div>
<div class="grid">
<section class="card"><div class="name">Figura Backend</div><div class="meta">Python · aiohttp · HTTP / WebSocket</div><div class="state wait" id="figura">Проверка...</div><div class="actions"><button onclick="restart('figura')">Перезапустить</button></div></section>
<section class="card"><div class="name">Discord Bot</div><div class="meta">Временная заглушка · без подключения к Discord</div><div class="state wait" id="bot">Проверка...</div><div class="actions"><button onclick="restart('bot')">Перезапустить</button></div></section>
<section class="card"><div class="name">Gateway / Panel</div><div class="meta">Общий публичный порт</div><div class="state up">Работает</div><div class="meta">Figura проксируется без изменения API-путей.</div></section>
</div><div class="foot">Панель является локальным управляющим интерфейсом. Для входа используется PANEL_USER и PANEL_PASSWORD из настроек Altare. Не передавайте пароль третьим лицам.</div>
</main><script>
async function refresh(){try{const r=await fetch('/_catarsis/status',{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status);const d=await r.json();for(const k of ['figura','bot']){const e=document.getElementById(k);e.textContent=d[k].running?'Работает':'Остановлен';e.className='state '+(d[k].running?'up':'down')}document.getElementById('overall').textContent=d.figura.running&&d.bot.running?'Сервисы активны':'Есть проблема'}catch(e){document.getElementById('overall').textContent='Нет связи'}}
async function restart(s){if(!confirm('Перезапустить '+s+'?'))return;const r=await fetch('/_catarsis/restart/'+s,{method:'POST'});if(!r.ok)alert('Не удалось перезапустить: '+r.status);setTimeout(refresh,1200)}
refresh();setInterval(refresh,10000);
</script></body></html>"""


def authorized(request: web.Request) -> bool:
    if not PANEL_PASSWORD:
        return False
    raw = request.headers.get("Authorization", "")
    if not raw.startswith("Basic "):
        return False
    try:
        decoded = base64.b64decode(raw[6:], validate=True).decode("utf-8")
        user, password = decoded.split(":", 1)
    except Exception:
        return False
    return hmac.compare_digest(user, PANEL_USER) and hmac.compare_digest(password, PANEL_PASSWORD)


@web.middleware
async def panel_auth_middleware(request: web.Request, handler):
    if request.path == "/" or request.path.startswith("/_catarsis/"):
        if request.path == "/_catarsis/health":
            return await handler(request)
        if not authorized(request):
            raise web.HTTPUnauthorized(
                headers={"WWW-Authenticate": 'Basic realm="CATARSIS Panel", charset="UTF-8"'}
            )
    return await handler(request)


def child_env() -> dict[str, str]:
    env = os.environ.copy()
    defaults = dotenv_values(ROOT / ".env.example")
    for key, value in defaults.items():
        if value is not None:
            env.setdefault(key, str(value))
    env["IP"] = "127.0.0.1"
    env["PORT"] = str(FIGURA_PORT)
    env["AVATAR_DIR"] = str(DATA_DIR / "avatars")
    env["CUSTOM_REAL_IP_HEADER"] = "X-CATARSIS-Real-IP"
    env["PYTHONUNBUFFERED"] = "1"
    env["ASSETS_UPDATE_INTERVAL_HOURS"] = os.getenv("ASSETS_UPDATE_INTERVAL_HOURS", "0")
    return env


async def spawn_backend(app: web.Application) -> asyncio.subprocess.Process:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "avatars").mkdir(parents=True, exist_ok=True)
    return await asyncio.create_subprocess_exec(
        sys.executable, "server.py", cwd=str(ROOT), env=child_env()
    )


async def spawn_bot(app: web.Application) -> asyncio.subprocess.Process:
    return await asyncio.create_subprocess_exec(
        sys.executable, str(Path(__file__).with_name("bot_placeholder.py")),
        cwd=str(ROOT), env=os.environ.copy()
    )


async def on_startup(app: web.Application):
    app["session"] = ClientSession(timeout=ClientTimeout(total=60, sock_connect=10))
    app["backend"] = await spawn_backend(app)
    app["bot"] = await spawn_bot(app)
    await asyncio.sleep(1)
    print(f"[CATARSIS] Gateway listening on 0.0.0.0:{PUBLIC_PORT}; Figura upstream 127.0.0.1:{FIGURA_PORT}")
    if not PANEL_PASSWORD:
        print("[CATARSIS] WARNING: PANEL_PASSWORD is not set; panel login is disabled with HTTP 401.")


async def stop_process(proc: Optional[asyncio.subprocess.Process]):
    if proc is None or proc.returncode is not None:
        return
    proc.terminate()
    try:
        await asyncio.wait_for(proc.wait(), timeout=10)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()


async def on_cleanup(app: web.Application):
    await stop_process(app.get("bot"))
    await stop_process(app.get("backend"))
    session = app.get("session")
    if session and not session.closed:
        await session.close()


async def panel(request: web.Request):
    return web.Response(text=PANEL_HTML, content_type="text/html")


async def health(request: web.Request):
    return web.json_response({"status": "ok", "service": "catarsis-gateway"})


async def status(request: web.Request):
    result = {}
    for name in ("backend", "bot"):
        proc = request.app.get(name)
        result["figura" if name == "backend" else "bot"] = {
            "running": proc is not None and proc.returncode is None,
            "pid": proc.pid if proc is not None and proc.returncode is None else None,
        }
    return web.json_response(result)


async def restart(request: web.Request):
    name = request.match_info["service"]
    if name == "figura":
        await stop_process(request.app.get("backend"))
        request.app["backend"] = await spawn_backend(request.app)
    elif name == "bot":
        await stop_process(request.app.get("bot"))
        request.app["bot"] = await spawn_bot(request.app)
    else:
        raise web.HTTPNotFound()
    return web.json_response({"ok": True, "service": name})


async def proxy_websocket(request: web.Request):
    upstream_url = f"http://127.0.0.1:{FIGURA_PORT}{request.rel_url}"
    client_ws = web.WebSocketResponse(autoping=True, heartbeat=30, max_msg_size=0)
    await client_ws.prepare(request)
    headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP_HEADERS and k.lower() not in {"x-forwarded-for", "cf-connecting-ip", "x-catarsis-real-ip"}}
    headers["X-CATARSIS-Real-IP"] = request.remote or "unknown"
    try:
        upstream_ws = await request.app["session"].ws_connect(
            upstream_url, headers=headers, autoping=True, heartbeat=30, max_msg_size=0
        )
    except Exception:
        await client_ws.close(code=1011, message=b"Figura backend unavailable")
        return client_ws

    async def client_to_upstream():
        async for msg in client_ws:
            if msg.type == WSMsgType.TEXT:
                await upstream_ws.send_str(msg.data)
            elif msg.type == WSMsgType.BINARY:
                await upstream_ws.send_bytes(msg.data)
            elif msg.type == WSMsgType.PING:
                await upstream_ws.ping()
            elif msg.type == WSMsgType.PONG:
                await upstream_ws.pong()
            elif msg.type == WSMsgType.ERROR:
                break

    async def upstream_to_client():
        async for msg in upstream_ws:
            if msg.type == WSMsgType.TEXT:
                await client_ws.send_str(msg.data)
            elif msg.type == WSMsgType.BINARY:
                await client_ws.send_bytes(msg.data)
            elif msg.type == WSMsgType.PING:
                await client_ws.ping()
            elif msg.type == WSMsgType.PONG:
                await client_ws.pong()
            elif msg.type in (WSMsgType.CLOSE, WSMsgType.CLOSED, WSMsgType.ERROR):
                break

    tasks = [asyncio.create_task(client_to_upstream()), asyncio.create_task(upstream_to_client())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in tasks:
            task.cancel()
        await upstream_ws.close()
        await client_ws.close()
    return client_ws


async def proxy_http(request: web.Request):
    upstream_url = f"http://127.0.0.1:{FIGURA_PORT}{request.rel_url}"
    headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP_HEADERS and k.lower() not in {"x-forwarded-for", "cf-connecting-ip", "x-catarsis-real-ip"}}
    headers["X-CATARSIS-Real-IP"] = request.remote or "unknown"
    body = await request.read()
    async with request.app["session"].request(
        request.method, upstream_url, headers=headers, data=body,
        allow_redirects=False
    ) as upstream:
        response_headers = {
            k: v for k, v in upstream.headers.items()
            if k.lower() not in HOP_HEADERS and k.lower() not in {"content-length", "content-encoding"}
        }
        payload = await upstream.read()
        return web.Response(
            body=payload, status=upstream.status, reason=upstream.reason,
            headers=response_headers
        )


async def figura_proxy(request: web.Request):
    if request.headers.get("Upgrade", "").lower() == "websocket":
        return await proxy_websocket(request)
    return await proxy_http(request)


def create_app() -> web.Application:
    app = web.Application(middlewares=[panel_auth_middleware], client_max_size=17 * 1024 * 1024)
    app.on_startup.append(on_startup)
    app.on_cleanup.append(on_cleanup)
    app.router.add_get("/", panel)
    app.router.add_get("/_catarsis/health", health)
    app.router.add_get("/_catarsis/status", status)
    app.router.add_post("/_catarsis/restart/{service}", restart)
    app.router.add_route("*", "/{tail:.*}", figura_proxy)
    return app


if __name__ == "__main__":
    if not PANEL_PASSWORD:
        print("[CATARSIS] Set PANEL_PASSWORD in Altare environment before exposing the panel.")
    web.run_app(create_app(), host="0.0.0.0", port=PUBLIC_PORT, access_log=None)
