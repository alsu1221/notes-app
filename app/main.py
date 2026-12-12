"""Заметочник: простое веб-приложение для проверки CI/CD и мониторинга."""
import os
import sqlite3
import time
from datetime import datetime, timezone

import psutil
from flask import Flask, Response, g, jsonify, redirect, render_template_string, request, url_for
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

VERSION = os.environ.get("APP_VERSION", "dev")
DATA_DIR = os.environ.get("DATA_DIR", "./data")
DB_PATH = os.path.join(DATA_DIR, "app.db")
START_TIME = time.time()

# ---- Prometheus метрики ----
VISITS = Counter("app_visits_total", "Посещения страниц интерфейса", ["page"])
REQ_TIME = Histogram("app_request_seconds", "Время обработки запроса", ["endpoint"])
NOTES_GAUGE = Gauge("app_notes_total", "Количество заметок в БД")
VISITS_HOUR = Gauge("app_visits_current_hour", "Посещений в текущем часу (из БД, переживает рестарт)")
PROC_CPU = Gauge("app_process_cpu_percent", "CPU процесса приложения, %")
PROC_MEM = Gauge("app_process_memory_bytes", "RSS процесса приложения")
CONT_MEM_USED = Gauge("app_container_memory_used_bytes", "Память, занятая контейнером")
CONT_MEM_LIMIT = Gauge("app_container_memory_limit_bytes", "Лимит памяти контейнера")

PAGE = """<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Заметки</title>
<style>
 body{font-family:system-ui,sans-serif;max-width:720px;margin:2rem auto;padding:0 1rem;color:#222}
 nav a{margin-right:1rem} li{display:flex;gap:.5rem;margin:.5rem 0;align-items:center}
 input[type=text]{flex:1;padding:.4rem} button{padding:.4rem .8rem;cursor:pointer}
 .meta{color:#777;font-size:.8rem} ul{list-style:none;padding:0}
</style></head><body>
<nav><a href="/">Заметки</a><a href="/status">Статус и метрики</a><a href="/metrics">/metrics</a><a href="/health">/health</a></nav>
<h1>Заметки <small class="meta">v{{ version }}</small></h1>
<form method="post" action="/add" style="display:flex;gap:.5rem">
 <input type="text" name="text" placeholder="Новая заметка" required maxlength="500" autofocus>
 <button>Добавить</button></form>
<ul>
{% for n in notes %}
 <li>
  <form method="post" action="/edit/{{ n.id }}" style="display:flex;gap:.5rem;flex:1">
   <input type="text" name="text" value="{{ n.text }}" maxlength="500">
   <button>Сохранить</button></form>
  <form method="post" action="/delete/{{ n.id }}"><button>Удалить</button></form>
  <span class="meta">{{ n.created }}</span>
 </li>
{% else %}<li class="meta">Пока пусто. Добавьте первую заметку.</li>{% endfor %}
</ul></body></html>"""

STATUS = """<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Статус</title>
<style>body{font-family:system-ui,sans-serif;max-width:720px;margin:2rem auto;padding:0 1rem}
td,th{padding:.3rem .8rem;text-align:left;border-bottom:1px solid #ddd}
.ok{color:#080}.bad{color:#b00}.bar{background:#eee;height:10px;border-radius:5px}
.bar>div{background:#4a90d9;height:10px;border-radius:5px}</style></head><body>
<p><a href="/">← Заметки</a></p><h1>Статус приложения</h1>
<table id="t"></table><h2>Посещения по часам (UTC)</h2><table id="h"></table>
<script>
const mb=b=>(b/1048576).toFixed(0)+' МБ';
const bar=p=>`<div class="bar"><div style="width:${Math.min(100,p)}%"></div></div>`;
async function load(){
 const d=await (await fetch('/api/status')).json();
 document.getElementById('t').innerHTML=`
 <tr><th>Health</th><td class="${d.health.ok?'ok':'bad'}">${d.health.ok?'OK':'FAIL'}</td></tr>
 <tr><th>Версия</th><td>${d.version}</td></tr>
 <tr><th>Аптайм</th><td>${d.uptime_seconds} с</td></tr>
 <tr><th>Заметок</th><td>${d.notes}</td></tr>
 <tr><th>Посещений в этом часу</th><td>${d.visits_current_hour}</td></tr>
 <tr><th>CPU (хост/контейнер)</th><td>${d.cpu_percent}% ${bar(d.cpu_percent)}</td></tr>
 <tr><th>Память: занято / доступно всего</th><td>${mb(d.mem_used)} / ${mb(d.mem_limit)} ${bar(d.mem_used/d.mem_limit*100)}</td></tr>
 <tr><th>Диск: занято / всего</th><td>${mb(d.disk_used)} / ${mb(d.disk_total)} ${bar(d.disk_used/d.disk_total*100)}</td></tr>`;
 document.getElementById('h').innerHTML='<tr><th>Час</th><th>Посещений</th></tr>'+
  d.visits_by_hour.map(r=>`<tr><td>${r.hour}</td><td>${r.count}</td></tr>`).join('');
}
load();setInterval(load,5000);
</script></body></html>"""


