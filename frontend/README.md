# ⏱ CronManager

A powerful, self-hosted cron job manager with a modern web UI, AI-powered scheduling, live log streaming, and team support.

![Dashboard](docs/screenshots/dashboard.png)

## ✨ Features

- **5 Job Types** — Shell commands, HTTP requests, SSH remote, Docker containers, Port monitoring
- **AI Cron Generator** — Describe your schedule in plain English, get a cron expression
- **Live Log Streaming** — Watch job output in real-time via WebSocket
- **Team Support** — 3 roles (Admin / Manager / User) with invite codes
- **Pipelines** — Chain jobs together, stop on first failure
- **Webhooks** — Trigger jobs from GitHub Actions, CI/CD, or any HTTP client
- **Notifications** — Telegram and email alerts on failure/recovery
- **Analytics Dashboard** — Success rates, run history charts, per-job stats
- **Status Badges** — Embed job status in your README or dashboard
- **Security** — Rate limiting, command sanitization, JWT auth, role-based access
- **Backup & Restore** — Export/import all jobs as JSON
- **Dark/Light Mode** — Persisted theme preference

## 📸 Screenshots

| Dashboard | Jobs | Pipelines |
|-----------|------|-----------|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Jobs](docs/screenshots/jobs.png) | ![Pipelines](docs/screenshots/pipelines.png) |

| Timeline | Logs | Users |
|----------|------|-------|
| ![Timeline](docs/screenshots/timeline.png) | ![Logs](docs/screenshots/logs.png) | ![Users](docs/screenshots/users.png) |

## 🚀 Quick Start

### Option 1 — Docker Compose (recommended)
```bash
git clone https://github.com/YOUR_USERNAME/cron-manager.git
cd cron-manager
cp .env.example .env
# Edit .env with your settings
docker-compose up -d
```

Open http://localhost:5173 — register your admin account.

### Option 2 — Manual Setup

**Requirements:** Python 3.10+, Node.js 18+
```bash
git clone https://github.com/YOUR_USERNAME/cron-manager.git
cd cron-manager
```

**Backend:**
```bash
cd backend
python3 -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example .env
# Edit .env with your settings
python app.py
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173

## ⚙️ Configuration

Copy `.env.example` to `.env` and fill in your values:
```env
# Required
JWT_SECRET_KEY=your-super-secret-key-min-32-chars

# Admin invite code — share this to give admin access on registration
ADMIN_CODE=your-secret-admin-code

# Optional — AI cron generator
ANTHROPIC_API_KEY=your_key_here

# Optional — Telegram notifications
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id

# Optional — Email notifications
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your@gmail.com
SMTP_PASS=your_app_password
SMTP_TO=alerts@yourdomain.com
```

## 👥 User Roles

| Role | Own Jobs | All Jobs | Analytics | Users |
|------|----------|----------|-----------|-------|
| **Admin** | ✅ | ✅ | ✅ | ✅ |
| **Manager** | ✅ | ✅ | ✅ | ❌ |
| **User** | ✅ | ❌ | ❌ | ❌ |

- First registered user automatically becomes **Admin**
- Set `ADMIN_CODE` in `.env` — anyone who registers with that code gets Admin role
- Admins can promote/demote users from the Users page

## 🔒 Security

- JWT authentication with 24-hour token expiry
- Rate limiting: 5 failed logins → 15-minute lockout
- Shell command sanitization — blocks `rm -rf /`, fork bombs, reverse shells, sudo, etc.
- Role-based access control on all API endpoints

## 🐳 Production Deployment

### systemd (Linux)
```bash
# Copy service files
sudo cp systemd/cron-manager-backend.service /etc/systemd/system/
sudo cp systemd/cron-manager-frontend.service /etc/systemd/system/

# Build frontend
cd frontend && npm run build

# Enable and start
sudo systemctl daemon-reload
sudo systemctl enable --now cron-manager-backend
sudo systemctl enable --now cron-manager-frontend

# View logs
journalctl -u cron-manager-backend -f
```

### Nginx + HTTPS
```nginx
server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name your-domain.com;

    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;

    # Frontend
    location / {
        proxy_pass http://localhost:4173;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
    }

    # Backend API + WebSocket
    location /api {
        proxy_pass http://localhost:5000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```
```bash
# Get SSL certificate
sudo certbot --nginx -d your-domain.com
```

## 📡 API

All endpoints require `Authorization: Bearer <token>` header.
```bash
# Login
curl -X POST http://localhost:5000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"pass123"}'

# List jobs
curl http://localhost:5000/api/jobs/ \
  -H "Authorization: Bearer $TOKEN"

# Trigger webhook (no auth needed)
curl -X POST http://localhost:5000/api/webhooks/trigger/<secret>
```

## 🏗 Tech Stack

| Layer | Tech |
|-------|------|
| Frontend | React 18, Vite, Recharts |
| Backend | Flask, APScheduler, Flask-SocketIO |
| Database | SQLite |
| Auth | JWT (flask-jwt-extended) |
| Realtime | WebSocket (Socket.IO) |

## 📁 Project Structure
```
cron-manager/
├── backend/
│   ├── routes/          # API blueprints
│   ├── services/        # Scheduler, executor, notifier
│   ├── models/          # Database schema
│   └── app.py           # Entry point
├── frontend/
│   ├── src/
│   │   ├── pages/       # Route pages
│   │   ├── components/  # Reusable components
│   │   └── context/     # Auth context
│   └── index.html
└── systemd/             # Service files
```

## 🤝 Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## 📄 License

MIT — see [LICENSE](LICENSE)