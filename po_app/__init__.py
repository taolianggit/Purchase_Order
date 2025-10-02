from flask import Flask
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
import click
from werkzeug.security import generate_password_hash

from config import Config


db = SQLAlchemy()
login_manager = LoginManager()
migrate = Migrate()


def create_app(config_class: type[Config] = Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    migrate.init_app(app, db)

    from . import models  # noqa: F401 ensure models are registered
    from .routes import main_bp, auth_bp, admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(admin_bp)

    with app.app_context():
        db.create_all()

    @app.shell_context_processor
    def shell_context():
        return {"db": db, "models": models}

    @app.cli.command("create-admin")
    @click.option("--username", prompt=True)
    @click.option("--email", prompt=True, default="", show_default=False)
    @click.password_option("--password")
    def create_admin(username: str, email: str, password: str) -> None:
        """Create or update a local administrator."""

        from .models import User

        user = db.session.execute(
            db.select(User).where(User.username == username)
        ).scalar_one_or_none()
        if not user:
            user = User(username=username)
        user.email = email or user.email
        user.is_admin = True
        user.auth_source = "local"
        user.password_hash = generate_password_hash(password)
        db.session.add(user)
        db.session.commit()
        click.secho(f"Administrator '{username}' is ready.", fg="green")

    return app
