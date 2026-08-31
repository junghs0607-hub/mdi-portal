"""AI Video Platform — Flask application factory.

This package creates and configures the Flask app. All configuration is read
from environment variables (via .env when present). The database engine is
PostgreSQL, wired up through SQLAlchemy.

STEP 1 scope:
    * application factory
    * configuration from environment (.env)
    * PostgreSQL connection + health check
    * basic UI shell (base + index template)
"""
import os

from flask import Flask

from .extensions import db, jwt
from .config import Config


def create_app(config_object: type | None = None) -> Flask:
    """Create and configure the Flask application instance."""
    app = Flask(
        __name__,
        static_folder="static",
        template_folder="templates",
    )

    # --- Configuration ----------------------------------------------------
    if config_object is not None:
        app.config.from_object(config_object)
    else:
        app.config.from_object(Config)

    # Ensure the SQLAlchemy URI is always present; fall back to Config default.
    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        app.config["SQLALCHEMY_DATABASE_URI"] = Config.SQLALCHEMY_DATABASE_URI

    # --- Extensions --------------------------------------------------------
    db.init_app(app)
    jwt.init_app(app)
    _register_jwt_callbacks(jwt)

    # --- Blueprints --------------------------------------------------------
    register_blueprints(app)

    # --- Database tables (idempotent) -------------------------------------
    # Schema creation is best-effort: we must NOT let a transient DB outage
    # prevent the app from booting, otherwise /api/health could never report
    # "degraded". Connection problems are surfaced by the health endpoint.
    with app.app_context():
        try:
            db.create_all()
            _ensure_schema(app)
        except Exception as exc:  # noqa: BLE001 - log and keep serving
            app.logger.warning("Database schema creation skipped: %s", exc)
        else:
            _seed(app)

    return app


def _ensure_schema(app: Flask) -> None:
    """Idempotently apply column additions for pre-existing deployments.

    ``db.create_all()`` creates missing TABLES but does NOT add columns to
    existing tables. This helper upgrades in place for both supported
    dialects:

    * PostgreSQL: ``ALTER TABLE ... ADD COLUMN IF NOT EXISTS``
    * SQLite (and other dialects without that syntax): inspect the existing
      columns first and only issue ``ALTER TABLE ... ADD COLUMN`` for the
      missing ones.
    """
    from sqlalchemy import inspect, text

    # (column, column definition) additions for pre-existing deployments.
    column_defs = [
        ("aspect_ratio", "VARCHAR(10) NOT NULL DEFAULT '9:16'"),
        ("tts_provider", "VARCHAR(40) NOT NULL DEFAULT 'local'"),
        ("tts_model", "VARCHAR(120) NOT NULL DEFAULT ''"),
        ("tts_voice", "VARCHAR(120) NOT NULL DEFAULT ''"),
        ("tts_language", "VARCHAR(20) NOT NULL DEFAULT 'ko'"),
        ("tts_speed", "FLOAT NOT NULL DEFAULT 1.0"),
        ("tts_pitch", "FLOAT NOT NULL DEFAULT 1.0"),
        ("video_provider", "VARCHAR(40) NOT NULL DEFAULT 'local'"),
        ("video_model", "VARCHAR(120) NOT NULL DEFAULT ''"),
        ("video_api_url", "VARCHAR(255) NOT NULL DEFAULT ''"),
        ("video_api_key", "VARCHAR(512) NOT NULL DEFAULT ''"),
        ("video_resolution", "VARCHAR(20) NOT NULL DEFAULT '1920x1080'"),
        ("video_fps", "FLOAT NOT NULL DEFAULT 30.0"),
        ("video_aspect_ratio", "VARCHAR(10) NOT NULL DEFAULT '9:16'"),
    ]

    # Flask-SQLAlchemy 3.x exposes ``db.engine`` as a property; older setups
    # used a method. Support both.
    engine = db.engine() if callable(db.engine) else db.engine
    dialect = engine.dialect.name
    try:
        existing = {
            col["name"]
            for col in inspect(engine).get_columns("video_projects")
        }
    except Exception as exc:  # noqa: BLE001 - table may not exist yet
        app.logger.warning("Schema inspect skipped: %s", exc)
        return

    for column, definition in column_defs:
        if dialect == "postgresql":
            stmt = (
                "ALTER TABLE video_projects ADD COLUMN IF NOT EXISTS "
                f"{column} {definition}"
            )
        else:
            if column in existing:
                continue
            stmt = f"ALTER TABLE video_projects ADD COLUMN {column} {definition}"
        try:
            db.session.execute(text(stmt))
            db.session.commit()
        except Exception as exc:  # noqa: BLE001
            app.logger.warning("Schema ensure skipped (%s...): %s", stmt[:40], exc)
            db.session.rollback()


