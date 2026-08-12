import os
from pathlib import Path

from flask import Flask, render_template

from .extensions import db
from .utils import csrf_token


def create_app(test_config=None):
    """Create and configure the CultureMate application."""
    app = Flask(__name__, instance_relative_config=True)
    instance_path = Path(app.instance_path)
    instance_path.mkdir(parents=True, exist_ok=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("CULTUREMATE_SECRET_KEY", "culturemate-local-development-key"),
        SQLALCHEMY_DATABASE_URI=f"sqlite:///{instance_path / 'culturemate.db'}",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        MAX_CONTENT_LENGTH=1 * 1024 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    app.jinja_env.globals["csrf_token"] = csrf_token

    from . import models  # noqa: F401
    from .auth import bp as auth_bp
    from .main import bp as main_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)

    from .commands import seed_demo
    from .models import ensure_languages

    app.cli.add_command(seed_demo)

    @app.errorhandler(400)
    def bad_request(error):
        return render_template("errors/error.html", code=400, title="请求没有通过检查", detail=error.description), 400

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/error.html", code=403, title="你没有执行此操作的权限", detail="只有相应资源的拥有者或邀请接收者可以执行此操作。"), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/error.html", code=404, title="没有找到这个页面", detail="内容可能已被移除，或者地址输入有误。"), 404

    @app.errorhandler(413)
    def too_large(error):
        return render_template("errors/error.html", code=413, title="提交内容太大", detail="请精简输入内容后重新提交。"), 413

    with app.app_context():
        db.create_all()
        ensure_languages()
    return app