def _hour_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:00")


def _mem_info():
    """Память контейнера (cgroup v2), иначе — памяти хоста."""
    try:
        used = int(open("/sys/fs/cgroup/memory.current").read())
        lim = open("/sys/fs/cgroup/memory.max").read().strip()
        limit = psutil.virtual_memory().total if lim == "max" else int(lim)
        return used, limit
    except Exception:
        vm = psutil.virtual_memory()
        return vm.used, vm.total


def create_app():
    os.makedirs(DATA_DIR, exist_ok=True)
    app = Flask(__name__)

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(DB_PATH)
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close_db(_exc):
        conn = g.pop("db", None)
        if conn is not None:
            conn.close()

    with sqlite3.connect(DB_PATH) as c:
        c.execute("CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY AUTOINCREMENT,"
                  "text TEXT NOT NULL, created TEXT NOT NULL)")
        c.execute("CREATE TABLE IF NOT EXISTS visits(hour TEXT PRIMARY KEY, count INTEGER NOT NULL)")

    def visit(page):
        VISITS.labels(page).inc()
        db().execute("INSERT INTO visits(hour,count) VALUES(?,1) "
                     "ON CONFLICT(hour) DO UPDATE SET count=count+1", (_hour_now(),))
        db().commit()

    def snapshot():
        notes = db().execute("SELECT COUNT(*) FROM notes").fetchone()[0]
        row = db().execute("SELECT count FROM visits WHERE hour=?", (_hour_now(),)).fetchone()
        return notes, (row[0] if row else 0)

    @app.before_request
    def _start():
        g.t0 = time.time()

    @app.after_request
    def _observe(resp):
        if request.endpoint:
            REQ_TIME.labels(request.endpoint).observe(time.time() - g.get("t0", time.time()))
        return resp

    @app.get("/")
    def index():
        visit("index")
        notes = db().execute("SELECT * FROM notes ORDER BY id DESC").fetchall()
        return render_template_string(PAGE, notes=notes, version=VERSION)

    @app.post("/add")
    def add():
        text = request.form.get("text", "").strip()[:500]
        if text:
            db().execute("INSERT INTO notes(text,created) VALUES(?,?)",
                         (text, datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")))
            db().commit()
        return redirect(url_for("index"))

    @app.post("/edit/<int:nid>")
    def edit(nid):
        text = request.form.get("text", "").strip()[:500]
        if text:
            db().execute("UPDATE notes SET text=? WHERE id=?", (text, nid))
            db().commit()
        return redirect(url_for("index"))

    @app.post("/delete/<int:nid>")
    def delete(nid):
        db().execute("DELETE FROM notes WHERE id=?", (nid,))
        db().commit()
        return redirect(url_for("index"))

    @app.get("/health")
    def health():
        try:
            db().execute("SELECT 1").fetchone()
            return jsonify(status="ok", version=VERSION), 200
        except Exception as exc:  # noqa: BLE001
            return jsonify(status="fail", error=str(exc)), 503

    @app.get("/status")
    def status():
        visit("status")
        return render_template_string(STATUS)

    @app.get("/api/status")
    def api_status():
        notes, vis = snapshot()
        used, limit = _mem_info()
        disk = psutil.disk_usage(DATA_DIR)
        rows = db().execute("SELECT hour,count FROM visits ORDER BY hour DESC LIMIT 24").fetchall()
        return jsonify(health={"ok": True}, version=VERSION, notes=notes, visits_current_hour=vis,
                       uptime_seconds=int(time.time() - START_TIME),
                       cpu_percent=psutil.cpu_percent(interval=None),
                       mem_used=used, mem_limit=limit,
                       disk_used=disk.used, disk_total=disk.total,
                       visits_by_hour=[dict(r) for r in rows])

    @app.get("/metrics")
    def metrics():
        notes, vis = snapshot()
        NOTES_GAUGE.set(notes)
        VISITS_HOUR.set(vis)
        proc = psutil.Process()
        PROC_CPU.set(proc.cpu_percent(interval=None))
        PROC_MEM.set(proc.memory_info().rss)
        used, limit = _mem_info()
        CONT_MEM_USED.set(used)
        CONT_MEM_LIMIT.set(limit)
        return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)

    return app


app = create_app()