def _register_jwt_callbacks(jwt_manager) -> None:
    """Configure token-blocklist and error callbacks on the JWT manager."""

    @jwt_manager.token_in_blocklist_loader
    def _check_blocklist(_jwt_header, jwt_payload):
        from .models import TokenBlocklist

        jti = jwt_payload.get("jti")
        if not jti:
            return False
        return db.session.query(TokenBlocklist).filter_by(jti=jti).first() is not None

    @jwt_manager.revoked_token_loader
    def _revoked_token_callback(_jwt_header, jwt_payload):
        from flask import jsonify

        return jsonify({"error": "토큰이 폐기되었습니다."}), 401

    @jwt_manager.invalid_token_loader
    def _invalid_token_callback(reason):
        from flask import jsonify

        return jsonify({"error": f"유효하지 않은 토큰입니다: {reason}"}), 422

    @jwt_manager.expired_token_loader
    def _expired_token_callback(_jwt_header, jwt_payload):
        from flask import jsonify

        return jsonify({"error": "토큰이 만료되었습니다."}), 401

    @jwt_manager.unauthorized_loader
    def _missing_token_callback(reason):
        from flask import jsonify

        return jsonify({"error": "인증 토큰이 필요합니다."}), 401


def _seed(app: Flask) -> None:
    """Idempotently create default roles, admin, genres, AI providers, and languages."""
    _seed_roles_and_admin(app)
    _seed_genres()
    _seed_ai_providers()
    _seed_prompt_templates()
    _seed_system_settings()
    _seed_languages()


def _seed_roles_and_admin(app: Flask) -> None:
    from .models import Role, User

    existing_names = {r.name for r in db.session.query(Role).all()}
    created = []
    for name in Role.default_names():
        if name not in existing_names:
            db.session.add(Role(name=name, description="관리자" if name == "ADMIN" else "일반 사용자"))
            created.append(name)
    if created:
        db.session.commit()

    admin_email = app.config.get("INITIAL_ADMIN_EMAIL", "admin@example.com").lower()
    admin = db.session.query(User).filter_by(email=admin_email).first()
    if admin is None:
        admin_role = db.session.query(Role).filter_by(name=Role.ROLE_ADMIN).first()
        if admin_role is not None:
            admin = User(
                email=admin_email,
                full_name=app.config.get("INITIAL_ADMIN_NAME", "관리자"),
                role=admin_role,
            )
            admin.set_password(app.config.get("INITIAL_ADMIN_PASSWORD", "admin123"))
            db.session.add(admin)
            db.session.commit()


def _slugify(name: str) -> str:
    """Produce a filesystem/URL-safe slug (Korean preserved)."""
    import re

    slug = re.sub(r"[^\w\-]+", "-", name.strip().lower(), flags=re.UNICODE).strip("-")
    if not slug:
        slug = "genre"
    return slug[:80]


def _seed_genres() -> None:
    """Create default genres if the table is empty."""
    from .models import DEFAULT_GENRES, Genre

    if db.session.query(Genre).count() > 0:
        return

    for idx, name in enumerate(DEFAULT_GENRES, start=1):
        db.session.add(
            Genre(
                name=name,
                slug=_slugify(name),
                is_default=True,
                sort_order=idx,
                # Per-genre default guidance; admin can edit later.
                story=f"{name} 스토리",   # noqa: E501
                visual=f"{name} 비주얼",
                camera="시네마틱",
                transformation=f"{name} 전환",
                narration=f"{name} 내레이션",
                prompt=f"{name} 프롬프트",
            )
        )
    db.session.commit()


def _seed_ai_providers() -> None:
    """Create default providers + models if none exist."""
    from .models import DEFAULT_PROVIDERS, AIModel, AIProvider

    if db.session.query(AIProvider).count() > 0:
        return

    for idx, (key, spec) in enumerate(DEFAULT_PROVIDERS.items(), start=1):
        provider = AIProvider(
            key=key,
            name=spec["name"],
            base_url=spec["base_url"],
            is_active=True,
            is_default=(idx == 1),
        )
        db.session.add(provider)
        for m_idx, model_name in enumerate(spec["models"], start=1):
            db.session.add(
                AIModel(
                    provider=provider,
                    name=model_name,
                    display_name=model_name,
                    is_active=True,
                    is_default=(m_idx == 1),
                )
            )
    db.session.commit()


