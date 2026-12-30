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

PANEL_HTML = "<!doctype html>\n<html lang=\"ru\">\n<head>\n<meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n<meta name=\"theme-color\" content=\"#090812\"><title>CATARSIS — Control Center</title>\n<style>\n:root{color-scheme:dark;--bg:#090812;--panel:#11101b;--panel2:#171523;--line:#29253a;--text:#f5f1ff;--muted:#928ca7;--purple:#a879ff;--purple2:#7548d7;--green:#54dfaa;--red:#ff6b87;--amber:#f2c36c;--cyan:#73c9ff}\n*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:radial-gradient(ellipse at 75% -15%,#34205b 0,transparent 34%),radial-gradient(ellipse at 8% 45%,#1a1530 0,transparent 34%),var(--bg);color:var(--text);font:14px/1.5 Inter,ui-sans-serif,system-ui,-apple-system,\"Segoe UI\",sans-serif;min-height:100vh}\nbutton{font:inherit}.shell{min-height:100vh;display:grid;grid-template-columns:248px minmax(0,1fr)}.sidebar{position:sticky;top:0;height:100vh;padding:25px 17px;background:rgba(12,11,20,.88);border-right:1px solid var(--line);backdrop-filter:blur(18px);display:flex;flex-direction:column;z-index:4}.brand{display:flex;align-items:center;gap:12px;padding:3px 9px 30px}.mark{height:39px;width:39px;border-radius:13px;display:grid;place-items:center;background:linear-gradient(145deg,#d7b7ff,#7747d6);color:#160d25;font-weight:950;font-size:20px;box-shadow:0 8px 28px #7548d744}.brand-name{font-weight:850;letter-spacing:.08em;font-size:14px}.brand-sub{font-size:10px;color:var(--muted);letter-spacing:.16em}.nav-label{padding:0 11px;margin:12px 0 8px;color:#625c73;font-size:10px;letter-spacing:.16em;font-weight:800}.nav{display:grid;gap:5px}.nav button{border:1px solid transparent;background:transparent;color:#a9a2b8;text-align:left;padding:11px 12px;border-radius:11px;display:flex;align-items:center;gap:12px;cursor:pointer;font-size:13px}.nav button:hover{background:#1a1727;color:#fff}.nav button.active{background:linear-gradient(100deg,#32234c,#211a31);border-color:#4b356d;color:#eadcff}.nav .ico{width:19px;text-align:center;color:var(--purple);font-size:16px}.side-bottom{margin-top:auto;padding:13px 11px;border:1px solid var(--line);border-radius:13px;background:#12111c}.side-bottom b{font-size:12px}.side-bottom small{display:block;color:var(--muted);font-size:11px;margin-top:3px}.live-dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--green);box-shadow:0 0 12px #54dfaa;margin-right:7px}\nmain{min-width:0;max-width:1600px;width:100%;margin:auto;padding:30px clamp(18px,3vw,48px) 55px}.topbar{display:flex;align-items:center;justify-content:space-between;gap:20px;margin-bottom:29px}.crumb{font-size:11px;color:var(--muted);letter-spacing:.14em;font-weight:800}.page-title{font-size:clamp(24px,3vw,33px);letter-spacing:-.045em;margin:4px 0 3px;font-weight:850}.page-sub{color:var(--muted);font-size:13px}.top-actions{display:flex;align-items:center;gap:10px}.status-pill{border:1px solid var(--line);border-radius:999px;background:#14121e;padding:8px 12px;color:var(--muted);font-size:11px;white-space:nowrap}.btn{border:1px solid #5c4087;background:linear-gradient(135deg,#3a2857,#291c40);color:#f3eaff;padding:9px 13px;border-radius:10px;font-size:12px;font-weight:750;cursor:pointer;transition:.18s}.btn:hover{transform:translateY(-1px);border-color:#a879ff;background:#4a306e}.btn:disabled{opacity:.5;cursor:wait;transform:none}.btn.ghost{background:#171522;border-color:var(--line);color:#c9c2d7}.btn.danger{border-color:#663448;background:#321b29;color:#ffb1c0}.hero{position:relative;overflow:hidden;border:1px solid #44305e;border-radius:19px;padding:23px 25px;background:linear-gradient(110deg,#211833 0%,#171322 62%,#151322 100%);margin-bottom:18px}.hero:after{content:\"\";position:absolute;width:270px;height:270px;right:-85px;top:-140px;border-radius:50%;background:#9c66ff22;filter:blur(3px)}.hero-row{display:flex;justify-content:space-between;align-items:center;gap:20px;position:relative;z-index:1}.hero-kicker{font-size:10px;color:#c49cff;letter-spacing:.17em;font-weight:850}.hero h2{font-size:20px;margin:5px 0 4px;letter-spacing:-.025em}.hero p{margin:0;color:#aaa1bd;font-size:12px}.hero-state{display:flex;align-items:center;gap:9px;border:1px solid #3c604f;background:#14271f;border-radius:12px;padding:10px 13px;font-size:12px;color:var(--green);white-space:nowrap}.section-head{display:flex;align-items:end;justify-content:space-between;gap:15px;margin:27px 0 12px}.section-head h2{font-size:15px;margin:0;font-weight:800}.section-head p{font-size:11px;color:var(--muted);margin:3px 0 0}.section-meta{font-size:11px;color:var(--muted)}.grid{display:grid;gap:12px}.stats{grid-template-columns:repeat(4,minmax(0,1fr))}.stat,.card{border:1px solid var(--line);background:linear-gradient(145deg,#171523,#11101a);border-radius:15px;min-width:0}.stat{padding:16px 17px}.stat-top{display:flex;justify-content:space-between;align-items:center;color:var(--muted);font-size:11px}.stat-icon{width:28px;height:28px;display:grid;place-items:center;border-radius:9px;background:#292039;color:#c39aff;font-size:14px}.stat-value{font-size:24px;font-weight:850;letter-spacing:-.045em;margin-top:8px}.stat-note{font-size:10px;color:var(--muted);margin-top:1px}.bar{height:4px;background:#292536;border-radius:8px;margin-top:13px;overflow:hidden}.bar span{display:block;height:100%;width:0;background:linear-gradient(90deg,#7651d5,#bd8aff);border-radius:8px;transition:width .4s}.services{grid-template-columns:repeat(3,minmax(0,1fr))}.card{padding:17px}.card-head{display:flex;align-items:center;justify-content:space-between;gap:10px}.service-id{display:flex;align-items:center;gap:10px;min-width:0}.service-icon{width:35px;height:35px;flex:none;border:1px solid #413052;background:#251d34;border-radius:11px;display:grid;place-items:center;color:#c7a4ff;font-size:16px}.service-title{font-size:13px;font-weight:800}.service-type{font-size:10px;color:var(--muted)}.tag{border-radius:99px;padding:4px 8px;font-size:10px;font-weight:800;white-space:nowrap;background:#272332;color:#aaa3b7}.tag.ok{background:#153328;color:var(--green)}.tag.bad{background:#3b202c;color:var(--red)}.tag.warn{background:#392d1c;color:var(--amber)}.card-desc{font-size:11px;color:var(--muted);min-height:34px;margin:13px 0}.detail{display:flex;justify-content:space-between;gap:12px;padding:7px 0;border-top:1px solid #242130;font-size:11px}.detail span:first-child{color:var(--muted)}.detail span:last-child{text-align:right;overflow-wrap:anywhere}.card-actions{display:flex;gap:7px;flex-wrap:wrap;margin-top:13px}.two-col{grid-template-columns:1.15fr .85fr}.card h3{font-size:13px;margin:0 0 13px}.ws-state{padding:12px;border:1px solid var(--line);border-radius:11px;background:#12111c;margin-bottom:12px}.ws-state strong{display:block;font-size:13px}.ws-state small{color:var(--muted);font-size:10px}.log{margin:0;max-height:340px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;background:#090811;border:1px solid #252132;border-radius:11px;padding:13px;color:#cfc4e4;font:11px/1.65 ui-monospace,SFMono-Regular,Consolas,monospace}.empty{color:var(--muted);font-size:12px;padding:12px 0}.page{display:none}.page.active{display:block}.toast{position:fixed;right:22px;bottom:22px;z-index:10;max-width:min(390px,calc(100vw - 30px));padding:12px 16px;border:1px solid #51406b;background:#1b1728;color:#f1eaff;border-radius:12px;box-shadow:0 15px 50px #0009;font-size:12px;opacity:0;transform:translateY(8px);pointer-events:none;transition:.2s}.toast.show{opacity:1;transform:translateY(0)}.footer{font-size:10px;color:#625c70;margin-top:28px}.mobile-nav{display:none}\n@media(max-width:1050px){.stats{grid-template-columns:repeat(2,minmax(0,1fr))}.services{grid-template-columns:1fr 1fr}.services .card:last-child{grid-column:span 2}}\n@media(max-width:720px){.shell{display:block}.sidebar{position:relative;height:auto;padding:12px 14px;border-right:0;border-bottom:1px solid var(--line)}.brand{padding:0 4px 11px}.side-bottom{display:none}.nav-label{display:none}.nav{display:flex;overflow:auto;gap:5px;padding-bottom:2px}.nav button{white-space:nowrap;padding:8px 10px;font-size:11px}.nav .ico{width:auto}main{padding:19px 14px 40px}.topbar{align-items:flex-start}.top-actions{flex-direction:column;align-items:flex-end}.status-pill{display:none}.hero{padding:18px}.hero-row{align-items:flex-start;flex-direction:column}.hero-state{padding:7px 10px}.services,.two-col{grid-template-columns:1fr}.services .card:last-child{grid-column:auto}.section-head{align-items:flex-start;flex-direction:column}.page-title{font-size:25px}}\n@media(max-width:420px){.stats{gap:8px}.stat{padding:12px}.stat-value{font-size:20px}.stat-note{font-size:9px}.nav button{padding:7px 8px}.nav .ico{display:none}.top-actions .btn{padding:8px 10px}}\n</style>\n</head>\n<body>\n<div class=\"shell\">\n<aside class=\"sidebar\">\n <div class=\"brand\"><div class=\"mark\">C</div><div><div class=\"brand-name\">CATARSIS</div><div class=\"brand-sub\">CONTROL CENTER</div></div></div>\n <div class=\"nav-label\">УПРАВЛЕНИЕ</div>\n <nav class=\"nav\">\n  <button class=\"active\" data-page=\"overview\"><span class=\"ico\">◈</span> Обзор</button>\n  <button data-page=\"services\"><span class=\"ico\">▦</span> Сервисы</button>\n  <button data-page=\"activity\"><span class=\"ico\">≋</span> Журнал событий</button>\n </nav>\n <div class=\"side-bottom\"><b><span class=\"live-dot\"></span>Gateway online</b><small>CATARSIS · Altare node</small></div>\n</aside>\n<main>\n<header class=\"topbar\"><div><div class=\"crumb\">CATARSIS / <span id=\"crumb\">OVERVIEW</span></div><h1 class=\"page-title\" id=\"pageTitle\">Обзор системы</h1><div class=\"page-sub\">Единая точка контроля инфраструктуры CATARSIS</div></div><div class=\"top-actions\"><div class=\"status-pill\" id=\"lastUpdate\">Ожидание данных</div><button class=\"btn\" id=\"refreshBtn\" onclick=\"refreshAll(true)\">↻ Обновить данные</button></div></header>\n<section class=\"page active\" id=\"page-overview\">\n <div class=\"hero\"><div class=\"hero-row\"><div><div class=\"hero-kicker\">SYSTEM OVERVIEW</div><h2>Система под контролем.</h2><p>Состояние компонентов, доступность и ресурсы в одном месте.</p></div><div class=\"hero-state\" id=\"overallState\"><span class=\"live-dot\"></span> Проверяем систему…</div></div></div>\n <div class=\"section-head\"><div><h2>Ресурсы контейнера</h2><p>Текущая нагрузка выделенного окружения</p></div><span class=\"section-meta\">Обновление автоматически</span></div>\n <div class=\"grid stats\">\n  <div class=\"stat\"><div class=\"stat-top\">Процессор <span class=\"stat-icon\">⌁</span></div><div class=\"stat-value\" id=\"cpuValue\">—</div><div class=\"stat-note\">Использование CPU лимита</div><div class=\"bar\"><span id=\"cpuBar\"></span></div></div>\n  <div class=\"stat\"><div class=\"stat-top\">Память <span class=\"stat-icon\">▤</span></div><div class=\"stat-value\" id=\"memoryValue\">—</div><div class=\"stat-note\" id=\"memoryNote\">RAM контейнера</div><div class=\"bar\"><span id=\"memoryBar\"></span></div></div>\n  <div class=\"stat\"><div class=\"stat-top\">Диск <span class=\"stat-icon\">▱</span></div><div class=\"stat-value\" id=\"diskValue\">—</div><div class=\"stat-note\" id=\"diskNote\">Файловая система</div><div class=\"bar\"><span id=\"diskBar\"></span></div></div>\n  <div class=\"stat\"><div class=\"stat-top\">Компоненты <span class=\"stat-icon\">◉</span></div><div class=\"stat-value\" id=\"serviceCount\">—</div><div class=\"stat-note\" id=\"serviceNote\">Доступность сервисов</div><div class=\"bar\"><span id=\"serviceBar\"></span></div></div>\n </div>\n <div class=\"section-head\"><div><h2>Компоненты системы</h2><p>Сводка состояния ключевых сервисов</p></div><button class=\"btn ghost\" onclick=\"showPage('services')\">Все сервисы →</button></div>\n <div class=\"grid services\">\n  <article class=\"card\"><div class=\"card-head\"><div class=\"service-id\"><div class=\"service-icon\">◉</div><div><div class=\"service-title\">Figura Backend</div><div class=\"service-type\">External · HTTP / WebSocket</div></div></div><span class=\"tag\" id=\"figuraTag\">Проверка</span></div><p class=\"card-desc\">API профилей, авторизации, аватаров и соединений Figura.</p><div class=\"detail\"><span>Доступность</span><span id=\"figuraHealth\">—</span></div><div class=\"detail\"><span>HTTP-код</span><span id=\"figuraHttp\">—</span></div><div class=\"detail\"><span>Адрес</span><span id=\"figuraAddress\">—</span></div></article>\n  <article class=\"card\"><div class=\"card-head\"><div class=\"service-id\"><div class=\"service-icon\">✣</div><div><div class=\"service-title\">Discord Bot</div><div class=\"service-type\">Node.js · Discord Gateway</div></div></div><span class=\"tag\" id=\"botTag\">Проверка</span></div><p class=\"card-desc\">Регистрация участников, роли SQUAD и анкеты RPM.</p><div class=\"detail\"><span>Процесс</span><span id=\"botProcess\">—</span></div><div class=\"detail\"><span>PID</span><span id=\"botPid\">—</span></div><div class=\"detail\"><span>Узел</span><span id=\"botServer\">__BOT_SERVER_NAME__</span></div><div class=\"card-actions\"><button class=\"btn\" onclick=\"restartBot()\">↻ Перезапустить бота</button></div></article>\n  <article class=\"card\"><div class=\"card-head\"><div class=\"service-id\"><div class=\"service-icon\">⇄</div><div><div class=\"service-title\">CATARSIS Gateway</div><div class=\"service-type\">Python · aiohttp</div></div></div><span class=\"tag\" id=\"gatewayTag\">Проверка</span></div><p class=\"card-desc\">Входная точка, HTTP reverse proxy и WebSocket proxy.</p><div class=\"detail\"><span>Состояние</span><span id=\"gatewayHealth\">—</span></div><div class=\"detail\"><span>Порт</span><span id=\"gatewayPort\">—</span></div><div class=\"detail\"><span>Upstream</span><span id=\"gatewayUpstream\">—</span></div></article>\n </div>\n</section>\n<section class=\"page\" id=\"page-services\">\n <div class=\"section-head\"><div><h2>Сервисы и подключения</h2><p>Подробная информация о каждом компоненте</p></div></div>\n <div class=\"grid services\">\n  <article class=\"card\"><div class=\"card-head\"><div class=\"service-id\"><div class=\"service-icon\">◉</div><div><div class=\"service-title\">Figura Backend</div><div class=\"service-type\">Внешний сервер</div></div></div><span class=\"tag\" id=\"figuraTag2\">—</span></div><div class=\"detail\"><span>Адрес</span><span id=\"figuraAddress2\">—</span></div><div class=\"detail\"><span>Health</span><span id=\"figuraHealth2\">—</span></div><div class=\"detail\"><span>HTTP</span><span id=\"figuraHttp2\">—</span></div><div class=\"detail\"><span>Online</span><span id=\"figuraOnline\">—</span></div><div class=\"detail\"><span>Версия</span><span id=\"figuraVersion\">—</span></div><div class=\"detail\"><span>Ассеты</span><span id=\"figuraAssets\">—</span></div><div class=\"detail\"><span>Проверено</span><span id=\"figuraChecked\">—</span></div><p class=\"card-desc\">Figura размещён отдельно. Перезапуск выполняется у его провайдера.</p></article>\n  <article class=\"card\"><div class=\"card-head\"><div class=\"service-id\"><div class=\"service-icon\">✣</div><div><div class=\"service-title\">Discord Bot</div><div class=\"service-type\">Дочерний процесс контейнера</div></div></div><span class=\"tag\" id=\"botTag2\">—</span></div><div class=\"detail\"><span>Состояние</span><span id=\"botProcess2\">—</span></div><div class=\"detail\"><span>PID</span><span id=\"botPid2\">—</span></div><div class=\"detail\"><span>Сервер</span><span id=\"botServer2\">__BOT_SERVER_NAME__</span></div><div class=\"detail\"><span>Автовосстановление</span><span>Включено</span></div><div class=\"card-actions\"><button class=\"btn\" onclick=\"restartBot()\">↻ Перезапустить бота</button></div></article>\n  <article class=\"card\"><div class=\"card-head\"><div class=\"service-id\"><div class=\"service-icon\">⇄</div><div><div class=\"service-title\">Gateway</div><div class=\"service-type\">Публичный шлюз Altare</div></div></div><span class=\"tag\" id=\"gatewayTag2\">—</span></div><div class=\"detail\"><span>Health</span><span id=\"gatewayHealth2\">—</span></div><div class=\"detail\"><span>Порт</span><span id=\"gatewayPort2\">—</span></div><div class=\"detail\"><span>Upstream Figura</span><span id=\"gatewayUpstream2\">—</span></div><div class=\"detail\"><span>Panel Auth</span><span>Basic Auth</span></div></article>\n  <article class=\"card\"><div class=\"card-head\"><div class=\"service-id\"><div class=\"service-icon\">▣</div><div><div class=\"service-title\">Хранилище</div><div class=\"service-type\">Persistent data</div></div></div><span class=\"tag ok\">Подключено</span></div><div class=\"detail\"><span>Точка монтирования</span><span>/app/data</span></div><div class=\"detail\"><span>Данные бота</span><span>/app/data/bot</span></div><div class=\"detail\"><span>Figura storage</span><span>Внешний сервер</span></div><p class=\"card-desc\">Данные бота сохраняются в постоянном томе контейнера.</p></article>\n </div>\n <div class=\"section-head\"><div><h2>WebSocket диагностика</h2><p>Последняя зафиксированная попытка соединения через Gateway</p></div></div>\n <div class=\"grid two-col\"><article class=\"card\"><div class=\"ws-state\"><strong id=\"wsState\">Ожидание данных</strong><small>Последнее состояние прокси</small></div><div class=\"detail\"><span>Попытки</span><span id=\"wsAttempts\">—</span></div><div class=\"detail\"><span>Путь</span><span id=\"wsPath\">—</span></div><div class=\"detail\"><span>Протоколы</span><span id=\"wsProtocols\">—</span></div><div class=\"detail\"><span>Время</span><span id=\"wsUpdated\">—</span></div></article><article class=\"card\"><h3>Последний входящий запрос</h3><div class=\"detail\"><span>Метод</span><span id=\"incomingMethod\">—</span></div><div class=\"detail\"><span>Путь</span><span id=\"incomingPath\">—</span></div><div class=\"detail\"><span>Host</span><span id=\"incomingHost\">—</span></div><div class=\"detail\"><span>Upgrade</span><span id=\"incomingUpgrade\">—</span></div><div class=\"detail\"><span>Время</span><span id=\"incomingTime\">—</span></div><p class=\"card-desc\" id=\"wsError\">Ошибок не зафиксировано.</p></article></div>\n</section>\n<section class=\"page\" id=\"page-activity\">\n <div class=\"section-head\"><div><h2>Журнал событий</h2><p>Последние сообщения Gateway и Discord Bot</p></div><button class=\"btn ghost\" onclick=\"loadLogs()\">↻ Обновить журнал</button></div>\n <article class=\"card\"><div class=\"card-head\"><div class=\"service-title\">Runtime logs</div><span class=\"tag\" id=\"logTag\">Ожидание</span></div><p class=\"card-desc\">Журнал хранится в памяти процесса и очищается при перезапуске контейнера.</p><pre class=\"log\" id=\"logOutput\">Загрузка журнала…</pre></article>\n</section>\n<div class=\"footer\">CATARSIS CONTROL CENTER · Auto refresh 10s · Internal monitoring</div>\n</main></div>\n<div class=\"toast\" id=\"toast\"></div>\n<script>\nconst el=id=>document.getElementById(id);let lastData=null;let toastTimer=null;\nconst pageNames={overview:[\"OVERVIEW\",\"Обзор системы\"],services:[\"SERVICES\",\"Сервисы\"],activity:[\"ACTIVITY\",\"Журнал событий\"]};\nfunction showPage(name){document.querySelectorAll(\".page\").forEach(x=>x.classList.remove(\"active\"));document.querySelectorAll(\".nav button\").forEach(x=>x.classList.toggle(\"active\",x.dataset.page===name));el(\"page-\"+name).classList.add(\"active\");el(\"crumb\").textContent=pageNames[name][0];el(\"pageTitle\").textContent=pageNames[name][1];}\ndocument.querySelectorAll(\".nav button\").forEach(b=>b.addEventListener(\"click\",()=>showPage(b.dataset.page)));\nfunction tag(id,label,state){const x=el(id);if(!x)return;x.textContent=label;x.className=\"tag \"+(state||\"\")}\nfunction put(id,value){const x=el(id);if(x)x.textContent=value==null?\"—\":String(value)}\nfunction bar(id,value){const x=el(id);if(x)x.style.width=Math.max(0,Math.min(100,Number(value)||0))+\"%\"}\nfunction notify(message){const x=el(\"toast\");x.textContent=message;x.classList.add(\"show\");clearTimeout(toastTimer);toastTimer=setTimeout(()=>x.classList.remove(\"show\"),3200)}\nfunction time(value){return value?new Date(value*1000).toLocaleString():\"—\"}\nfunction applyStatus(d){lastData=d;const f=d.figura||{},b=d.bot||{},g=d.gateway;\nconst fOk=!!f.health,bOk=!!b.running,gOk=!!g,online=[fOk,bOk,gOk].filter(Boolean).length;\ntag(\"figuraTag\",fOk?\"Доступен\":f.http_status?\"HTTP \"+f.http_status:\"Недоступен\",fOk?\"ok\":\"bad\");tag(\"figuraTag2\",fOk?\"Доступен\":\"Недоступен\",fOk?\"ok\":\"bad\");\ntag(\"botTag\",bOk?\"Работает\":\"Остановлен\",bOk?\"ok\":\"bad\");tag(\"botTag2\",bOk?\"Работает\":\"Остановлен\",bOk?\"ok\":\"bad\");\ntag(\"gatewayTag\",gOk?\"Работает\":\"Ошибка\",gOk?\"ok\":\"bad\");tag(\"gatewayTag2\",gOk?\"Работает\":\"Ошибка\",gOk?\"ok\":\"bad\");\nput(\"figuraHealth\",fOk?\"Доступен\":\"Недоступен\");put(\"figuraHealth2\",fOk?\"Доступен\":\"Недоступен\");put(\"figuraHttp\",f.http_status??\"Нет ответа\");put(\"figuraHttp2\",f.http_status??\"Нет ответа\");\nput(\"figuraAddress\",f.address||\"Не настроен\");put(\"figuraAddress2\",f.address||\"Не настроен\");put(\"figuraOnline\",f.online??\"Нет данных\");put(\"figuraVersion\",f.version||\"—\");put(\"figuraAssets\",f.assets===true?\"Загружены\":f.assets===false?\"Не загружены\":\"Нет данных\");put(\"figuraChecked\",new Date().toLocaleTimeString());\nput(\"botProcess\",bOk?\"Запущен\":\"Не работает\");put(\"botProcess2\",bOk?\"Запущен\":\"Не работает\");put(\"botPid\",b.pid??\"—\");put(\"botPid2\",b.pid??\"—\");\nput(\"gatewayHealth\",gOk?\"Работает\":\"Ошибка\");put(\"gatewayHealth2\",gOk?\"Работает\":\"Ошибка\");put(\"gatewayPort\",d.gateway_port??\"—\");put(\"gatewayPort2\",d.gateway_port??\"—\");put(\"gatewayUpstream\",f.address||\"Не настроен\");put(\"gatewayUpstream2\",f.address||\"Не настроен\");\nput(\"serviceCount\",online+\" / 3\");put(\"serviceNote\",online===3?\"Все основные сервисы доступны\":(3-online)+\" требуют внимания\");bar(\"serviceBar\",online/3*100);\nconst overall=el(\"overallState\");overall.innerHTML=online===3?'<span class=\"live-dot\"></span> Все системы работают':'<span style=\"color:var(--amber)\">●</span> '+(3-online)+' компонента требуют внимания';\nconst w=d.websocket||{};put(\"wsState\",w.state||\"Не проверялось\");put(\"wsAttempts\",w.attempts??0);put(\"wsPath\",w.path||\"—\");put(\"wsProtocols\",(w.protocols||[]).join(\", \")||\"—\");put(\"wsUpdated\",time(w.updated_at));put(\"wsError\",w.error||\"Ошибок не зафиксировано.\");\nconst i=d.last_incoming||{};put(\"incomingMethod\",i.method);put(\"incomingPath\",i.path);put(\"incomingHost\",i.host);put(\"incomingUpgrade\",i.upgrade);put(\"incomingTime\",time(i.updated_at));\nput(\"lastUpdate\",\"Обновлено \"+new Date().toLocaleTimeString());}\nasync function fetchStatus(){const r=await fetch(\"/_catarsis/status\",{cache:\"no-store\"});if(!r.ok)throw Error(\"HTTP \"+r.status);applyStatus(await r.json())}\nasync function fetchResources(){if(!lastData)return;const x=lastData.system||{};const cpu=x.cpu_percent,mem=x.memory_percent,disk=x.disk_percent;\nput(\"cpuValue\",cpu==null?\"—\":cpu+\"%\");bar(\"cpuBar\",cpu);\nput(\"memoryValue\",x.memory_used_mb==null?\"—\":(x.memory_used_mb/1024).toFixed(2)+\" GB\");put(\"memoryNote\",x.memory_total_mb==null?\"Лимит памяти не определён\":(x.memory_total_mb/1024).toFixed(2)+\" GB · \"+(mem??\"—\")+\"%\");bar(\"memoryBar\",mem);\nput(\"diskValue\",x.disk_used_gb==null?\"—\":x.disk_used_gb+\" GB\");put(\"diskNote\",x.disk_total_gb==null?\"Размер диска неизвестен\":x.disk_total_gb+\" GB · \"+(disk??\"—\")+\"%\");bar(\"diskBar\",disk)}\nasync function loadLogs(){try{const r=await fetch(\"/_catarsis/logs?limit=250\",{cache:\"no-store\"});if(!r.ok)throw Error(\"HTTP \"+r.status);const d=await r.json();const lines=(d.lines||[]).map(x=>new Date(x.time*1000).toLocaleTimeString()+\"  \"+x.message);el(\"logOutput\").textContent=lines.join(\"\\n\")||\"Событий пока нет.\";el(\"logOutput\").scrollTop=el(\"logOutput\").scrollHeight;tag(\"logTag\",lines.length+\" записей\",\"ok\")}catch(e){el(\"logOutput\").textContent=\"Не удалось загрузить журнал: \"+e.message;tag(\"logTag\",\"Ошибка\",\"bad\")}}\nasync function refreshAll(manual){const button=el(\"refreshBtn\");if(manual){button.disabled=true;button.textContent=\"Обновление…\"}try{await fetchStatus();fetchResources();if(el(\"page-activity\").classList.contains(\"active\"))await loadLogs()}catch(e){put(\"lastUpdate\",\"Нет связи с Gateway\");el(\"overallState\").textContent=\"Не удалось получить состояние\";if(manual)notify(\"Ошибка обновления: \"+e.message)}finally{if(manual){button.disabled=false;button.textContent=\"↻ Обновить данные\"}}}\nasync function restartBot(){if(!confirm(\"Перезапустить Discord Bot? На несколько секунд бот может стать недоступен.\"))return;try{const r=await fetch(\"/_catarsis/restart/bot\",{method:\"POST\"});if(!r.ok)throw Error(\"HTTP \"+r.status);notify(\"Команда перезапуска отправлена.\");setTimeout(()=>refreshAll(false),1400)}catch(e){notify(\"Не удалось перезапустить бота: \"+e.message)}}\nrefreshAll(false);loadLogs();setInterval(()=>refreshAll(false),10000);setInterval(()=>{if(el(\"page-activity\").classList.contains(\"active\"))loadLogs()},15000);\n</script>\n</body></html>"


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
