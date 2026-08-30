"""Database models.

Importing models here registers them with ``db.metadata`` so ``db.create_all()``
creates their tables. Add each model to ``__all__`` to keep them importable.
"""
from ..extensions import db
from .role import Role
from .user import User
from .token_blocklist import TokenBlocklist
from .video_project import (
    ASPECT_RATIO_CHOICES,
    DEFAULT_ASPECT_RATIO,
    DURATION_CHOICES,
    STATUS_CHOICES,
    VideoProject,
)
from .genre import DEFAULT_GENRES, GENRE_SETTINGS, Genre
from .ai_provider import DEFAULT_PROVIDERS, PROVIDER_KEYS, AIProvider
from .ai_model import AIModel
from .story_blueprint import STORY_BEATS, StoryBlueprint
from .transformation_blueprint import TransformationBlueprint
from .narration_script import RATE_KOREAN_SYLLABLES_PER_SEC, NarrationScript
from .scene_world import WORLD_KEYS, SceneWorld
from .scene import VIDEO_PROMPT_KEYS, Scene
from .scene_tts import TTS_SETTINGS_KEYS, SceneTTS
from .scene_video import VIDEO_SETTINGS_KEYS, VIDEO_STATUS_CHOICES, SceneVideo
from .video_render import RENDER_STATUS_CHOICES, VideoRender
from .video_job import (
    JOB_STATUS_CHOICES,
    STAGES,
    STAGE_KEYS,
    STAGE_LABELS,
    STAGE_PROGRESS,
    TERMINAL_STATUSES,
    VideoJob,
)
from .prompt_template import PROMPT_VARIABLES, PromptTemplate, render_template_template, template_variables
from .system_setting import SystemSetting, get_setting, set_setting
from .admin_log import LOG_LEVELS, AdminLog, log_admin_event
from .language import LANGUAGE_CODES, SUPPORTED_LANGUAGES, DEFAULT_LANGUAGE, Language
from .project_locale import (
    LOCALE_STATUS_CHOICES,
    LOCALE_TERMINAL_STATUSES,
    ProjectLocale,
)
from .scene_locale import SceneLocale
from .locale_tts import LocaleTTS
from .locale_video import LOCALE_VIDEO_STATUS_CHOICES, LocaleVideo
from .locale_render import LOCALE_RENDER_STATUS_CHOICES, LocaleRender

__all__ = [
    "db",
    "Role",
    "User",
    "TokenBlocklist",
    "VideoProject",
    "DURATION_CHOICES",
    "STATUS_CHOICES",
    "ASPECT_RATIO_CHOICES",
    "DEFAULT_ASPECT_RATIO",
    "Genre",
    "GENRE_SETTINGS",
    "DEFAULT_GENRES",
    "AIProvider",
    "PROVIDER_KEYS",
    "DEFAULT_PROVIDERS",
    "AIModel",
    "StoryBlueprint",
    "STORY_BEATS",
    "TransformationBlueprint",
    "NarrationScript",
    "RATE_KOREAN_SYLLABLES_PER_SEC",
    "SceneWorld",
    "WORLD_KEYS",
    "Scene",
    "VIDEO_PROMPT_KEYS",
    "SceneTTS",
    "TTS_SETTINGS_KEYS",
    "SceneVideo",
    "VIDEO_SETTINGS_KEYS",
    "VIDEO_STATUS_CHOICES",
    "VideoRender",
    "RENDER_STATUS_CHOICES",
    "VideoJob",
    "JOB_STATUS_CHOICES",
    "STAGES",
    "STAGE_KEYS",
    "STAGE_LABELS",
    "STAGE_PROGRESS",
    "TERMINAL_STATUSES",
    "PromptTemplate",
    "PROMPT_VARIABLES",
    "render_template_template",
    "template_variables",
    "SystemSetting",
    "get_setting",
    "set_setting",
    "AdminLog",
    "LOG_LEVELS",
    "log_admin_event",
    "Language",
    "LANGUAGE_CODES",
    "SUPPORTED_LANGUAGES",
    "DEFAULT_LANGUAGE",
    "ProjectLocale",
    "LOCALE_STATUS_CHOICES",
    "LOCALE_TERMINAL_STATUSES",
    "SceneLocale",
    "LocaleTTS",
    "LocaleVideo",
    "LOCALE_VIDEO_STATUS_CHOICES",
    "LocaleRender",
    "LOCALE_RENDER_STATUS_CHOICES",
]