def _seed_prompt_templates() -> None:
    """Create default prompt templates (STEP 11) if the table is empty."""
    from .models import PromptTemplate

    if db.session.query(PromptTemplate).count() > 0:
        return

    defaults = [
        (
            "기본 비디오 프롬프트",
            "default-video",
            "video",
            "영상 생성에 사용하는 기본 프롬프트입니다.",
            "장르: {{genre}}\n주제: {{topic}}\n스타일: {{style}}\n"
            "길이: {{duration}}초\n언어: {{language}}\n\n"
            "블루프린트:\n{{blueprint}}\n\n"
            "씬 정보:\n{{scene}}\n\n"
            "일관성 잠금: {{consistencyLock}}",
            True,
            True,
        ),
        (
            "스토리 요약 프롬프트",
            "story-summary",
            "story",
            "스토리/대본 요약에 사용하는 프롬프트입니다.",
            "구성: {{style}}\n주제: {{topic}}\n장르: {{genre}}\n언어: {{language}}\n"
            "길이: {{duration}}초\n\n블루프린트(7비트):\n{{blueprint}}",
            True,
            False,
        ),
        (
            "TTS 내레이션 프롬프트",
            "tts-narration",
            "tts",
            "TTS 내레이션 생성에 사용하는 프롬프트입니다.",
            "언어: {{language}}\n길이: {{duration}}초\n스타일: {{style}}\n\n"
            "내레이션 내용:\n{{scene}}\n\n일관성: {{consistencyLock}}",
            True,
            False,
        ),
    ]
    for name, key, category, description, content, active, is_default in defaults:
        db.session.add(
            PromptTemplate(
                name=name,
                key=key,
                category=category,
                description=description,
                content=content,
                is_active=active,
                is_default=is_default,
            )
        )
    db.session.commit()


def _seed_system_settings() -> None:
    """Create the default TTS / Video dashboard settings (STEP 11) if missing."""
    from .models import SystemSetting

    defaults = {
        "tts.default.provider": ("local", "기본 TTS 제공자"),
        "tts.default.model": ("", "기본 TTS 모델"),
        "tts.default.voice": ("", "기본 TTS 음성"),
        "tts.default.language": ("ko", "기본 TTS 언어"),
        "tts.default.speed": (1.0, "기본 TTS 속도"),
        "tts.default.pitch": (1.0, "기본 TTS 피치"),
        "video.default.provider": ("local", "기본 비디오 제공자"),
        "video.default.model": ("", "기본 비디오 모델"),
        "video.default.api_url": ("", "기본 비디오 API URL"),
        "video.default.api_key": ("", "기본 비디오 API Key"),
        "video.default.resolution": ("1920x1080", "기본 해상도"),
        "video.default.fps": (30.0, "기본 FPS"),
        "video.default.aspect_ratio": ("9:16", "기본 비율"),
    }
    for key, (value, description) in defaults.items():
        if db.session.query(SystemSetting).filter_by(key=key).first():
            continue
        row = SystemSetting(key=key, description=description)
        row.value_json = value
        db.session.add(row)
    db.session.commit()


def _seed_languages() -> None:
    """Create the supported languages (STEP 12) if the table is empty."""
    from .models import SUPPORTED_LANGUAGES, Language

    if db.session.query(Language).count() > 0:
        return
    for code, name, native_name, locale, active, is_default in SUPPORTED_LANGUAGES:
        db.session.add(
            Language(
                code=code,
                name=name,
                native_name=native_name,
                locale=locale,
                is_active=active,
                is_default=is_default,
                # Default per-language TTS voice (local placeholder).
                tts_provider="local",
                tts_model="",
                tts_voice=f"{code}-default",
                tts_speed=1.0,
                tts_pitch=1.0,
            )
        )
    db.session.commit()


def register_blueprints(app: Flask) -> None:
    """Register all application blueprints."""
    from .blueprints.health import health_bp
    from .blueprints.main import main_bp
    from .blueprints.api import api_bp
    from .blueprints.auth import auth_bp
    from .blueprints.admin import admin_bp
    from .blueprints.projects import projects_bp
    from .blueprints.genres import genres_bp
    from .blueprints.ai_settings import ai_settings_bp
    from .blueprints.pipeline import pipeline_bp
    from .blueprints.scenes import scenes_bp
    from .blueprints.tts import tts_bp
    from .blueprints.video import video_bp
    from .blueprints.composition import composition_bp
    from .blueprints.jobs import jobs_bp
    from .blueprints.admin_dashboard import admin_dashboard_bp
    from .blueprints.locale import locale_bp
    from .blueprints.languages import languages_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(projects_bp)
    app.register_blueprint(genres_bp)
    app.register_blueprint(ai_settings_bp)
    app.register_blueprint(pipeline_bp)
    app.register_blueprint(scenes_bp)
    app.register_blueprint(tts_bp)
    app.register_blueprint(video_bp)
    app.register_blueprint(composition_bp)
    app.register_blueprint(jobs_bp)
    app.register_blueprint(admin_dashboard_bp)
    app.register_blueprint(locale_bp)
    app.register_blueprint(languages_bp)
