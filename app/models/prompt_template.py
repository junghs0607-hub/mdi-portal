"""Prompt template model (STEP 11).

A prompt template is an admin-managed, reusable prompt body that supports
placeholders substituted at render time. Supported variables (exactly):

    {{genre}}            (장르)
    {{topic}}            (주제)
    {{style}}            (영상/스토리 스타일)
    {{duration}}         (영상 길이(초))
    {{language}}         (언어)
    {{blueprint}}        (Story Blueprint / beats)
    {{scene}}            (Scene 정보)
    {{consistencyLock}}  (공통 설정/일관성 잠금)

Rendering uses a safe, whitelisted substitution — no Python ``str.format`` /
attribute access is ever evaluated.
"""

from __future__ import annotations

import re
from datetime import datetime

from ..extensions import db

# The exact set of variables a template may use (STEP 11 spec).
PROMPT_VARIABLES = (
    "genre",
    "topic",
    "style",
    "duration",
    "language",
    "blueprint",
    "scene",
    "consistencyLock",
)

_PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")


def render_template_template(content: str, variables: dict) -> str:
    """Whitelisted substitution of ``{{name}}`` placeholders.

    Unknown places are left intact so the admin can spot unsupported variables.
    Values are coerced to strings; ``None`` becomes an empty string.
    """
    content = content or ""

    def _repl(match: re.Match) -> str:
        name = match.group(1)
        if name in variables:
            value = variables[name]
            return "" if value is None else str(value)
        return match.group(0)  # leave unknown placeholder visible

    return _PLACEHOLDER_RE.sub(_repl, content)


def template_variables(content: str) -> list[str]:
    """Return the distinct placeholder names used in ``content``."""
    return sorted({m.group(1) for m in _PLACEHOLDER_RE.finditer(content or "")})


class PromptTemplate(db.Model):
    __tablename__ = "prompt_templates"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    key = db.Column(db.String(80), unique=True, nullable=False, index=True)
    description = db.Column(db.String(255), nullable=False, default="")
    category = db.Column(db.String(40), nullable=False, default="video")
    content = db.Column(db.Text, nullable=False, default="")

    is_active = db.Column(db.Boolean, nullable=False, default=True)
    is_default = db.Column(db.Boolean, nullable=False, default=False)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    def render(self, variables: dict) -> str:
        return render_template_template(self.content, variables)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "key": self.key,
            "description": self.description,
            "category": self.category,
            "content": self.content,
            "variables": PROMPT_VARIABLES,
            "used_variables": template_variables(self.content),
            "is_active": self.is_active,
            "is_default": self.is_default,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"<PromptTemplate {self.key}>"
