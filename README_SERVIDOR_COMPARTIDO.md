# Instalar QR Tracker en un servidor que YA tiene otros servicios

Esta guía deja la app corriendo **sin tocar nada de lo que ya tienes**. La clave:
- Un **puerto interno propio** (no choca con otros servicios).
- Un **servicio systemd propio** (independiente del resto).
- Un **archivo de Nginx propio** para un subdominio; se usa `nginx -t` + `reload`
  (recarga suave, no corta las webs que ya sirves).

Asume Ubuntu/Debian con **Nginx** ya instalado sirviendo otros sitios. Si usas
Apache, Caddy o Docker, pídeme la variante.

Reemplaza: `qr.midominio.com` → tu subdominio, `TU_USUARIO` → tu usuario del sistema.

---

## 1) Ver qué hay y elegir un puerto libre
```bash
# Puertos en uso (elige uno que NO aparezca, ej. 8010)
sudo ss -tlnp | grep -E 'LISTEN'
# Sitios Nginx que ya tienes (no los tocaremos)
ls /etc/nginx/sites-enabled/
```
Usaremos `8010` como ejemplo. Si está ocupado, cambia a 8011, 8012, etc. (y ajusta
ese número en el servicio systemd y en el Nginx más abajo).

## 2) DNS
Crea un registro **A**: `qr.midominio.com` → IP del servidor. (Como es un
subdominio nuevo, no afecta tus otros dominios.)

## 3) Descargar el código (carpeta propia)
```bash
sudo mkdir -p /opt/qrtracker && sudo chown $USER:$USER /opt/qrtracker
git clone https://github.com/gigalabspy/QR_traker.git /opt/qrtracker
cd /opt/qrtracker
python3 -m venv venv
./venv/bin/pip install --upgrade pip
./venv/bin/pip install -r requirements.txt
```

## 4) Carpeta de datos propia
```bash
sudo mkdir -p /var/lib/qrtracker && sudo chown $USER:$USER /var/lib/qrtracker
```

## 5) Servicio systemd propio (puerto 8010)
```bash
sudo nano /etc/systemd/system/qrtracker.service
```
```ini
[Unit]
Description=QR Tracker
After=network.target

[Service]
User=TU_USUARIO
WorkingDirectory=/opt/qrtracker
Environment=QR_DB=/var/lib/qrtracker/qr_tracker.db
Environment=QR_USER=tu_usuario_panel
Environment=QR_PASS=una_contrasena_fuerte
Environment=QR_SECRET=pega_aqui_un_texto_largo_y_aleatorio
ExecStart=/opt/qrtracker/venv/bin/gunicorn qr_tracker:app --bind 127.0.0.1:8010 --workers 2
Restart=always

[Install]
WantedBy=multi-user.target
```
Genera un `QR_SECRET` con `openssl rand -hex 32` y pégalo. Luego:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now qrtracker
sudo systemctl status qrtracker          # debe decir active (running)
curl -I http://127.0.0.1:8010            # responde localmente
```
Solo escucha en `127.0.0.1`, así nadie entra por el puerto directo: todo pasa por Nginx.

## 6) Nuevo sitio en Nginx (no toca los existentes)
```bash
sudo nano /etc/nginx/sites-available/qrtracker
```
```nginx
server {
    listen 80;
    server_name qr.midominio.com;

    location / {
        proxy_pass http://127.0.0.1:8010;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host $host;
    }
}
```
Actívalo y recarga (reload = sin cortar los otros sitios):
```bash
sudo ln -s /etc/nginx/sites-available/qrtracker /etc/nginx/sites-enabled/
sudo nginx -t          # valida TODA la config; si da error, no recargues
sudo systemctl reload nginx
```

## 7) HTTPS solo para este subdominio
```bash
sudo certbot --nginx -d qr.midominio.com
```
Certbot toca **únicamente** el bloque de `qr.midominio.com`; tus otros certificados
y sitios quedan igual. Abre `https://qr.midominio.com` y entra con QR_USER/QR_PASS.

---

## Actualizar más adelante
```bash
cd /opt/qrtracker
git pull
./venv/bin/pip install -r requirements.txt   # por si cambian librerías (ej. reportlab)
sudo systemctl restart qrtracker             # reinicia SOLO esta app
```

## Si algo falla (sin afectar lo demás)
```bash
sudo journalctl -u qrtracker -n 50 --no-pager   # logs de esta app
sudo systemctl restart qrtracker                 # reinicia solo esta app
sudo nginx -t                                    # revisa config antes de recargar
```

## Nota
- Nada de esto interfiere con tus otros servicios: puerto propio, servicio propio,
  archivo Nginx propio y recarga suave.
- Si tus otros servicios corren en **Docker** o detrás de un **proxy distinto**
  (Traefik, Caddy, Nginx Proxy Manager), avísame y te doy la variante exacta.
