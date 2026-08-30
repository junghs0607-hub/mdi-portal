"""Pipeline service: Project → Genre → Story Blueprint → Transformation → Script.

The pipeline builds the narrative assets for a video project:

    1. Story Blueprint        — 7 beats: hook/question/problem/twist/transformation/reveal/conclusion
    2. Transformation Blueprint — the transformation turn (from_state → to_state, turning point, visual turn)
    3. Narration Script       — natural, TTS-ready narration sized to the video length

Each stage first tries the default AI provider via the adapter registry; if no
provider/API key is configured (or the call fails), it falls back to a
deterministic "template" generator so the platform is always usable. The
``provider``/``model`` fields record what actually produced the output.
"""
from __future__ import annotations

import json
import re
import unicodedata

from ..ai import AIAdapterError, AIChatMessage, get_adapter
from ..extensions import db
from ..models import (
    AIModel,
    AIProvider,
    Genre,
    NarrationScript,
    RATE_KOREAN_SYLLABLES_PER_SEC,
    STORY_BEATS,
    Scene,
    SceneWorld,
    StoryBlueprint,
    TransformationBlueprint,
    VIDEO_PROMPT_KEYS,
    VideoProject,
    WORLD_KEYS,
)

# Labels for each beat (used by template generator + UI).
BEAT_LABELS = {
    "hook": "후크",
    "question": "질문",
    "problem": "문제",
    "twist": "반전",
    "transformation": "변환",
    "reveal": "폭로",
    "conclusion": "결론",
}


# --- Genre resolution ------------------------------------------------------
def resolve_genre(project: VideoProject) -> Genre | None:
    """Look up the project's genre by name; None if not seeded."""
    if not project.genre:
        return None
    return db.session.query(Genre).filter_by(name=project.genre).first()


def genre_settings(project: VideoProject) -> dict:
    g = resolve_genre(project)
    if g is None:
        return {"story": "", "visual": "", "camera": "", "transformation": "",
                "narration": "", "prompt": ""}
    return g.settings_dict()


# --- Default provider resolution ------------------------------------------
def default_provider() -> AIProvider | None:
    p = db.session.query(AIProvider).filter_by(is_default=True).first()
    if p is None:
        p = db.session.query(AIProvider).filter_by(is_active=True).first()
    if p is not None and not p.is_active:
        return None
    return p


def _adapter_for(provider: AIProvider) -> tuple:
    """Return (adapter, model_name) or (None, '')."""
    if provider is None or not provider.api_key:
        return None, ""
    model = provider.default_model
    model_name = model.name if model else ""
    adapter = get_adapter(
        provider.key,
        api_key=provider.api_key,
        base_url=provider.base_url,
        default_model=model_name,
    )
    return adapter, model_name


# --- AI helper: JSON output ------------------------------------------------
def _ai_json(system: str, user: str, provider: AIProvider) -> dict | None:
    adapter, model_name = _adapter_for(provider)
    if adapter is None:
        return None
    try:
        resp = adapter.generate(
            [
                AIChatMessage(role="system", content=system),
                AIChatMessage(role="user", content=user),
            ],
            model=model_name,
            temperature=0.8,
            max_tokens=1024,
        )
    except AIAdapterError:
        return None
    return _extract_json(resp.text)


def _ai_text(system: str, user: str, provider: AIProvider) -> str | None:
    adapter, model_name = _adapter_for(provider)
    if adapter is None:
        return None
    try:
        resp = adapter.generate(
            [
                AIChatMessage(role="system", content=system),
                AIChatMessage(role="user", content=user),
            ],
            model=model_name,
            temperature=0.8,
            max_tokens=1024,
        )
    except AIAdapterError:
        return None
    return (resp.text or "").strip()


def _extract_json(text: str) -> dict | None:
    """Best-effort parse of a JSON object from an LLM response."""
    if not text:
        return None
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


# --- Story Blueprint -------------------------------------------------------
def _story_template(project: VideoProject, settings: dict) -> dict:
    topic = project.topic
    style = project.story_style or "몰입형 내레이션"
    g_story = settings.get("story") or ""
    return {
        "hook": f"여러분, 잠시 눈을 감아보세요. 지금부터 {topic} 이야기가 시작됩니다.",
        "question": f"그런데, {topic}에 대해 우리는 정말 제대로 알고 있을까요?",
        "problem": f"{topic}을 둘러싼 상식이 흔들리는 순간, 이야기는 전혀 다른 방향으로 향합니다.",
        "twist": f"그런데 잠깐 — {g_story}라는 시선으로 보면 {topic}은 완전히 뒤집힙니다.",
        "transformation": f"{topic}을 보는 시선이 달라집니다. {style}의 흐름이 그 변화를 이끕니다.",
        "reveal": f"핵심은 {topic}에 담긴 하나의 원리였습니다.",
        "conclusion": f"이제 {topic}은 단순한 정보가 아니라, 생각을 바꾸는 문이 됩니다.",
    }


