from flask import Flask, jsonify
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from flask_mail import Mail
from config import Config
from datetime import datetime
import logging
import os
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Flask extensions (global instances)
login_manager = LoginManager()
csrf = CSRFProtect()
mail = Mail()
db = SQLAlchemy()
migrate = Migrate()

def create_app(config_class=Config):
    """Create and configure the Flask application"""
    app = Flask(__name__)
    app.config.from_object(config_class)
    if not app.config.get('TESTING') and not app.config.get('DEBUG'):
        if not app.config.get('SECRET_KEY') or app.config.get('SECRET_KEY') in {'dev-key-please-change-in-production', 'change-this-in-production'}:
            raise RuntimeError('SECRET_KEY must be set to a strong value outside development.')
    
    logger.info("Starting minimal Flask application...")
    
    # Normalize DATABASE_URL if present (postgres:// -> postgresql://)
    db_url = app.config.get('DATABASE_URL')
    if db_url:
        if db_url.startswith('postgres://'):
            db_url = db_url.replace('postgres://', 'postgresql://', 1)
        app.config['SQLALCHEMY_DATABASE_URI'] = db_url
        logger.info("Database URL configured and normalized")

    # Initialize extensions
    logger.info("Initializing login manager...")
    login_manager.init_app(app)
    
    logger.info("Initializing CSRF protection...")
    csrf.init_app(app)
    
    logger.info("Initializing mail...")
    mail.init_app(app)
    
    logger.info("Initializing SQLAlchemy and Migrate...")
    db.init_app(app)
    migrate.init_app(app, db)
    
    # Configure login
    login_manager.login_view = 'auth.login'
    login_manager.login_message_category = 'info'
    
    # Health check route
    @app.route('/health')
    def health_check():
        return jsonify({'status': 'healthy', 'message': 'Application is running'})
    
    # Remove basic home route - let main blueprint handle it
    # @app.route('/')
    # def home():
    #     return '''
    #     <h1>Mayur Prabhune - Website</h1>
    #     <p>Application is running successfully!</p>
    #     <p><a href="/health">Health Check</a></p>
    #     <p>Domain: mayurprabhune.in</p>
    #     '''
    
    # Global template variables
    @app.context_processor
    def inject_contact_info():
        return {
            'CONTACT_EMAIL': app.config.get('ADMIN_EMAIL', 'admin@example.com'),
            'CONTACT_PHONE': app.config.get('CONTACT_PHONE', ''),
            'CONTACT_LINKEDIN': app.config.get('CONTACT_LINKEDIN', '')
        }
    
    # Add context processor to make 'now' available in all templates
    @app.context_processor
    def inject_now():
        return {'now': datetime.utcnow()}

    @app.context_processor
    def inject_site_settings():
        from app.site_settings import get_site_settings
        return {'site_settings': get_site_settings()}
    
    # Core routes are required. Fail startup if one cannot be imported.
    from app.routes.main import bp as main_bp
    from app.routes.auth import bp as auth_bp
    from app.routes.admin import bp as admin_bp
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(admin_bp, url_prefix='/admin')

    @app.cli.command('sync-social-posts')
    def sync_social_posts_command():
        """Fetch configured public LinkedIn and Instagram posts once."""
        import click
        from app.social_sync import sync_social_posts

        result = sync_social_posts()
        click.echo(f"Synced providers: {result['configured']}; saved: {result['saved']}; failed: {result['failures']}")
        if not result['configured']:
            raise click.ClickException(
                'No social provider is configured. Set LinkedIn and/or Instagram access tokens for this service.'
            )
        if result['failures']:
            raise click.ClickException('One or more social provider syncs failed; check service logs for details.')

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault('X-Content-Type-Options', 'nosniff')
        response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
        response.headers.setdefault('X-Frame-Options', 'DENY')
        response.headers.setdefault('Permissions-Policy', 'camera=(), microphone=(), geolocation=()')
        if not app.debug and os.environ.get('RAILWAY_ENVIRONMENT'):
            response.headers.setdefault('Strict-Transport-Security', 'max-age=31536000; includeSubDomains')
        return response
    
    logger.info("Application initialized successfully")
    return app
