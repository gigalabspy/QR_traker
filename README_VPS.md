# Publicar QR Tracker en un VPS (Ubuntu) paso a paso

Guía para dejar la app corriendo 24/7 en tu propio servidor, con HTTPS y los
datos a salvo. Pensada para Ubuntu 22.04 / 24.04 LTS (Hetzner, DigitalOcean,
Contabo, etc.).

Arquitectura: **Nginx** (recibe del internet, pone HTTPS) → **gunicorn** (corre
la app) → **SQLite** (guarda los escaneos). Se arranca sola con **systemd**.

Reemplaza en todos lados:
- `qr.midominio.com` → tu dominio real
- `TU_USUARIO` → tu usuario de GitHub y del servidor según corresponda

---

## 0) Antes de empezar
1. Contrata un VPS con Ubuntu LTS. Anota su **IP pública**.
2. En tu proveedor de dominio, crea un registro **A**:
   `qr.midominio.com` → IP del VPS. (El HTTPS y el GPS preciso necesitan dominio.)
3. Sube `qr_tracker.py`, `requirements.txt` y `Procfile` a un repo de GitHub.

---

## 1) Entrar al servidor e instalar lo básico
```bash
ssh root@IP_DEL_VPS        # o tu usuario con sudo

sudo apt update && sudo apt upgrade -y
sudo apt install -y python3-venv python3-pip nginx git
```

## 2) Descargar el código
```bash
sudo mkdir -p /opt/qrtracker
sudo chown $USER:$USER /opt/qrtracker
git clone https://github.com/TU_USUARIO/TU_REPO.git /opt/qrtracker
cd /opt/qrtracker
```

## 3) Entorno de Python e instalar librerías
```bash
python3 -m venv venv
./venv/bin/pip install --upgrade pip
./venv/bin/pip install -r requirements.txt
```

## 4) Carpeta para la base de datos (persistente)
```bash
sudo mkdir -p /var/lib/qrtracker
sudo chown $USER:$USER /var/lib/qrtracker
```

Prueba rápida de que arranca (Ctrl+C para salir):
```bash
QR_DB=/var/lib/qrtracker/qr_tracker.db ./venv/bin/gunicorn qr_tracker:app --bind 127.0.0.1:8000
```

## 5) Servicio systemd (para que corra solo y se reinicie)
Crea el archivo:
```bash
sudo nano /etc/systemd/system/qrtracker.service
```
Pega esto (ajusta `User` a tu usuario; si entraste como root, pon tu usuario normal):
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
ExecStart=/opt/qrtracker/venv/bin/gunicorn qr_tracker:app --bind 127.0.0.1:8000 --workers 2
Restart=always

[Install]
WantedBy=multi-user.target
```
Actívalo:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now qrtracker
sudo systemctl status qrtracker      # debe decir "active (running)"
```

**Acceso al panel (importante):**
- `QR_USER` y `QR_PASS` son el usuario y contraseña para entrar al panel. Cámbialos
  por unos tuyos y fuertes; si no los defines, quedan en `admin` / `admin` (inseguro).
- `QR_SECRET` firma las sesiones. Genera uno con `openssl rand -hex 32` y pégalo.
  Si no lo defines, cada reinicio cierra todas las sesiones abiertas.
- Las rutas de escaneo (`/s/...`) quedan abiertas al público, como debe ser; solo
  el panel y la administración piden login.

## 6) Nginx (puerta de entrada desde internet)
```bash
sudo nano /etc/nginx/sites-available/qrtracker
```
Pega (cambia el dominio):
```nginx
server {
    listen 80;
    server_name qr.midominio.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host $host;
    }
}
```
Activa y recarga:
```bash
sudo ln -s /etc/nginx/sites-available/qrtracker /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```
Esos encabezados `X-Forwarded-*` son clave: con ellos la app sabe que está
detrás de HTTPS y genera los QR con `https://qr.midominio.com`.

## 7) Firewall
```bash
sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'
sudo ufw enable
```

## 8) HTTPS gratis (Certbot)
```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d qr.midominio.com
```
Sigue las preguntas (email, aceptar, redirigir HTTP→HTTPS). Certbot configura
el certificado y lo renueva solo. Listo: abre `https://qr.midominio.com`.

---

## Actualizar la app más adelante
Cuando cambies el código y lo subas a GitHub:
```bash
cd /opt/qrtracker
git pull
./venv/bin/pip install -r requirements.txt     # solo si cambiaron librerías
sudo systemctl restart qrtracker
```

## Respaldo de los datos (hazlo seguido)
Toda la info vive en un archivo:
```bash
cp /var/lib/qrtracker/qr_tracker.db ~/respaldo_$(date +%F).db
```
También puedes exportar a CSV desde el propio tablero (enlace "exportar CSV").

## Si algo falla
- Ver registros de la app: `sudo journalctl -u qrtracker -n 50 --no-pager`
- Ver estado de Nginx: `sudo nginx -t`
- La app no responde: `sudo systemctl restart qrtracker`

## Recordatorios
- Pon un aviso de privacidad en la landing (recopilas ubicación y datos de dispositivo).
- Con dominio propio los QR impresos quedan con tu marca y dan más confianza al cliente.
