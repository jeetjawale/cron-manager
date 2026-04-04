#!/usr/bin/env bash
# Production Deployment Script for Cron Manager
# Usage: sudo bash deploy.sh

set -e

# Make sure we're running as root because we need to configure systemd and nginx
if [ "$(id -u)" -ne 0 ]; then
    echo "❌ This script must be run as root (or with sudo)."
    echo "Usage: sudo bash deploy.sh"
    exit 1
fi

# Identify the actual user to run the service as (not root, for safety, unless sudo wasn't used)
EXEC_USER=${SUDO_USER:-$USER}
if [ "$EXEC_USER" = "root" ]; then
    echo "⚠️ Warning: You are deploying as the root user. Jobs will run directly as root."
    echo "It is highly recommended to run this script using sudo as a normal user."
    read -p "Are you sure you want to proceed as root? [y/N]: " PROCEED
    if [[ ! "$PROCEED" =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Get the absolute path to the project directory (directory of this script)
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" &> /dev/null && pwd)"
echo "✅ Project directory: $PROJECT_DIR"
echo "✅ Executing user: $EXEC_USER"

# 1. Install system dependencies if possible (Debian/Ubuntu)
if command -v apt-get &> /dev/null; then
    echo "📦 Installing system requirements (nginx, curl, python3-venv)..."
    apt-get update
    apt-get install -y nginx curl python3-venv python3-pip
elif command -v dnf &> /dev/null; then
    dnf install -y nginx curl python3
fi

# 2. Build the Frontend
echo "🏗️  Building Vite Frontend..."
cd "$PROJECT_DIR/frontend"
# Check if npm is installed
if ! command -v npm &> /dev/null; then
    echo "❌ npm is not installed. Please install Node.js and npm first."
    exit 1
fi

# Drop privileges to install and build the frontend safely
sudo -u "$EXEC_USER" bash -c "npm install"
sudo -u "$EXEC_USER" bash -c "npm run build"
echo "✅ Frontend built to $PROJECT_DIR/frontend/dist"

# 3. Setup Python Backend Virtual Environment
echo "🐍 Setting up Python virtual environment..."
cd "$PROJECT_DIR/backend"

# Ensure venv exists
if [ ! -d "venv" ]; then
    sudo -u "$EXEC_USER" bash -c "python3 -m venv venv"
fi

# Install dependencies into the venv
sudo -u "$EXEC_USER" bash -c "./venv/bin/pip install --upgrade pip"
sudo -u "$EXEC_USER" bash -c "./venv/bin/pip install -r requirements.txt"
echo "✅ Python backend dependencies installed."

# 4. Generate Systemd Service
echo "⚙️  Configuring systemd service..."
SERVICE_FILE="/etc/systemd/system/cron-manager.service"

cat > "$SERVICE_FILE" <<EOF
[Unit]
Description=Cron Manager Gunicorn Service
After=network.target

[Service]
User=$EXEC_USER
Group=$EXEC_USER
WorkingDirectory=$PROJECT_DIR/backend
Environment="PATH=$PROJECT_DIR/backend/venv/bin"
# Using geventwebsocket or gevent for Flask-SocketIO compatibility.
ExecStart=$PROJECT_DIR/backend/venv/bin/gunicorn -k geventwebsocket.gunicorn.workers.GeventWebSocketWorker -w 1 -b 127.0.0.1:5000 app:app
Restart=always

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable cron-manager.service
systemctl restart cron-manager.service
echo "✅ Systemd service configured and started."

# 5. Configure Nginx
echo "🌐 Configuring Nginx reverse proxy..."
NGINX_CONF="/etc/nginx/sites-available/cron-manager"

cat > "$NGINX_CONF" <<EOF
server {
    listen 80;
    server_name _; 

    # Reverse proxy for the backend API
    location /api/ {
        proxy_pass http://127.0.0.1:5000/api/;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

    # Reverse proxy for Socket.io
    location /socket.io {
        proxy_pass http://127.0.0.1:5000/socket.io;
        proxy_http_version 1.1;
        proxy_buffering off;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "Upgrade";
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
    }

    # Serve the static Vite frontend
    location / {
        root $PROJECT_DIR/frontend/dist;
        index index.html;
        try_files \$uri \$uri/ /index.html;
    }
}
EOF

# Link site and remove default if it exists
ln -sf "$NGINX_CONF" "/etc/nginx/sites-enabled/"
if [ -f "/etc/nginx/sites-enabled/default" ]; then
    rm -f "/etc/nginx/sites-enabled/default"
fi

# Fix permissions on project directory to ensure Nginx can read the compiled bundle
# Without this, Nginx might return 403 Forbidden on the frontend static files
# since home directories are often 700 or 750
chmod a+X /home/$EXEC_USER
chmod -R a+rX "$PROJECT_DIR/frontend/dist"

if nginx -t; then
    systemctl restart nginx
    systemctl enable nginx
    echo "✅ Nginx configured and restarted."
else
    echo "❌ Nginx configuration test failed. Please check the config."
    exit 1
fi

echo ""
echo "🎉 Deployment successful!"
echo "Cron Manager is now running on a real web server!"
echo "➡️  Access the app at: http://localhost or via your server's IP address."
