"""Single-server CATARSIS gateway for Altare.

One public listener serves the control panel and reverse-proxies Figura HTTP
and WebSocket endpoints to the existing aiohttp backend on localhost.
"""
from __future__ import annotations

import asyncio
import base64
import hmac
import html
import os
import signal
import sys
import time
from pathlib import Path
from typing import Optional

from control_center import ControlCenter

from aiohttp import ClientSession, ClientTimeout, WSMsgType, web

ROOT = Path(__file__).resolve().parents[2]
FIGURA_BACKEND_URL = os.getenv("FIGURA_BACKEND_URL", "").strip().rstrip("/")
PUBLIC_PORT = int(os.getenv("PORT") or os.getenv("SERVER_PORT") or "8080")
PANEL_USER = os.getenv("PANEL_USER", "admin")
PANEL_PASSWORD = os.getenv("PANEL_PASSWORD", "")
BOT_SERVER_NAME = os.getenv("BOT_SERVER_NAME", "Altare · Amsterdam")

HOP_HEADERS = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailers", "transfer-encoding", "upgrade", "host",
}

PANEL_HTML = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#100b20"><title>CATARSIS Control Panel</title>
<style>
:root{color-scheme:dark;--bg:#100b20;--surface:#1a1230;--surface2:#24183d;--line:#493365;--text:#f4edff;--muted:#b7a7ce;--green:#72e0b0;--red:#ff829c;--amber:#f4c66b;--blue:#c4a0ff}
*{box-sizing:border-box}html,body{min-height:100%;background-color:var(--bg)}body{min-height:100vh;margin:0;background:radial-gradient(900px 520px at 8% -10%,#40215f 0,transparent 62%),radial-gradient(700px 420px at 100% 10%,#271747 0,transparent 60%),var(--bg);background-attachment:fixed;color:var(--text);font:15px/1.5 system-ui,-apple-system,Segoe UI,Arial,sans-serif}
main{width:min(1180px,100%);margin:0 auto;padding:30px 22px 48px}.header{display:flex;align-items:center;justify-content:space-between;gap:18px;margin-bottom:24px}.brand{display:flex;align-items:center;gap:14px}.logo{width:44px;height:44px;border-radius:13px;background:linear-gradient(145deg,#d0a6ff,#7545c6);display:grid;place-items:center;color:#1a0d2b;font-weight:900;font-size:19px}.eyebrow{font-size:11px;letter-spacing:.16em;color:var(--blue);font-weight:750}.header h1{font-size:27px;line-height:1.15;margin:2px 0}.subtitle{font-size:13px;color:var(--muted)}.header-actions{display:flex;align-items:center;gap:10px}.overall{border:1px solid var(--line);border-radius:999px;padding:8px 13px;font-size:12px;color:var(--muted);white-space:nowrap}.btn{border:1px solid #684b91;background:#382354;color:#e8f3ff;border-radius:10px;padding:9px 13px;font-weight:650;font-size:13px;cursor:pointer}.btn:hover{background:#503071}.btn:disabled{opacity:.55;cursor:wait}
.section-title{font-size:15px;margin:26px 0 12px;font-weight:750}.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}.metric,.service,.wide{background:linear-gradient(145deg,var(--surface2),var(--surface));border:1px solid var(--line);border-radius:15px;padding:17px;min-width:0}.metric-label{color:var(--muted);font-size:12px}.metric-value{font-size:25px;font-weight:800;letter-spacing:-.03em;margin-top:5px;overflow-wrap:anywhere}.metric-note{font-size:11px;color:var(--muted);margin-top:3px}.services{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:13px}.service-head{display:flex;justify-content:space-between;align-items:center;gap:10px}.service-name{font-weight:750;font-size:16px}.tag{border-radius:99px;padding:4px 9px;font-size:11px;font-weight:750;background:#38284f;color:#c7b5df;white-space:nowrap}.tag.ok{background:#183d37;color:var(--green)}.tag.bad{background:#4b263d;color:var(--red)}.tag.warn{background:#49351f;color:var(--amber)}.service-desc{color:var(--muted);font-size:12px;margin:9px 0 13px;min-height:36px}.service-details{font-size:12px;color:#d4c8e5;display:grid;gap:7px}.service-location{display:grid;gap:3px;padding:10px 11px;margin:2px 0 8px;border:1px solid #624681;background:linear-gradient(135deg,#382451,#281b3d);border-radius:10px}.service-location span{font-size:10px;text-transform:uppercase;letter-spacing:.1em;color:#c0a6e2;font-weight:750}.service-location a,.service-location b{font-size:13px;font-weight:750;color:#e3c9ff;overflow-wrap:anywhere;text-decoration:none}.service-location a:hover{text-decoration:underline}.actions{display:flex;gap:8px;margin-top:15px;flex-wrap:wrap}.wide-grid{display:grid;grid-template-columns:1.2fr .8fr;gap:13px}.wide h3{margin:0 0 12px;font-size:14px}.kv{display:flex;justify-content:space-between;gap:12px;border-top:1px solid #49365f;padding:9px 0;font-size:12px}.kv span:first-child{color:var(--muted)}.kv span:last-child{text-align:right;overflow-wrap:anywhere}.note{color:var(--muted);font-size:12px;line-height:1.65;margin-top:18px}.loading{color:var(--amber)}.good{color:var(--green)}.badtext{color:var(--red)}
@media(max-width:850px){.metrics{grid-template-columns:repeat(2,minmax(0,1fr))}.services{grid-template-columns:1fr}.wide-grid{grid-template-columns:1fr}.service-desc{min-height:0}}
@media(max-width:520px){main{padding:20px 13px 34px}.header{align-items:flex-start;flex-direction:column}.header-actions{width:100%;justify-content:space-between}.header h1{font-size:23px}.metric{padding:13px}.metric-value{font-size:21px}}
</style></head><body><main>
<header class="header"><div class="brand"><div class="logo">C</div><div><div class="eyebrow">CATARSIS · CONTROL CENTER</div><h1>Панель управления</h1><div class="subtitle">Единый сервер Altare · состояние сервисов в реальном времени</div></div></div><div class="header-actions"><div class="overall" id="overall">Загрузка данных…</div><button class="btn" id="refreshBtn" onclick="refresh(true)">Обновить</button></div></header>
<div class="section-title">Ресурсы контейнера</div>
<div class="metrics">
<div class="metric"><div class="metric-label">CPU</div><div class="metric-value" id="cpuValue">—</div><div class="metric-note">Использование лимита контейнера</div></div>
<div class="metric"><div class="metric-label">Оперативная память</div><div class="metric-value" id="memoryValue">—</div><div class="metric-note" id="memoryNote">Память контейнера</div></div>
<div class="metric"><div class="metric-label">Диск</div><div class="metric-value" id="diskValue">—</div><div class="metric-note" id="diskNote">Файловая система /app</div></div>
<div class="metric"><div class="metric-label">Автовосстановление</div><div class="metric-value" style="font-size:19px">Активно</div><div class="metric-note">Контроль процесса Discord-бота</div></div>
</div>
<div class="section-title">Состояние компонентов</div>
<div class="services">
<section class="service"><div class="service-head"><div class="service-name">Figura Backend</div><span class="tag" id="figuraTag">Проверка</span></div><div class="service-desc">Внешний Figura Backend · HTTP API и WebSocket</div><div class="service-details"><div class="service-location"><span>Рабочий адрес</span><a id="figuraAddress" href="#" target="_blank" rel="noopener">Определяется…</a></div><div id="figuraProcess">Размещение: внешний сервер</div><div id="figuraPid">Локальный процесс: отсутствует</div><div id="figuraHealth">HTTP health: —</div><div id="figuraHttp">HTTP-код: —</div><div id="figuraOnline">Игроков онлайн: —</div><div id="figuraVersion">Версия: —</div><div id="figuraAssets">Ассеты: —</div><div id="figuraChecked">Последняя проверка: —</div><div id="figuraInternal">Внутренний адрес: —</div></div><div class="actions"><span class="muted">Перезапуск выполняется на сервере Figura</span></div></section>
<section class="service"><div class="service-head"><div class="service-name">Discord Bot</div><span class="tag" id="botTag">Проверка</span></div><div class="service-desc">Discord-бот сообщества · роли, анкеты RPM и модерация заявок.</div><div class="service-details"><div class="service-location"><span>Сервер размещения</span><b id="botServer">__BOT_SERVER_NAME__</b></div><div id="botProcess">Процесс: —</div><div id="botPid">PID процесса: —</div><div>Режим: Discord Gateway</div><div>Подключение: по DISCORD_TOKEN</div><div>Команды: /panel</div></div><div class="actions"><button class="btn" onclick="restart('bot')">Перезапустить бота</button></div></section>
<section class="service"><div class="service-head"><div class="service-name">CATARSIS Gateway</div><span class="tag ok" id="gatewayTag">Работает</span></div><div class="service-desc">Отдельный статус входящего HTTP/WebSocket шлюза.</div><div class="service-details"><div id="gatewayHealth">Проверка шлюза: —</div><div id="gatewayPort">Публичный порт приложения: —</div><div id="figuraUpstream">Figura upstream: —</div><div>Панель: доступна после авторизации</div></div></section>
<section class="service"><div class="service-head"><div class="service-name">Хранилище Figura</div><span class="tag ok">Настроено</span></div><div class="service-desc">База пользователей, секрет подписи и аватары Figura.</div><div class="service-details"><div>Папка: /app/data</div><div>База пользователей: data/users.db</div><div>Секрет подписи: data/.jwt_secret</div><div>Аватары: data/avatars</div><div>Автообновление ассетов: отключено</div><div id="storageMode">Режим хранилища: на сервере Figura</div></div></section>
</div>
<div class="wide-grid" style="margin-top:13px"><section class="wide"><h3>WebSocket Figura</h3><div class="kv"><span>Состояние</span><span id="wsState">—</span></div><div class="kv"><span>Попытки подключения</span><span id="wsAttempts">—</span></div><div class="kv"><span>Последний путь</span><span id="wsPath">—</span></div><div class="kv"><span>Последняя ошибка</span><span id="wsError">—</span></div></section><section class="wide"><h3>Входящий трафик</h3><div class="kv"><span>Последний запрос</span><span id="incoming">—</span></div></section></div>
<section class="wide" style="margin-top:13px"><div class="service-head"><h3 style="margin:0">Журнал CATARSIS</h3><button class="btn" onclick="loadLogs()">Обновить журнал</button></div><div class="service-desc">Последние записи приложения. Хранятся в памяти контейнера; после перезапуска история очищается.</div><pre id="logOutput" style="margin:0;max-height:360px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;background:#0b0813;border:1px solid #49365f;border-radius:10px;padding:12px;color:#d9c9ed;font:12px/1.55 ui-monospace,SFMono-Regular,Consolas,monospace">Загрузка журнала…</pre></section>
<div class="note">Статус и техническая информация показаны отдельно для каждого компонента. Автоматическое обновление статусов — каждые 10 секунд.</div>
</main><script>
const el=id=>document.getElementById(id);
const figuraAddress=el('figuraAddress');figuraAddress.textContent='Определяется…';figuraAddress.href='#';
function tag(id,text,state){const e=el(id);e.textContent=text;e.className='tag '+state}
async function refresh(manual=false){const b=el('refreshBtn');if(manual){b.disabled=true;b.textContent='Обновление…'}try{const r=await fetch('/_catarsis/status',{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status);const d=await r.json();
el('figuraInternal').textContent='Локальный Figura Backend на Altare отсутствует';figuraAddress.textContent=d.figura.address||'Не настроен';figuraAddress.href=d.figura.address||'#';el('figuraUpstream').textContent='Figura upstream: '+(d.figura.address||'не настроен');el('gatewayPort').textContent='Публичный порт приложения: '+d.gateway_port;tag('figuraTag',d.figura.health?'Backend доступен':(d.figura.http_status?'Ошибка HTTP '+d.figura.http_status:'Backend недоступен'),d.figura.health?'ok':'bad');el('figuraProcess').textContent='Размещение: внешний сервер';el('figuraPid').textContent='Локальный процесс: отсутствует';el('figuraOnline').textContent='Игроков онлайн: '+(d.figura.online??'нет данных');el('figuraVersion').textContent='Версия: '+(d.figura.version??'—');el('figuraAssets').textContent='Ассеты: '+(d.figura.assets===true?'загружены':d.figura.assets===false?'не загружены':'нет данных');el('figuraHealth').textContent='HTTP health: '+(d.figura.health?'доступен':'недоступен');el('figuraHttp').textContent='HTTP-код: '+(d.figura.http_status??'нет ответа');el('storageMode').textContent='Хранилище находится на внешнем сервере Figura';el('figuraChecked').textContent='Последняя проверка: '+new Date().toLocaleTimeString();
tag('botTag',d.bot.running?'Процесс запущен':'Остановлен',d.bot.running?'ok':'bad');el('botProcess').textContent='Процесс: '+(d.bot.running?'работает':'не работает');el('botPid').textContent='PID: '+(d.bot.pid??'—');
el('gatewayHealth').textContent='Проверка шлюза: '+(d.gateway?'пройдена':'ошибка');tag('gatewayTag',d.gateway?'Работает':'Проблема',d.gateway?'ok':'bad');
el('wsState').textContent='Состояние: '+(d.websocket.state||'не проверялось');el('wsAttempts').textContent='Попытки подключения: '+(d.websocket.attempts??0);el('wsPath').textContent='Последний путь: '+(d.websocket.path||'—');el('wsError').textContent='Последняя ошибка: '+(d.websocket.error||'нет');el('incoming').textContent='Последний запрос: '+(d.last_incoming.method||'—')+' '+(d.last_incoming.path||'—')+' · '+(d.last_incoming.updated_at?new Date(d.last_incoming.updated_at*1000).toLocaleString():'—');el('overall').textContent=d.figura.health?'Figura Backend доступен':'Требуется внимание';el('overall').className='overall '+(d.figura.health?'good':'loading');
}catch(e){el('overall').textContent='Ошибка получения статуса';el('overall').className='overall badtext'}finally{if(manual){b.disabled=false;b.textContent='Обновить'}}}
async function restart(s){if(!confirm('Перезапустить '+s+'?'))return;try{const r=await fetch('/_catarsis/restart/'+s,{method:'POST'});if(!r.ok)throw Error('HTTP '+r.status);alert('Команда перезапуска отправлена.');setTimeout(()=>refresh(),1500)}catch(e){alert('Не удалось перезапустить: '+e.message)}}
async function loadLogs(){try{const r=await fetch('/_catarsis/logs?limit=200',{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status);const d=await r.json();el('logOutput').textContent=(d.lines||[]).map(x=>new Date(x.time*1000).toLocaleTimeString()+'  '+x.message).join('\\n')||'Записей пока нет';const p=el('logOutput');p.scrollTop=p.scrollHeight}catch(e){el('logOutput').textContent='Не удалось загрузить журнал: '+e.message}}
async function refreshResources(){try{const r=await fetch('/_catarsis/status',{cache:'no-store'});if(!r.ok)return;const d=await r.json(),x=d.system||{};el('cpuValue').textContent=x.cpu_percent==null?'—':x.cpu_percent+'%';el('memoryValue').textContent=x.memory_used_mb==null?'—':(x.memory_used_mb/1024).toFixed(2)+' / '+(x.memory_total_mb/1024).toFixed(2)+' GB';el('memoryNote').textContent=x.memory_percent==null?'Данные cgroup недоступны':x.memory_percent+'% от лимита';el('diskValue').textContent=x.disk_used_gb==null?'—':x.disk_used_gb+' / '+x.disk_total_gb+' GB';el('diskNote').textContent=x.disk_percent==null?'Данные недоступны':x.disk_percent+'% занято'}catch(e){}}
refresh();loadLogs();refreshResources();setInterval(()=>refresh(),10000);setInterval(()=>{refreshResources();loadLogs()},15000);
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


async def _forward_bot_logs(proc: asyncio.subprocess.Process):
    if proc.stdout is None:
        return
    while True:
        line = await proc.stdout.readline()
        if not line:
            break
        message = line.decode("utf-8", errors="replace").rstrip()
        if message:
            print(f"[DISCORD-BOT] {message}", flush=True)


async def spawn_bot(app: web.Application) -> asyncio.subprocess.Process:
    proc = await asyncio.create_subprocess_exec(
        "node", str(ROOT / "bot" / "src" / "index.js"),
        cwd=str(ROOT / "bot"), env=os.environ.copy(),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )
    app["bot_log_task"] = asyncio.create_task(_forward_bot_logs(proc))
    return proc


async def on_startup(app: web.Application):
    app["session"] = ClientSession(timeout=ClientTimeout(total=60, sock_connect=10))
    app["control_center"] = ControlCenter()
    app["control_center"].install()
    app["bot_lock"] = asyncio.Lock()
    app["bot"] = await spawn_bot(app)
    app["bot_recovery_task"] = asyncio.create_task(recover_bot(app))
    print(f"[CATARSIS] Gateway listening on 0.0.0.0:{PUBLIC_PORT}")
    if FIGURA_BACKEND_URL:
        print(f"[CATARSIS] Figura remote upstream: {FIGURA_BACKEND_URL}")
    else:
        print("[CATARSIS] WARNING: FIGURA_BACKEND_URL is not set; Figura proxy is disabled.")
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
    recovery = app.get("bot_recovery_task")
    if recovery:
        recovery.cancel()
        try:
            await recovery
        except asyncio.CancelledError:
            pass
    await stop_process(app.get("bot"))
    session = app.get("session")
    if session and not session.closed:
        await session.close()


async def panel(request: web.Request):
    page = PANEL_HTML.replace("__BOT_SERVER_NAME__", html.escape(BOT_SERVER_NAME))
    return web.Response(text=page, content_type="text/html")


async def health(request: web.Request):
    return web.json_response({"status": "ok", "service": "catarsis-gateway"})


async def status(request: web.Request):
    result = {}
    result["system"] = request.app["control_center"].system_snapshot()
    result["websocket"] = dict(request.app.get("ws_diag", {
        "attempts": 0, "state": "not_tested",
        "path": None, "protocols": [], "error": None,
        "updated_at": None,
    }))
    result["last_incoming"] = dict(request.app.get("last_incoming", {
        "method": None, "path": None, "upgrade": None,
        "host": None, "updated_at": None,
    }))
    result["figura"] = {
        "running": False,
        "pid": None,
        "port": None,
        "remote": True,
        "address": FIGURA_BACKEND_URL or None,
        "health": False,
        "http_status": None,
        "online": None,
        "version": None,
        "assets": None,
    }
    if FIGURA_BACKEND_URL:
        try:
            async with request.app["session"].get(
                f"{FIGURA_BACKEND_URL}/health",
                timeout=ClientTimeout(total=15, sock_connect=10),
            ) as response:
                result["figura"]["health"] = response.status == 200
                result["figura"]["http_status"] = response.status
                result["figura"]["running"] = response.status == 200
                if response.status == 200:
                    try:
                        health_data = await response.json(content_type=None)
                        result["figura"]["online"] = health_data.get("online")
                        result["figura"]["version"] = health_data.get("version")
                        result["figura"]["assets"] = health_data.get("assets")
                    except (ValueError, AttributeError):
                        pass
        except Exception as exc:
            result["figura"]["health_error"] = f"{type(exc).__name__}: {exc}"
    else:
        result["figura"]["health_error"] = "FIGURA_BACKEND_URL is not configured"
    proc = request.app.get("bot")
    result["bot"] = {
        "running": proc is not None and proc.returncode is None,
        "pid": proc.pid if proc is not None and proc.returncode is None else None,
        "port": None,
    }
    result["gateway"] = True
    result["gateway_port"] = PUBLIC_PORT
    return web.json_response(result)


async def restart(request: web.Request):
    name = request.match_info["service"]
    if name == "figura":
        raise web.HTTPConflict(text="Figura is hosted externally. Restart it on its hosting provider.")
    elif name == "bot":
        async with request.app["bot_lock"]:
            await stop_process(request.app.get("bot"))
            request.app["bot"] = await spawn_bot(request.app)
    else:
        raise web.HTTPNotFound()
    return web.json_response({"ok": True, "service": name})


async def logs(request: web.Request):
    try:
        limit = min(max(int(request.query.get("limit", "200")), 1), 500)
    except ValueError:
        raise web.HTTPBadRequest(text="limit must be an integer")
    return web.json_response({"lines": request.app["control_center"].tail(limit)})


async def recover_bot(app: web.Application):
    """Restart only the child bot process, with backoff and no lock held during waits."""
    delay = 2
    while True:
        proc = app.get("bot")
        if proc is not None:
            try:
                await asyncio.wait_for(proc.wait(), timeout=60)
                delay = min(delay * 2, 60)
            except asyncio.TimeoutError:
                # The bot stayed alive for a full minute; reset the retry delay.
                delay = 2
                continue

        # Do not block a manual restart while waiting for the retry delay.
        async with app["bot_lock"]:
            if app.get("bot") is not proc:
                continue
        print(f"[CATARSIS][RECOVERY] Discord bot stopped; retrying in {delay}s", flush=True)
        await asyncio.sleep(delay)

        async with app["bot_lock"]:
            if app.get("bot") is not proc:
                continue
            try:
                app["bot"] = await spawn_bot(app)
                print(f"[CATARSIS][RECOVERY] Discord bot restarted pid={app['bot'].pid}", flush=True)
            except Exception as exc:
                print(f"[CATARSIS][RECOVERY][ERROR] {type(exc).__name__}: {exc}", flush=True)
                delay = min(delay * 2, 60)


async def proxy_websocket(request: web.Request):
    if not FIGURA_BACKEND_URL:
        raise web.HTTPServiceUnavailable(text="Figura backend URL is not configured")
    upstream_url = FIGURA_BACKEND_URL + str(request.rel_url)
    # WebSocket handshake headers are hop-by-hop. Let aiohttp create a fresh
    # upstream handshake instead of forwarding the client's key/extensions.
    protocols = [
        item.strip()
        for value in request.headers.getall("Sec-WebSocket-Protocol", [])
        for item in value.split(",")
        if item.strip()
    ]
    diag = request.app["ws_diag"]
    diag.update({
        "attempts": diag.get("attempts", 0) + 1,
        "state": "incoming",
        "path": request.path,
        "protocols": protocols,
        "error": None,
        "updated_at": int(time.time()),
    })
    client_ws = web.WebSocketResponse(
        protocols=protocols, autoping=True, heartbeat=30, max_msg_size=0
    )
    await client_ws.prepare(request)
    headers = {
        k: v for k, v in request.headers.items()
        if k.lower() not in HOP_HEADERS
        and not k.lower().startswith("sec-websocket-")
        and k.lower() not in {"x-forwarded-for", "cf-connecting-ip", "x-catarsis-real-ip"}
    }
    headers["X-CATARSIS-Real-IP"] = request.remote or "unknown"
    print(
        f"[CATARSIS][WS] incoming peer={request.remote or 'unknown'} "
        f"host={request.host} path={request.path} protocols={protocols!r}",
        flush=True,
    )
    try:
        upstream_ws_url = upstream_url.replace("https://", "wss://", 1).replace("http://", "ws://", 1)
        upstream_ws = await request.app["session"].ws_connect(
            upstream_ws_url, headers=headers, protocols=protocols,
            timeout=ClientTimeout(total=90, sock_connect=90),
            autoping=True, heartbeat=30, max_msg_size=0
        )
        diag.update({
            "state": "upstream_connected",
            "error": None,
            "updated_at": int(time.time()),
        })
        print(
            f"[CATARSIS][WS] upstream connected path={request.path} "
            f"protocol={upstream_ws.protocol!r}",
            flush=True,
        )
    except Exception as exc:
        diag.update({
            "state": "upstream_failed",
            "error": f"{type(exc).__name__}: {exc}",
            "updated_at": int(time.time()),
        })
        print(
            f"[CATARSIS][WS] upstream FAILED peer={request.remote or 'unknown'} "
            f"path={request.path} error={type(exc).__name__}: {exc}",
            flush=True,
        )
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
    if not FIGURA_BACKEND_URL:
        raise web.HTTPServiceUnavailable(text="Figura backend URL is not configured")
    upstream_url = FIGURA_BACKEND_URL + str(request.rel_url)
    headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP_HEADERS and k.lower() not in {"x-forwarded-for", "cf-connecting-ip", "x-catarsis-real-ip"}}
    headers["X-CATARSIS-Real-IP"] = request.remote or "unknown"
    body = await request.read()
    print(
        f"[CATARSIS][HTTP] incoming peer={request.remote or 'unknown'} "
        f"method={request.method} host={request.host} path={request.path}",
        flush=True,
    )
    async with request.app["session"].request(
        request.method, upstream_url, headers=headers, data=body,
        allow_redirects=False
    ) as upstream:
        print(
            f"[CATARSIS][HTTP] upstream response method={request.method} "
            f"path={request.path} status={upstream.status}",
            flush=True,
        )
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
    is_websocket = request.headers.get("Upgrade", "").lower() == "websocket"
    request.app["last_incoming"] = {
        "method": request.method,
        "path": request.path,
        "upgrade": "websocket" if is_websocket else "http",
        "host": request.host,
        "updated_at": int(time.time()),
    }
    print(
        f"[CATARSIS][IN] peer={request.remote or 'unknown'} "
        f"method={request.method} host={request.host} path={request.path} "
        f"upgrade={'websocket' if is_websocket else 'http'}",
        flush=True,
    )
    try:
        if is_websocket:
            return await proxy_websocket(request)
        return await proxy_http(request)
    except Exception as exc:
        print(
            f"[CATARSIS][ERROR] peer={request.remote or 'unknown'} "
            f"method={request.method} path={request.path} "
            f"error={type(exc).__name__}: {exc}",
            flush=True,
        )
        raise


def create_app() -> web.Application:
    app = web.Application(middlewares=[panel_auth_middleware], client_max_size=17 * 1024 * 1024)
    app["ws_diag"] = {
        "attempts": 0, "state": "not_tested",
        "path": None, "protocols": [], "error": None,
        "updated_at": None,
    }
    app["last_incoming"] = {
        "method": None, "path": None, "upgrade": None,
        "host": None, "updated_at": None,
    }
    app.on_startup.append(on_startup)
    app.on_cleanup.append(on_cleanup)
    app.router.add_get("/", panel)
    app.router.add_get("/_catarsis/health", health)
    app.router.add_get("/_catarsis/status", status)
    app.router.add_get("/_catarsis/logs", logs)
    app.router.add_post("/_catarsis/restart/{service}", restart)
    app.router.add_route("*", "/{tail:.*}", figura_proxy)
    return app


if __name__ == "__main__":
    if not PANEL_PASSWORD:
        print("[CATARSIS] Set PANEL_PASSWORD in Altare environment before exposing the panel.")
    web.run_app(create_app(), host="0.0.0.0", port=PUBLIC_PORT, access_log=None)
