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
import shutil
import time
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
STARTED_AT = time.time()

HOP_HEADERS = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailers", "transfer-encoding", "upgrade", "host",
}

PANEL_HTML = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#0b1220"><title>CATARSIS Control Panel</title>
<style>
:root{color-scheme:dark;--bg:#0b1220;--surface:#121d2d;--surface2:#172438;--line:#283b55;--text:#edf4ff;--muted:#9aabc1;--green:#43d49a;--red:#ff737d;--amber:#f4c66b;--blue:#77b7ff}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(850px 460px at 8% -10%,#1d3858 0,transparent 65%),var(--bg);color:var(--text);font:15px/1.5 system-ui,-apple-system,Segoe UI,Arial,sans-serif}
main{width:min(1180px,100%);margin:0 auto;padding:30px 22px 48px}.header{display:flex;align-items:center;justify-content:space-between;gap:18px;margin-bottom:24px}.brand{display:flex;align-items:center;gap:14px}.logo{width:44px;height:44px;border-radius:13px;background:linear-gradient(145deg,#36d5ae,#2d88d9);display:grid;place-items:center;color:#071522;font-weight:900;font-size:19px}.eyebrow{font-size:11px;letter-spacing:.16em;color:var(--blue);font-weight:750}.header h1{font-size:27px;line-height:1.15;margin:2px 0}.subtitle{font-size:13px;color:var(--muted)}.header-actions{display:flex;align-items:center;gap:10px}.overall{border:1px solid var(--line);border-radius:999px;padding:8px 13px;font-size:12px;color:var(--muted);white-space:nowrap}.btn{border:1px solid #38577b;background:#1c3654;color:#e8f3ff;border-radius:10px;padding:9px 13px;font-weight:650;font-size:13px;cursor:pointer}.btn:hover{background:#274a70}.btn:disabled{opacity:.55;cursor:wait}
.section-title{font-size:15px;margin:26px 0 12px;font-weight:750}.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}.metric,.service,.wide{background:linear-gradient(145deg,var(--surface2),var(--surface));border:1px solid var(--line);border-radius:15px;padding:17px;min-width:0}.metric-label{color:var(--muted);font-size:12px}.metric-value{font-size:25px;font-weight:800;letter-spacing:-.03em;margin-top:5px;overflow-wrap:anywhere}.metric-note{font-size:11px;color:var(--muted);margin-top:3px}.services{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:13px}.service-head{display:flex;justify-content:space-between;align-items:center;gap:10px}.service-name{font-weight:750;font-size:16px}.tag{border-radius:99px;padding:4px 9px;font-size:11px;font-weight:750;background:#25364c;color:var(--muted);white-space:nowrap}.tag.ok{background:#123d35;color:var(--green)}.tag.bad{background:#48252d;color:var(--red)}.tag.warn{background:#47391f;color:var(--amber)}.service-desc{color:var(--muted);font-size:12px;margin:9px 0 13px;min-height:36px}.service-details{font-size:12px;color:#c1cee0;display:grid;gap:5px}.actions{display:flex;gap:8px;margin-top:15px;flex-wrap:wrap}.wide-grid{display:grid;grid-template-columns:1.2fr .8fr;gap:13px}.wide h3{margin:0 0 12px;font-size:14px}.kv{display:flex;justify-content:space-between;gap:12px;border-top:1px solid #26374e;padding:9px 0;font-size:12px}.kv span:first-child{color:var(--muted)}.kv span:last-child{text-align:right;overflow-wrap:anywhere}.note{color:var(--muted);font-size:12px;line-height:1.65;margin-top:18px}.loading{color:var(--amber)}.good{color:var(--green)}.badtext{color:var(--red)}
@media(max-width:850px){.metrics{grid-template-columns:repeat(2,minmax(0,1fr))}.services{grid-template-columns:1fr}.wide-grid{grid-template-columns:1fr}.service-desc{min-height:0}}
@media(max-width:520px){main{padding:20px 13px 34px}.header{align-items:flex-start;flex-direction:column}.header-actions{width:100%;justify-content:space-between}.header h1{font-size:23px}.metric{padding:13px}.metric-value{font-size:21px}}
</style></head><body><main>
<header class="header"><div class="brand"><div class="logo">C</div><div><div class="eyebrow">CATARSIS · CONTROL CENTER</div><h1>Панель управления</h1><div class="subtitle">Единый сервер Altare · состояние сервисов в реальном времени</div></div></div><div class="header-actions"><div class="overall" id="overall">Загрузка данных…</div><button class="btn" id="refreshBtn" onclick="refresh(true)">Обновить</button></div></header>
<div class="section-title">Ресурсы контейнера</div>
<div class="metrics">
<div class="metric"><div class="metric-label">Оперативная память</div><div class="metric-value" id="ramValue">—</div><div class="metric-note" id="ramNote">Получение данных</div></div>
<div class="metric"><div class="metric-label">Диск данных</div><div class="metric-value" id="diskValue">—</div><div class="metric-note" id="diskNote">Папка /app/data</div></div>
<div class="metric"><div class="metric-label">Нагрузка системы</div><div class="metric-value" id="loadValue">—</div><div class="metric-note">Средняя нагрузка Linux (load average)</div></div>
<div class="metric"><div class="metric-label">Время работы</div><div class="metric-value" id="uptimeValue">—</div><div class="metric-note">С момента запуска панели</div></div>
</div>
<div class="section-title">Сервисы</div>
<div class="services">
<section class="service"><div class="service-head"><div class="service-name">Figura Backend</div><span class="tag" id="figuraTag">Проверка</span></div><div class="service-desc">Python · aiohttp · HTTP API и WebSocket</div><div class="service-details"><div id="figuraProcess">Процесс: —</div><div id="figuraHealth">HTTP health: —</div><div id="figuraPid">PID: —</div></div><div class="actions"><button class="btn" onclick="restart('figura')">Перезапустить Figura</button></div></section>
<section class="service"><div class="service-head"><div class="service-name">Discord Bot</div><span class="tag" id="botTag">Проверка</span></div><div class="service-desc">Временная заглушка. Реальный Discord-бот пока не подключён.</div><div class="service-details"><div id="botProcess">Процесс: —</div><div id="botPid">PID: —</div><div>Подключение к Discord: отключено</div></div><div class="actions"><button class="btn" onclick="restart('bot')">Перезапустить заглушку</button></div></section>
<section class="service"><div class="service-head"><div class="service-name">CATARSIS Gateway</div><span class="tag ok" id="gatewayTag">Работает</span></div><div class="service-desc">Главный входящий HTTP/WebSocket шлюз</div><div class="service-details"><div>Публичный порт: <b>8080</b></div><div>Figura upstream: <b>127.0.0.1:25372</b></div><div id="gatewayHealth">Проверка: —</div></div></section>
</div>
<div class="section-title">Информация о системе</div>
<div class="wide-grid">
<section class="wide"><h3>Состояние и соединение</h3><div class="kv"><span>Проверка Figura</span><span id="checkTime">—</span></div><div class="kv"><span>HTTP-код Figura</span><span id="httpCode">—</span></div><div class="kv"><span>Папка постоянных данных</span><span>/app/data</span></div><div class="kv"><span>Автообновление ассетов</span><span>Отключено</span></div></section>
<section class="wide"><h3>Примечание</h3><div class="service-details">Показатели RAM, диска и нагрузки относятся к текущему контейнеру. Это не квоты всей команды Altare. Статистика Altare и история деплоев здесь пока не подключены.</div></section>
</div>
<div class="note">Обновление данных автоматически каждые 10 секунд. Не передавайте данные входа от панели третьим лицам.</div>
</main><script>
const el=id=>document.getElementById(id);
function tag(id,text,state){const e=el(id);e.textContent=text;e.className='tag '+state}
function fmtBytes(n){if(n===null||n===undefined)return 'Недоступно';const u=['Б','КБ','МБ','ГБ','ТБ'];let i=0;while(n>=1024&&i<u.length-1){n/=1024;i++}return n.toFixed(i===0?0:1)+' '+u[i]}
function fmtUptime(s){s=Math.max(0,Math.floor(s||0));const d=Math.floor(s/86400);s%=86400;const h=Math.floor(s/3600);s%=3600;const m=Math.floor(s/60);return (d?d+' д ':'')+(h?h+' ч ':'')+m+' мин'}
async function refresh(manual=false){const b=el('refreshBtn');if(manual){b.disabled=true;b.textContent='Обновление…'}try{const r=await fetch('/_catarsis/status',{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status);const d=await r.json();
tag('figuraTag',d.figura.running?'Процесс запущен':'Остановлен',d.figura.running?'ok':'bad');el('figuraProcess').textContent='Процесс: '+(d.figura.running?'работает':'не работает');el('figuraPid').textContent='PID: '+(d.figura.pid??'—');el('figuraHealth').textContent='HTTP health: '+(d.figura.health?'доступен':'недоступен');
tag('botTag',d.bot.running?'Процесс запущен':'Остановлен',d.bot.running?'ok':'bad');el('botProcess').textContent='Процесс: '+(d.bot.running?'работает':'не работает');el('botPid').textContent='PID: '+(d.bot.pid??'—');
el('gatewayHealth').textContent='Проверка: '+(d.gateway?'пройдена':'ошибка');tag('gatewayTag',d.gateway?'Работает':'Проблема',d.gateway?'ok':'bad');
el('overall').textContent=d.figura.running&&d.figura.health&&d.bot.running?'Все процессы активны':'Требуется внимание';el('overall').className='overall '+(d.figura.running&&d.figura.health&&d.bot.running?'good':'loading');
el('ramValue').textContent=d.memory?fmtBytes(d.memory.used)+' / '+fmtBytes(d.memory.total):'Недоступно';el('ramNote').textContent=d.memory?'Использовано '+d.memory.percent+'%':'Нет данных /proc/meminfo';
el('diskValue').textContent=d.disk?fmtBytes(d.disk.used)+' / '+fmtBytes(d.disk.total):'Недоступно';el('diskNote').textContent=d.disk?'Свободно '+fmtBytes(d.disk.free):'Не удалось прочитать папку данных';
el('loadValue').textContent=d.load?d.load.join(' · '):'Недоступно';el('uptimeValue').textContent=fmtUptime(d.uptime);el('checkTime').textContent=new Date().toLocaleTimeString();el('httpCode').textContent=d.figura.http_status??'Нет ответа';
}catch(e){el('overall').textContent='Ошибка получения статуса';el('overall').className='overall badtext'}finally{if(manual){b.disabled=false;b.textContent='Обновить'}}}
async function restart(s){if(!confirm('Перезапустить '+s+'?'))return;try{const r=await fetch('/_catarsis/restart/'+s,{method:'POST'});if(!r.ok)throw Error('HTTP '+r.status);alert('Команда перезапуска отправлена.');setTimeout(()=>refresh(),1500)}catch(e){alert('Не удалось перезапустить: '+e.message)}}
refresh();setInterval(()=>refresh(),10000);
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
    try:
        async with request.app["session"].get(
            f"http://127.0.0.1:{FIGURA_PORT}/health",
            timeout=ClientTimeout(total=3),
        ) as response:
            result["figura"]["health"] = response.status == 200
            result["figura"]["http_status"] = response.status
    except Exception:
        result["figura"]["health"] = False
        result["figura"]["http_status"] = None
    try:
        mem = {}
        for line in Path("/proc/meminfo").read_text().splitlines():
            key, value = line.split(":", 1)
            mem[key] = int(value.strip().split()[0]) * 1024
        total = mem.get("MemTotal")
        available = mem.get("MemAvailable")
        if total and available is not None:
            used = total - available
            result["memory"] = {
                "total": total, "used": used,
                "percent": round(used * 100 / total, 1),
            }
    except Exception:
        result["memory"] = None
    try:
        usage = shutil.disk_usage(DATA_DIR)
        result["disk"] = {
            "total": usage.total, "used": usage.used, "free": usage.free,
        }
    except Exception:
        result["disk"] = None
    try:
        result["load"] = [round(x, 2) for x in os.getloadavg()]
    except (AttributeError, OSError):
        result["load"] = None
    result["uptime"] = int(time.time() - STARTED_AT)
    result["gateway"] = True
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
