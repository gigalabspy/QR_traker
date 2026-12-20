#!/usr/bin/env python3
"""
qr_tracker.py  --  Generador de QR dinamicos con rastreo para campanas de marketing.

Que hace:
  - Creas campanas con un nombre y una URL destino.
  - Genera un QR que NO apunta al destino, sino a una URL tuya intermedia (/s/<id>).
  - Cuando alguien escanea, registra: fecha/hora, IP, ubicacion aproximada por IP
    (ciudad/pais), dispositivo, sistema operativo, navegador, idioma, de que campana
    vino, y -si la persona ACEPTA- la ubicacion precisa por GPS.
  - Luego redirige al destino real (la persona casi no lo nota).
  - Tablero con todos los escaneos y exportacion a CSV.

Requisitos (todos con paquete listo, sin compilar):
    python -m pip install --user flask qrcode pillow requests

Como correr:
    python qr_tracker.py
    Luego abri en el navegador:  http://127.0.0.1:5000

IMPORTANTE para campanas reales:
  - Para que los telefonos de la calle puedan escanear y registrar, este programa
    tiene que estar accesible desde internet (hosting, o un tunel como ngrok/cloudflared).
  - La UBICACION PRECISA por GPS solo funciona sobre HTTPS (regla de los navegadores).
    Por IP funciona siempre. En localhost tambien funciona para tus pruebas.
  - Avisa a los usuarios que recopilas datos (aviso de privacidad). Es buena practica
    y en muchos paises es obligatorio.
"""

import csv
import io
import os
import sqlite3
import string
import random
from datetime import datetime, timezone

import qrcode
import requests
from flask import (Flask, request, redirect, render_template_string,
                   send_file, Response, url_for)

