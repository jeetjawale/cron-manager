from flask import Flask
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_socketio import SocketIO
from config import Config
from models.database import init_db
from services.scheduler import start_scheduler
from services.executor import set_socketio
from routes.jobs      import jobs_bp
from routes.executions import executions_bp
from routes.ai        import ai_bp
from routes.status    import status_bp
from routes.auth      import auth_bp
from routes.backup    import backup_bp
from routes.webhooks  import webhooks_bp
from routes.analytics import analytics_bp
from routes.pipelines import pipelines_bp

app = Flask(__name__)
app.config['JWT_SECRET_KEY']           = Config.JWT_SECRET_KEY
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = Config.JWT_ACCESS_TOKEN_EXPIRES

CORS(app, origins=[Config.FRONTEND_URL], supports_credentials=True)

jwt      = JWTManager(app)
socketio = SocketIO(app, cors_allowed_origins=Config.FRONTEND_URL,
                    async_mode='threading', logger=False, engineio_logger=False)
set_socketio(socketio)

app.register_blueprint(auth_bp,       url_prefix='/api/auth')
app.register_blueprint(jobs_bp,       url_prefix='/api/jobs')
app.register_blueprint(executions_bp, url_prefix='/api/executions')
app.register_blueprint(ai_bp,         url_prefix='/api/ai')
app.register_blueprint(status_bp,     url_prefix='/api/status')
app.register_blueprint(backup_bp,     url_prefix='/api/backup')
app.register_blueprint(webhooks_bp,   url_prefix='/api/webhooks')
app.register_blueprint(analytics_bp,  url_prefix='/api/analytics')
app.register_blueprint(pipelines_bp,  url_prefix='/api/pipelines')

@app.route('/api/health')
def health():
    return {'status': 'ok'}

@socketio.on('connect')
def on_connect():
    print('WS connected')

@socketio.on('disconnect')
def on_disconnect():
    print('WS disconnected')

if __name__ == '__main__':
    init_db()
    start_scheduler()
    socketio.run(app, debug=Config.DEBUG, port=5000, allow_unsafe_werkzeug=True)