def generate_story_blueprint(project: VideoProject) -> StoryBlueprint:
    settings = genre_settings(project)
    provider = default_provider()

    beats = None
    provider_name = "template"
    model_name = ""
    if provider is not None:
        system = (
            "당신은 AI 영상 제작을 위한 스토리 아키텍트입니다. "
            "주어진 입력으로 7개의 스토리 비트를 한국어로 작성하세요. "
            "다음 키를 가진 JSON 객체만 출력하세요: hook, question, problem, twist, "
            "transformation, reveal, conclusion. 설명 없이 JSON만 반환하세요."
        )
        user = (
            f"장르: {project.genre}\n주제: {project.topic}\n"
            f"스토리 스타일: {project.story_style}\n영상 길이: {project.duration_seconds}초\n"
            f"장르 설정(story): {settings.get('story')}\n"
            f"장르 설정(narration): {settings.get('narration')}\n"
            f"장르 설정(prompt): {settings.get('prompt')}"
        )
        result = _ai_json(system, user, provider)
        if result:
            beats = {b: (result.get(b) or "").strip() for b in STORY_BEATS}
            if any(beats.values()):
                provider_name = provider.key
                model_name = provider.default_model.name if provider.default_model else ""

    if beats is None:
        beats = _story_template(project, settings)

    story = project.story_blueprint
    if story is None:
        story = StoryBlueprint(project=project)
        db.session.add(story)
    for beat, value in beats.items():
        setattr(story, beat, value)
    story.provider = provider_name
    story.model = model_name
    db.session.commit()
    return story


# --- Transformation Blueprint ----------------------------------------------
def _transformation_template(project: VideoProject, story: StoryBlueprint) -> dict:
    settings = genre_settings(project)
    g_turn = settings.get("transformation") or "시각적 전환"
    return {
        "content": (
            f"변환의 순간, 문제 상태에서 출발한 이야기는 반전을 지나 변화로 완성됩니다. "
            f"이 전환점에서 {project.video_style} 스타일의 화면 전환과 내레이션이 교차하며 "
            f"시선을 뒤집고, 폭로로 이어집니다."
        ),
        "from_state": story.problem,
        "to_state": story.transformation,
        "turning_point": story.twist,
        "visual_turn": f"{project.video_style} 씬으로 {story.reveal}을 비추며 {g_turn}을 연출",
    }


def generate_transformation_blueprint(project: VideoProject) -> TransformationBlueprint:
    story = project.story_blueprint
    if story is None:
        story = generate_story_blueprint(project)

    settings = genre_settings(project)
    provider = default_provider()

    data = None
    provider_name = "template"
    model_name = ""
    if provider is not None:
        system = (
            "당신은 영상 변환(Turning Point) 설계자입니다. Story Blueprint를 바탕으로 "
            "'변환' 비트가 어떻게 펼쳐지는지 설명하세요. 다음 키를 가진 JSON 객체만 출력하세요: "
            "content, from_state, to_state, turning_point, visual_turn. JSON만 반환하세요."
        )
        user = (
            f"Story Blueprint: {json.dumps(story.beats_dict(), ensure_ascii=False)}\n"
            f"영상 스타일: {project.video_style}\n"
            f"변환 설정: {settings.get('transformation')}"
        )
        result = _ai_json(system, user, provider)
        if result and (result.get("content") or "").strip():
            data = {
                "content": (result.get("content") or "").strip(),
                "from_state": (result.get("from_state") or "").strip(),
                "to_state": (result.get("to_state") or "").strip(),
                "turning_point": (result.get("turning_point") or "").strip(),
                "visual_turn": (result.get("visual_turn") or "").strip(),
            }
            provider_name = provider.key
            model_name = provider.default_model.name if provider.default_model else ""

    if data is None:
        data = _transformation_template(project, story)

    tb = project.transformation_blueprint
    if tb is None:
        tb = TransformationBlueprint(project=project)
        db.session.add(tb)
    for key, value in data.items():
        setattr(tb, key, value)
    tb.provider = provider_name
    tb.model = model_name
    db.session.commit()
    return tb


# --- Narration Script ------------------------------------------------------
def count_syllables(text: str) -> int:
    """Approximate syllable count (Hangul syllables count 1 each)."""
    total = 0
    for ch in text:
        code = ord(ch)
        if 0xAC00 <= code <= 0xD7A3:  # Hangul syllable
            total += 1
        elif not ch.isspace():
            total += 1
    return total


