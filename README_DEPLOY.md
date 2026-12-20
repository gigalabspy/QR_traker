# Publicar QR Tracker en internet

La app ya está lista para un servidor: detecta sola su dirección pública, usa un
servidor de producción (gunicorn) y guarda los datos en SQLite.

Archivos que acompañan a `qr_tracker.py`:
- `requirements.txt` — librerías que el servidor instala solo.
- `Procfile` — cómo arrancar la app en producción.
- `render.yaml` — configuración lista para Render (opcional).

---

## Opción recomendada: Render (con HTTPS automático)

Render da HTTPS gratis (necesario para capturar GPS preciso) y es sencillo.

1. Crea una cuenta en https://render.com
2. Sube `qr_tracker.py`, `requirements.txt` y `Procfile` a un repositorio de
   GitHub (puede ser privado).
3. En Render: **New +** → **Web Service** → conecta ese repositorio.
4. Render detecta Python solo. Confirma:
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `gunicorn qr_tracker:app --bind 0.0.0.0:$PORT --workers 2`
5. **Create Web Service.** En 1-2 minutos te da una URL tipo
   `https://qr-tracker-xxxx.onrender.com`. Esa es la dirección de tu app.

### Importante sobre los datos
- En el **plan gratis** el disco se borra en cada actualización: sirve para
  probar, pero perderías los escaneos guardados.
- Para campañas reales, agrega un **disco persistente** (plan Starter, ~USD 7/mes):
  en el servicio → **Disks** → monta en `/var/data`, y en **Environment** agrega
  la variable `QR_DB = /var/data/qr_tracker.db`. Así los datos sobreviven.
- El archivo `render.yaml` ya trae todo esto configurado.

---

## Alternativas

**Railway (https://railway.app)** — parecido a Render, muy simple, volúmenes
persistentes desde planes bajos (~USD 5/mes). Mismo flujo: conectar repo y listo.

**Servidor propio (VPS: Hetzner, DigitalOcean, Contabo)** — más control, desde
~USD 4/mes. Necesitas instalar Python, correr la app con gunicorn detrás de
Nginx y poner HTTPS con Certbot. Más trabajo, pero es tuyo de punta a punta.

**Túnel rápido (solo para demostrar)** — sin hosting: tu PC queda de servidor.
```
python qr_tracker.py            # en una terminal
cloudflared tunnel --url http://localhost:5000   # en otra
```
Cloudflared te da una URL pública temporal con HTTPS. Sirve para enseñarle la
idea a un cliente, pero tu PC debe quedar encendida: no es para producción.

---

## Dominio propio (recomendado para una agencia)
En cualquiera de las opciones gestionadas puedes conectar un dominio propio
(ej. `qr.miagencia.com`) desde el panel del hosting. Da mucha más confianza al
cliente que una URL genérica, y los QR impresos quedan con tu marca.

## Recordatorios
- Incluí siempre un aviso de privacidad en la landing (recopilas ubicación y
  datos de dispositivo).
- El GPS preciso solo funciona sobre HTTPS; por eso conviene un hosting que lo
  traiga de fábrica (Render/Railway lo hacen).
