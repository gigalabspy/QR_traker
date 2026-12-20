# QR Tracker

Generador de **QR dinámicos con rastreo** para campañas de marketing.

El QR apunta a una URL intermedia propia (`/s/<id>`) que registra cada escaneo
—fecha/hora, IP, ubicación aproximada por IP, dispositivo, sistema operativo,
navegador, idioma, parámetros `utm` y, con consentimiento, GPS preciso— y luego
redirige al destino. Incluye tablero web, **panel de estadísticas** (gráficos de
escaneos por día, dispositivo, SO, navegador, ciudades y mapa de ubicaciones) y
exportación a CSV. El panel está en la ruta `/panel`.

## Correr localmente
```bash
python -m pip install -r requirements.txt
python qr_tracker.py
# abrir http://127.0.0.1:5000
```

## Publicar en internet
- **VPS (Ubuntu):** guía paso a paso en [`README_VPS.md`](README_VPS.md).
- **Render / Railway / túnel:** ver [`README_DEPLOY.md`](README_DEPLOY.md).

## Acceso / login
El panel y la administración están protegidos con usuario y contraseña. Se
configuran por variables de entorno (si no se definen, quedan en `admin`/`admin`):
- `QR_USER` — usuario del panel
- `QR_PASS` — contraseña del panel
- `QR_SECRET` — clave para firmar sesiones (genera una con `openssl rand -hex 32`)

Las rutas públicas de escaneo (`/s/...`) quedan abiertas; solo la administración
pide login.

## Notas
- El GPS preciso requiere HTTPS (regla de los navegadores).
- Incluí un aviso de privacidad en la landing: recopila ubicación y datos de dispositivo.