def _target_syllables(duration_seconds: int) -> int:
    return max(1, int(duration_seconds * RATE_KOREAN_SYLLABLES_PER_SEC))


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?…])\s+", text.strip())
    return [p for p in parts if p.strip()]


def _clip_to_target(text: str, target: int) -> str:
    """Keep whole sentences until adding the next would exceed the target."""
    sentences = _split_sentences(text)
    if not sentences:
        return text
    result = []
    used = 0
    for s in sentences:
        n = count_syllables(s)
        if result and used + n > target:
            break
        result.append(s)
        used += n
    output = " ".join(result).strip()
    return output if output else text


def _script_template(project: VideoProject, story: StoryBlueprint) -> str:
    beats = story.beats_dict()
    segments = [
        "hook",
        "question",
        "problem",
        "twist",
        "transformation",
        "reveal",
        "conclusion",
    ]
    lines = []
    for key in segments:
        text = (beats.get(key) or "").strip()
        if text:
            lines.append(text)
    return " ".join(lines)


def generate_narration_script(project: VideoProject) -> NarrationScript:
    story = project.story_blueprint
    if story is None:
        story = generate_story_blueprint(project)
    tb = project.transformation_blueprint
    if tb is None:
        tb = generate_transformation_blueprint(project)

    provider = default_provider()
    target = _target_syllables(project.duration_seconds)

    content = None
    provider_name = "template"
    model_name = ""
    if provider is not None:
        system = (
            "당신은 TTS용 내레이션 작가입니다. 아래 Story Blueprint와 변환 설계를 바탕으로 "
            "영상 길이에 자연스럽게 맞는 한국어 나레이션 대본을 작성하세요. "
            f"목표 음절 수는 약 {target}음절입니다. 문장은 짧고 호흡이 편하게, 숫자나 기호는 "
            "읽기 쉽게 풀어 쓰세요. 설명 없이 대본 본문만 출력하세요."
        )
        user = (
            f"Story Blueprint: {json.dumps(story.beats_dict(), ensure_ascii=False)}\n"
            f"Transformation: {tb.content}\n"
            f"영상 길이: {project.duration_seconds}초 (목표 {target}음절)"
        )
        text = _ai_text(system, user, provider)
        if text:
            content = _clip_to_target(text, target)
            provider_name = provider.key
            model_name = provider.default_model.name if provider.default_model else ""

    if content is None:
        content = _clip_to_target(_script_template(project, story), target)

    estimated = count_syllables(content)
    script = project.narration_script
    if script is None:
        script = NarrationScript(project=project)
        db.session.add(script)
    script.content = content
    script.duration_seconds = project.duration_seconds
    script.target_syllables = target
    script.estimated_syllables = estimated
    script.estimated_seconds = int(round(estimated / RATE_KOREAN_SYLLABLES_PER_SEC))
    script.provider = provider_name
    script.model = model_name
    db.session.commit()
    return script


# --- Scene World -----------------------------------------------------------
def _default_world(project: VideoProject) -> dict:
    """Build the shared consistency settings for all scenes."""
    settings = genre_settings(project)
    topic = project.topic
    return {
        "character": f"{topic} 이야기의 주인공",
        "location": f"{project.genre} 무대",
        "object": topic,
        "material": f"{project.video_style} 소재",
        "color": "조화로운 톤",
        "lighting": settings.get("camera") or "부드러운 키 라이트",
        "camera": settings.get("camera") or "시네마틱",
        "visual_style": settings.get("visual") or project.video_style or "시네마틱",
    }


def _world_dict(project: VideoProject) -> dict:
    """Return the persistent SceneWorld dict, creating it if absent."""
    world = project.scene_world
    if world is None:
        data = _default_world(project)
        world = SceneWorld(project=project)
        for key, value in data.items():
            setattr(world, key, value)
        db.session.add(world)
        db.session.commit()
    return world.world_dict()


def update_scene_world(project: VideoProject, data: dict) -> SceneWorld:
    """Apply an update to the shared world (only provided keys are changed)."""
    world = project.scene_world
    if world is None:
        data0 = _default_world(project)
        world = SceneWorld(project=project)
        for key, value in data0.items():
            setattr(world, key, value)
        db.session.add(world)
    for key in WORLD_KEYS:
        if key in data:
            setattr(world, key, str(data.get(key) or ""))
    db.session.commit()
    return world


# --- Scene generation ------------------------------------------------------
def _scene_count(duration_seconds: int) -> int:
    """Number of scenes based on target duration."""
    if duration_seconds <= 30:
        return 3
    if duration_seconds <= 60:
        return 4
    if duration_seconds <= 90:
        return 5
    return 6