# ------------------------------------------------------------------ config
# La direccion publica se detecta sola segun desde donde se abra la app, asi no
# hay que configurar nada al subirla a un hosting. Si prefieres fijarla a mano
# (dominio propio), define la variable de entorno QR_BASE_URL.
# La base de datos: por defecto un archivo local; en un hosting con disco
# persistente, apunta QR_DB a esa ruta (ej: /var/data/qr_tracker.db).
DB = os.environ.get(
    "QR_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "qr_tracker.db"))

app = Flask(__name__)


def base_url():
    """Devuelve la URL publica real (esquema + dominio) desde donde se sirve la
    app. Respeta los encabezados del hosting (X-Forwarded-*) para que, detras de
    un proxy con HTTPS, el QR apunte a https://tu-dominio y no a http://interno."""
    fijo = os.environ.get("QR_BASE_URL")
    if fijo:
        return fijo.rstrip("/")
    proto = request.headers.get("X-Forwarded-Proto", request.scheme)
    host = request.headers.get("X-Forwarded-Host", request.host)
    return f"{proto}://{host}"


# ------------------------------------------------------------------ base de datos
def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS campaigns(
            id TEXT PRIMARY KEY, nombre TEXT, destino TEXT, creada TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS scans(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            campaign_id TEXT, ts TEXT, ip TEXT, pais TEXT, ciudad TEXT,
            region TEXT, isp TEXT, dispositivo TEXT, so TEXT, navegador TEXT,
            idioma TEXT, referer TEXT, utm TEXT, lat TEXT, lon TEXT)""")


def nuevo_id(n=6):
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=n))


# ------------------------------------------------------------------ utilidades
def geo_por_ip(ip):
    """Ubicacion aproximada por IP (ciudad/pais). Best-effort: si falla, vacio."""
    if not ip or ip.startswith(("127.", "192.168.", "10.")):
        return {}
    try:
        r = requests.get(f"http://ip-api.com/json/{ip}"
                         "?fields=country,regionName,city,isp", timeout=4)
        return r.json() if r.ok else {}
    except Exception:
        return {}


def parse_ua(ua):
    """Deduce dispositivo / SO / navegador del user-agent (simple, sin librerias)."""
    ua = ua or ""
    u = ua.lower()
    disp = "Movil" if any(k in u for k in ("mobile", "android", "iphone")) else "Escritorio"
    so = ("Android" if "android" in u else "iOS" if ("iphone" in u or "ipad" in u)
          else "Windows" if "windows" in u else "Mac" if "mac os" in u
          else "Linux" if "linux" in u else "?")
    nav = ("Edge" if "edg" in u else "Chrome" if "chrome" in u
           else "Safari" if "safari" in u else "Firefox" if "firefox" in u else "?")
    return disp, so, nav


def ip_cliente():
    fwd = request.headers.get("X-Forwarded-For", "")
    return fwd.split(",")[0].strip() if fwd else request.remote_addr


# ------------------------------------------------------------------ paginas
PAGE = """<!doctype html><meta charset=utf-8>
<title>QR Tracker</title>
<style>
 body{font-family:system-ui,Arial;max-width:900px;margin:30px auto;padding:0 16px;color:#1a1a1a}
 h1{font-size:22px} h2{font-size:17px;margin-top:28px}
 input,button{font-size:15px;padding:8px;margin:4px 0}
 input[type=text]{width:100%;box-sizing:border-box}
 table{border-collapse:collapse;width:100%;font-size:13px;margin-top:10px}
 th,td{border:1px solid #ddd;padding:5px 7px;text-align:left}
 th{background:#f4f4f4} .muted{color:#777;font-size:13px}
 .card{border:1px solid #e3e3e3;border-radius:8px;padding:14px;margin:10px 0}
 a.btn{display:inline-block;background:#2a6df4;color:#fff;padding:8px 12px;border-radius:6px;text-decoration:none}
</style>
<h1>QR Tracker · campañas</h1>
<form method=post action="{{ url_for('crear') }}" class=card>
 <b>Nueva campaña</b><br>
 <input type=text name=nombre placeholder="Nombre (ej: Volante feria noviembre)" required>
 <input type=text name=destino placeholder="URL destino (ej: https://cliente.com/promo)" required>
 <button>Crear QR</button>
</form>
{% for c in camps %}
 <div class=card>
  <b>{{ c['nombre'] }}</b> &nbsp;<span class=muted>{{ c['creada'][:16] }}</span><br>
  <span class=muted>Destino: {{ c['destino'] }}</span><br>
  <span class=muted>Link del QR: {{ base }}/s/{{ c['id'] }}</span><br>
  <img src="{{ url_for('qr_img', cid=c['id']) }}" width=140 height=140>
  <div>
   <a class=btn href="{{ url_for('qr_img', cid=c['id']) }}" download="qr_{{ c['id'] }}.png">Descargar QR</a>
   &nbsp; Escaneos: <b>{{ c['n'] }}</b>
  </div>
 </div>
{% endfor %}
<h2>Escaneos recientes <a class=muted href="{{ url_for('export_csv') }}">(exportar CSV)</a></h2>
<table>
 <tr><th>Fecha</th><th>Campaña</th><th>Ciudad</th><th>País</th><th>Disp.</th>
     <th>SO</th><th>Nav.</th><th>GPS</th><th>IP</th></tr>
 {% for s in scans %}
 <tr><td>{{ s['ts'][:16] }}</td><td>{{ s['nombre'] }}</td><td>{{ s['ciudad'] }}</td>
     <td>{{ s['pais'] }}</td><td>{{ s['dispositivo'] }}</td><td>{{ s['so'] }}</td>
     <td>{{ s['navegador'] }}</td>
     <td>{% if s['lat'] %}<a href="https://maps.google.com/?q={{s['lat']}},{{s['lon']}}">ver</a>{% else %}—{% endif %}</td>
     <td>{{ s['ip'] }}</td></tr>
 {% endfor %}
</table>
<p class=muted>Total escaneos: {{ scans|length }} (mostrando ultimos 200)</p>
"""

# pagina intermedia: pide GPS con consentimiento y redirige
REDIR = """<!doctype html><meta charset=utf-8>
<title>Redirigiendo…</title>
<style>body{font-family:system-ui;text-align:center;margin-top:60px;color:#333}</style>
<p>Un momento, te estamos redirigiendo…</p>
<script>
 var destino = {{ destino|tojson }};
 var sid = {{ sid }};
 function irAlDestino(){ window.location.replace(destino); }
 // Pide ubicacion precisa SOLO con permiso del usuario (el navegador muestra el prompt).
 if (navigator.geolocation) {
   navigator.geolocation.getCurrentPosition(function(p){
     fetch("/loc/"+sid, {method:"POST", headers:{"Content-Type":"application/json"},
       body: JSON.stringify({lat:p.coords.latitude, lon:p.coords.longitude})})
       .then(irAlDestino).catch(irAlDestino);
   }, function(){ irAlDestino(); }, {timeout:4000});
   setTimeout(irAlDestino, 5000); // por si el usuario ignora el prompt
 } else { irAlDestino(); }
</script>
"""


@app.route("/")
def home():
    with db() as c:
        camps = []
        for row in c.execute("SELECT * FROM campaigns ORDER BY creada DESC"):
            n = c.execute("SELECT COUNT(*) FROM scans WHERE campaign_id=?",
                          (row["id"],)).fetchone()[0]
            d = dict(row); d["n"] = n; camps.append(d)
        scans = c.execute("""SELECT s.*, c.nombre FROM scans s
                             LEFT JOIN campaigns c ON c.id=s.campaign_id
                             ORDER BY s.id DESC LIMIT 200""").fetchall()
    return render_template_string(PAGE, camps=camps, scans=scans, base=base_url())


def normalizar_url(u):
    """Si la URL no trae http:// o https://, le agrega https:// para que la
    redireccion sea absoluta y no relativa al propio servidor."""
    u = (u or "").strip()
    if u and not u.lower().startswith(("http://", "https://")):
        u = "https://" + u
    return u


@app.route("/crear", methods=["POST"])
def crear():
    cid = nuevo_id()
    with db() as c:
        c.execute("INSERT INTO campaigns VALUES(?,?,?,?)",
                  (cid, request.form["nombre"], normalizar_url(request.form["destino"]),
                   datetime.now(timezone.utc).isoformat()))
    return redirect(url_for("home"))


@app.route("/qr/<cid>.png")
def qr_img(cid):
    url = f"{base_url()}/s/{cid}"
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=4)
    q.add_data(url); q.make(fit=True)
    buf = io.BytesIO()
    q.make_image(fill_color="black", back_color="white").save(buf, "PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png")


@app.route("/s/<cid>")
def scan(cid):
    with db() as c:
        camp = c.execute("SELECT * FROM campaigns WHERE id=?", (cid,)).fetchone()
        if not camp:
            return "Campaña no encontrada", 404
        ip = ip_cliente()
        g = geo_por_ip(ip)
        disp, so, nav = parse_ua(request.headers.get("User-Agent"))
        utm = "&".join(f"{k}={v}" for k, v in request.args.items())
        cur = c.execute("""INSERT INTO scans(campaign_id,ts,ip,pais,ciudad,region,isp,
                           dispositivo,so,navegador,idioma,referer,utm,lat,lon)
                           VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (cid, datetime.now(timezone.utc).isoformat(), ip,
                         g.get("country", ""), g.get("city", ""), g.get("regionName", ""),
                         g.get("isp", ""), disp, so, nav,
                         request.headers.get("Accept-Language", "")[:40],
                         request.headers.get("Referer", ""), utm, "", ""))
        sid = cur.lastrowid
        destino = normalizar_url(camp["destino"])
    return render_template_string(REDIR, destino=destino, sid=sid)


@app.route("/loc/<int:sid>", methods=["POST"])
def loc(sid):
    data = request.get_json(silent=True) or {}
    with db() as c:
        c.execute("UPDATE scans SET lat=?, lon=? WHERE id=?",
                  (str(data.get("lat", "")), str(data.get("lon", "")), sid))
    return "ok"


@app.route("/export.csv")
def export_csv():
    with db() as c:
        rows = c.execute("""SELECT s.*, c.nombre as campana FROM scans s
                            LEFT JOIN campaigns c ON c.id=s.campaign_id
                            ORDER BY s.id DESC""").fetchall()
    out = io.StringIO()
    if rows:
        w = csv.DictWriter(out, fieldnames=rows[0].keys())
        w.writeheader()
        for r in rows:
            w.writerow(dict(r))
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment;filename=escaneos.csv"})


# Inicializa la base de datos tambien cuando lo arranca un servidor de
# produccion (gunicorn/waitress), que no pasa por el bloque __main__.
init_db()

if __name__ == "__main__":
    # Arranque LOCAL (tu PC), para pruebas. El puerto se puede cambiar con PORT.
    port = int(os.environ.get("PORT", 5000))
    print(f"\n  QR Tracker corriendo.  Abri:  http://127.0.0.1:{port}\n")
    app.run(host="0.0.0.0", port=port, debug=False)
