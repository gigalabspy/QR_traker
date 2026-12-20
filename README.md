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

## Notas
- El GPS preciso requiere HTTPS (regla de los navegadores).
- Incluí un aviso de privacidad en la landing: recopila ubicación y datos de dispositivo.
