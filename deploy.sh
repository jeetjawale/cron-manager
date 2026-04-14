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

# 4. Generate systemd services
echo "⚙️  Configuring systemd services..."
API_SERVICE_FILE="/etc/systemd/system/cron-manager-api.service"
WORKER_SERVICE_FILE="/etc/systemd/system/cron-manager-worker.service"
SCHEDULER_SERVICE_FILE="/etc/systemd/system/cron-manager-scheduler.service"
RUNNER_SERVICE_FILE="/etc/systemd/system/cron-manager-runner.service"
ENV_FILE="/etc/cron-manager.env"

# Require operator to pre-create the env file with real secrets
if [ ! -f "$ENV_FILE" ]; then
    echo "❌ $ENV_FILE does not exist."
    echo "   Create it first with real secrets. Example:"
    echo "   POSTGRES_PASSWORD=$(python3 -c "import secrets; print(secrets.token_hex(16))")"
    echo "   JWT_SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_hex(32))")"
    echo "   FIELD_ENCRYPT_KEY=$(python3 -c "import secrets; print(secrets.token_hex(32))")"
    exit 1
fi

# Validate that placeholder values have been replaced
source "$ENV_FILE"
if [ "${POSTGRES_PASSWORD:-}" = "example-password" ] || [ "${POSTGRES_PASSWORD:-}" = "" ]; then
    echo "❌ POSTGRES_PASSWORD in $ENV_FILE is still the example value. Set a real password."
    exit 1
fi
if [ "${JWT_SECRET_KEY:-}" = "example-jwt-secret-change-me-before-production" ] || [ "${JWT_SECRET_KEY:-}" = "" ]; then
    echo "❌ JWT_SECRET_KEY in $ENV_FILE is still the example value. Generate a real secret."
    exit 1
fi
if [ "${FIELD_ENCRYPT_KEY:-}" = "example-field-encryption-key-change-me-before-production" ] || [ "${FIELD_ENCRYPT_KEY:-}" = "" ]; then
    echo "❌ FIELD_ENCRYPT_KEY in $ENV_FILE is still the example value. Generate a real key."
    exit 1
fi

cat > "$API_SERVICE_FILE" <<EOF
[Unit]
Description=Cron Manager API
After=network.target

[Service]
User=$EXEC_USER
Group=$EXEC_USER
WorkingDirectory=$PROJECT_DIR/backend
Environment="PATH=$PROJECT_DIR/backend/venv/bin"
EnvironmentFile=$ENV_FILE
Environment="RUN_SCHEDULER=false"
ExecStart=$PROJECT_DIR/backend/venv/bin/gunicorn -k geventwebsocket.gunicorn.workers.GeventWebSocketWorker -w 1 -b 127.0.0.1:5000 app:app
Restart=always

[Install]
WantedBy=multi-user.target
EOF

cat > "$WORKER_SERVICE_FILE" <<EOF
[Unit]
Description=Cron Manager Worker
After=network.target

[Service]
User=$EXEC_USER
Group=$EXEC_USER
WorkingDirectory=$PROJECT_DIR/backend
Environment="PATH=$PROJECT_DIR/backend/venv/bin"
EnvironmentFile=$ENV_FILE
ExecStart=$PROJECT_DIR/backend/venv/bin/python scripts/run_worker.py
Restart=always

[Install]
WantedBy=multi-user.target
EOF

cat > "$SCHEDULER_SERVICE_FILE" <<EOF
[Unit]
Description=Cron Manager Scheduler
After=network.target

[Service]
User=$EXEC_USER
Group=$EXEC_USER
WorkingDirectory=$PROJECT_DIR/backend
Environment="PATH=$PROJECT_DIR/backend/venv/bin"
EnvironmentFile=$ENV_FILE
Environment="RUN_SCHEDULER=true"
ExecStart=$PROJECT_DIR/backend/venv/bin/python scripts/run_scheduler.py
Restart=always

[Install]
WantedBy=multi-user.target
EOF

cat > "$RUNNER_SERVICE_FILE" <<EOF
[Unit]
Description=Cron Manager Runner
After=network.target

[Service]
User=$EXEC_USER
Group=$EXEC_USER
WorkingDirectory=$PROJECT_DIR/backend
Environment="PATH=$PROJECT_DIR/backend/venv/bin"
EnvironmentFile=$ENV_FILE
ExecStart=$PROJECT_DIR/backend/venv/bin/python scripts/run_runner.py
Restart=always

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable cron-manager-api.service cron-manager-worker.service cron-manager-scheduler.service cron-manager-runner.service
systemctl restart cron-manager-api.service cron-manager-worker.service cron-manager-scheduler.service cron-manager-runner.service
echo "✅ API, worker, scheduler, and runner services configured and started."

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
echo "Cron Manager API, worker, and scheduler are now running as separate services."
echo "➡️  Access the app at: http://localhost or via your server's IP address."