def _split_beats_evenly(items: list, n: int) -> list[list]:
    """Split a list into at most ``n`` consecutive buckets as evenly as possible."""
    if not items:
        return [[] for _ in range(n)]
    if n >= len(items):
        return [[it] for it in items] + [[] for _ in range(n - len(items))]
    k, extra = divmod(len(items), n)
    result = []
    idx = 0
    for s in range(n):
        size = k + (1 if s < extra else 0)
        result.append(items[idx : idx + size])
        idx += size
    return result


def _purpose_for(beats: list[str]) -> str:
    labels = [BEAT_LABELS.get(b, b) for b in beats]
    return " / ".join(labels) if labels else "씬"


def _scene_prompt(project: VideoProject, world: dict, purpose: str, narration: str, beat_text: str) -> dict:
    """Compose the ten-component video prompt for a scene.

    ``camera`` carries the aspect ratio (e.g. 9:16 vertical) so the text-to-video
    model renders the correct framing.
    """
    ratio = project.aspect_ratio or "9:16"
    return {
        "subject": world["character"],
        "environment": f"{world['location']} · {world['object']}",
        "action": narration or beat_text or purpose,
        "transformation": world["visual_style"],
        "motion": "부드러운 카메라 무빙",
        "camera": f"{world['camera']} ({ratio})",
        "lighting": world["lighting"],
        "material": world["material"],
        "final_state": project.topic,
        "consistency": ("; ".join(
            f"{k}={world[k]}" for k in (
                "character", "location", "object", "material", "color",
                "lighting", "camera", "visual_style",
            )
        )),
    }


def _scene_template(
    project: VideoProject, story: StoryBlueprint, world: dict, beats: list[str], duration: int, index: int
) -> dict:
    beat_texts = [(b, (story.beats_dict().get(b) or "")) for b in beats]
    narration = " ".join(t for _, t in beat_texts if t).strip()
    purpose = _purpose_for(beats)
    primary_beat = beats[0] if beats else "hook"
    beat_text = (story.beats_dict().get(primary_beat) or "")

    visual = f"{world['visual_style']} 스타일로 {project.topic}을 담은 씬."
    if beat_text:
        visual = f"{world['visual_style']} 상에 '{beat_text[:60]}'를 시각화한 씬."
    transformation = (
        f"이 씬에서 {story.transformation} 방향의 전환이 일어나도록 "
        f"{world['camera']} 무빙과 {world['lighting']} 조명 변화를 준다."
    )

    prompt = _scene_prompt(project, world, purpose, narration, beat_text)
    return {
        "purpose": purpose,
        "narration": narration,
        "visual": visual,
        "transformation": transformation,
        "video_prompt": prompt,
    }


def generate_scenes(project: VideoProject) -> list[Scene]:
    """Generate scenes from blueprint + script. Replaces existing scenes."""
    story = project.story_blueprint
    if story is None:
        story = generate_story_blueprint(project)
    if project.transformation_blueprint is None:
        generate_transformation_blueprint(project)
    if project.narration_script is None:
        generate_narration_script(project)

    world = _world_dict(project)

    n = _scene_count(project.duration_seconds)
    # Bucket the 7 story beats into scenes (carry beats that don't fit).
    beat_order = [b for b in STORY_BEATS]
    buckets = _split_beats_evenly(beat_order, n)

    # Clear any previous scenes then rebuild.
    for s in list(project.scenes):
        db.session.delete(s)
    db.session.flush()

    base = max(1, project.duration_seconds // n)
    scenes = []
    for index, bucket in enumerate(buckets, start=1):
        # Last scene absorbs any remaining duration.
        duration = base if index < n else max(1, project.duration_seconds - base * (n - 1))
        data = _scene_template(project, story, world, bucket, duration, index)
        scene = Scene(
            project=project,
            scene_number=index,
            duration_seconds=duration,
            provider="template",
            model="",
            **data,
        )
        db.session.add(scene)
        scenes.append(scene)

    # Attach aspect_ratio to the prompt's camera consistency for the model.
    db.session.commit()
    return scenes


def scenes_payload(project: VideoProject) -> dict:
    """Return the scenes + shared world for the API."""
    return {
        "project": project.to_dict(),
        "world": project.scene_world.to_dict() if project.scene_world else None,
        "scenes": [s.to_dict() for s in project.scenes],
    }


# --- Full pipeline ---------------------------------------------------------
def run_pipeline(project: VideoProject) -> dict:
    """Run all pipeline stages and return the assembled result."""
    story = generate_story_blueprint(project)
    transformation = generate_transformation_blueprint(project)
    script = generate_narration_script(project)
    scenes = generate_scenes(project)
    return {
        "project": project.to_dict(),
        "story_blueprint": story.to_dict(),
        "transformation_blueprint": transformation.to_dict(),
        "narration_script": script.to_dict(),
        "world": project.scene_world.to_dict() if project.scene_world else None,
        "scenes": [s.to_dict() for s in scenes],
    }
