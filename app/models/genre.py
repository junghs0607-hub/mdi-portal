"""Genre model.

A genre stores the AI-generation settings used when producing a video of that
genre. The six settings are:

    story          (스토리)
    visual         (비주얼)
    camera         (카메라)
    transformation (변환)
    narration      (내레이션)
    prompt         (프롬프트)

Default genres are seeded on first boot (see ``_seed_genres`` in
``app/__init__.py``).
"""
from __future__ import annotations

from datetime import datetime

from ..extensions import db

# The six settings a genre carries. Kept as a tuple so the API/UI can iterate.
GENRE_SETTINGS = ("story", "visual", "camera", "transformation", "narration", "prompt")

# Default genres seeded on first boot.
DEFAULT_GENRES = [
    "건축",
    "공간최적화",
    "요리",
    "과학",
    "IT",
    "역사",
    "미스터리",
    "여행",
    "자동차",
    "자연",
    "라이프스타일",
    "경제",
    "건강",
    "리뷰",
    "교육",
    "기타",
]


class Genre(db.Model):
    __tablename__ = "genres"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False, index=True)
    slug = db.Column(db.String(80), unique=True, nullable=False, index=True)
    is_default = db.Column(db.Boolean, nullable=False, default=False)
    sort_order = db.Column(db.Integer, nullable=False, default=0)

    # --- AI settings ------------------------------------------------------
    story = db.Column(db.Text, nullable=False, default="")
    visual = db.Column(db.Text, nullable=False, default="")
    camera = db.Column(db.Text, nullable=False, default="")
    transformation = db.Column(db.Text, nullable=False, default="")
    narration = db.Column(db.Text, nullable=False, default="")
    prompt = db.Column(db.Text, nullable=False, default="")

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    def settings_dict(self) -> dict:
        return {setting: (getattr(self, setting) or "") for setting in GENRE_SETTINGS}

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "is_default": self.is_default,
            "sort_order": self.sort_order,
            **self.settings_dict(),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<Genre {self.name}>"
