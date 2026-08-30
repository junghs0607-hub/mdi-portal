"""Video project model.

A project groups the inputs needed to generate an AI video:

    * genre          (장르)
    * topic          (주제)
    * duration_seconds (30 / 60 / 90 / 120초)
    * story_style    (스토리 스타일)
    * video_style    (영상 스타일)

Every project belongs to exactly one user (``owner_id``). Ownership is enforced
at the API layer: a user may only access their own projects.
"""
from __future__ import annotations

from datetime import datetime

from ..extensions import db

# Allowed durations in seconds (30·60·90·120).
DURATION_CHOICES = (30, 60, 90, 120)

# Allowed aspect ratios (width:height). Default is 9:16 (vertical).
ASPECT_RATIO_CHOICES = ("9:16", "16:9", "1:1", "4:5", "5:4", "4:3", "3:4", "21:9")
DEFAULT_ASPECT_RATIO = "9:16"

# Project lifecycle statuses for later steps (rendering pipeline etc.).
STATUS_CHOICES = ("draft", "processing", "completed", "failed")


class VideoProject(db.Model):
    __tablename__ = "video_projects"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False, index=True
    )
    owner = db.relationship("User", back_populates="projects")

    # --- STEP 3 inputs ----------------------------------------------------
    genre = db.Column(db.String(80), nullable=False)
    topic = db.Column(db.String(255), nullable=False)
    duration_seconds = db.Column(db.Integer, nullable=False)
    story_style = db.Column(db.String(120), nullable=False)
    video_style = db.Column(db.String(120), nullable=False)
    aspect_ratio = db.Column(db.String(10), nullable=False, default=DEFAULT_ASPECT_RATIO)

    # --- Metadata ---------------------------------------------------------
    status = db.Column(db.String(20), nullable=False, default="draft")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # --- STEP 5 pipeline (one-to-one) -------------------------------------
    story_blueprint = db.relationship(
        "StoryBlueprint", back_populates="project", uselist=False, cascade="all, delete-orphan"
    )
    transformation_blueprint = db.relationship(
        "TransformationBlueprint",
        back_populates="project",
        uselist=False,
        cascade="all, delete-orphan",
    )
    narration_script = db.relationship(
        "NarrationScript", back_populates="project", uselist=False, cascade="all, delete-orphan"
    )
    scene_world = db.relationship(
        "SceneWorld", back_populates="project", uselist=False, cascade="all, delete-orphan"
    )
    scenes = db.relationship(
        "Scene", back_populates="project", order_by="Scene.scene_number", cascade="all, delete-orphan"
    )

    # --- STEP 7 TTS defaults (applied to all scenes unless overridden) -----
    tts_provider = db.Column(db.String(40), nullable=False, default="local")
    tts_model = db.Column(db.String(120), nullable=False, default="")
    tts_voice = db.Column(db.String(120), nullable=False, default="")
    tts_language = db.Column(db.String(20), nullable=False, default="ko")
    tts_speed = db.Column(db.Float, nullable=False, default=1.0)
    tts_pitch = db.Column(db.Float, nullable=False, default=1.0)

    # --- STEP 8 video defaults (provider/model/api-url/api-key/res/fps/ratio)
    video_provider = db.Column(db.String(40), nullable=False, default="local")
    video_model = db.Column(db.String(120), nullable=False, default="")
    video_api_url = db.Column(db.String(255), nullable=False, default="")
    video_api_key = db.Column(db.String(512), nullable=False, default="")
    video_resolution = db.Column(db.String(20), nullable=False, default="1920x1080")
    video_fps = db.Column(db.Float, nullable=False, default=30.0)
    video_aspect_ratio = db.Column(db.String(10), nullable=False, default=DEFAULT_ASPECT_RATIO)

    # --- STEP 9 render job (one-to-one) -----------------------------------
    render = db.relationship(
        "VideoRender", back_populates="project", uselist=False, cascade="all, delete-orphan"
    )

    # --- STEP 10 pipeline jobs (one-to-many) ------------------------------
    jobs = db.relationship(
        "VideoJob",
        back_populates="project",
        order_by="VideoJob.created_at.desc()",
        cascade="all, delete-orphan",
    )

    # --- STEP 12 localized versions (one-to-many) -------------------------
    locales = db.relationship(
        "ProjectLocale",
        back_populates="project",
        order_by="ProjectLocale.language_code",
        cascade="all, delete-orphan",
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "owner_id": self.owner_id,
            "genre": self.genre,
            "topic": self.topic,
            "duration_seconds": self.duration_seconds,
            "story_style": self.story_style,
            "video_style": self.video_style,
            "aspect_ratio": self.aspect_ratio,
            "tts_provider": self.tts_provider,
            "tts_model": self.tts_model,
            "tts_voice": self.tts_voice,
            "tts_language": self.tts_language,
            "tts_speed": self.tts_speed,
            "tts_pitch": self.tts_pitch,
            "video_provider": self.video_provider,
            "video_model": self.video_model,
            "video_api_url": self.video_api_url,
            "video_resolution": self.video_resolution,
            "video_fps": self.video_fps,
            "video_aspect_ratio": self.video_aspect_ratio,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<VideoProject {self.id} owner={self.owner_id}>"
