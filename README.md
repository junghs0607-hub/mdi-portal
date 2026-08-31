# AI Video Platform

AI 기반 영상 생성·편집·관리 플랫폼. **Flask + PostgreSQL** 스택이며, 단계별로
개발됩니다. 현재 구현 범위는 **STEP 12 — 다국어 + 최종 통합**까지입니다.

> 기존 저장소의 Java MDI Portal 코드는 그대로 두고, 이 Flask 프로젝트는
> 별도 `ai-video/` 디렉터리에 구성했습니다.

---

## STEP 1 범위

- 프로젝트 구조 (application factory + blueprint)
- Frontend: 기본 대시보드 UI (Vanilla JS + CSS)
- Backend: Flask + SQLAlchemy
- DB 연결: PostgreSQL (env 기반 설정)
- 환경변수: `.env` (python-dotenv)
- Health Check: `GET /api/health`가 DB 연결까지 확인
- Shell 스크립트: 다른 서버 배포용

## STEP 2 범위 (완료)

- `users` / `roles` 모델 (Role: `USER`, `ADMIN`)
- 회원가입 / 로그인 / 로그아웃 / 프로필 / 비밀번호 변경
- 비밀번호 **scrypt 해싱** (Werkzeug)
- 인증: **JWT** (access + refresh, logout 시 블록리스트로 폐기)
- 인가: `roles_required()` 데코레이터, JWT `role` Claim 기반
- 관리자 API (`/api/admin/*`) — `ADMIN`만 접근, `USER`는 `403`
- 최초 부팅 시 기본 `USER`/`ADMIN` Role 및 관리자 계정 자동 시드

## STEP 3 범위 (완료)

- `video_projects` 테이블 + 모델
- 입력 필드: 장르(genre) · 주제(topic) · 길이(30/60/90/120초) · 스토리 스타일 · 영상 스타일
- CRUD: 생성 / 조회 / 목록(페이지네이션) / 수정 / 삭제
- **소유권 분리**: 사용자는 자신의 프로젝트만 접근 (타인 프로젝트는 `404`)
- 프론트: 회원가입/로그인 페이지 + 프로젝트 CRUD SPA (`/login`, `/register`, `/projects`)

## STEP 4 범위 (완료)

- **Genre (DB)**: 6가지 설정(`story/visual/camera/transformation/narration/prompt`) 저장
- 기본 장르 16종 시드: 건축·공간최적화·요리·과학·IT·역사·미스터리·여행·자동차·자연·라이프스타일·경제·건강·리뷰·교육·기타
- **AI Provider/Model (DB)**: `ai_providers`, `ai_models` (+ 기본 provider/model 시드)
- **Adapter 구조**: `app/ai/` — OpenAI / Google / Anthropic / Custom, `get_adapter()` 레지스트리
- 관리자 권한으로 Provider 설정/API Key/연결 테스트
- **API Key 입력은 `type="text"`** (일반 텍스트 입력), `type="password"` 절대 사용 안 함
- 프론트: `/settings` 관리 페이지 (장르 탭 + AI 설정 탭)

## STEP 5 범위 (완료)

- **파이프라인**: Project → Genre → Story Blueprint → Transformation Blueprint → Narration Script
- **Story Blueprint**: 7개 비트(`hook/question/problem/twist/transformation/reveal/conclusion`)
- **Transformation Blueprint**: 변환 전개(내용 + from_state/to_state/turning_point/visual_turn)
- **Narration Script**: 영상 길이에 맞는 자연스러운 한국어 TTS 대본 (음절 수 버짓 기반)
- AI Provider(STEP 4 Adapter) 기반 생성 + API 키/공급자 미설정 시 템플릿 폴백
- 소유권 분리 유지 (본인 프로젝트만 파이프라인 실행/조회)
- 프론트: 프로젝트에 "스크립트" 버튼 → Story/Transformation/Script 뷰 + 대본 복사

## STEP 6 범위 (완료)

- **Scene 생성**: Blueprint + Script 기반으로 Scene을 생성
- Scene 필드: `scene_number` / `duration` / `purpose` / `narration` / `visual` / `transformation` / `video_prompt`
- **Video Prompt** (10 컴포넌트): `subject` / `environment` / `action` / `transformation` / `motion` / `camera` / `lighting` / `material` / `final_state` / `consistency`
- **전 Scene 공통 설정(Scene World)**: `character` / `location` / `object` / `material` / `color` / `lighting` / `camera` / `visual_style` — 모든 Scene에 동일 적용
- **화면 비율**: 기본 `9:16`, 다른 비율(`16:9`/`1:1`/`4:5`/`5:4`/`4:3`/`3:4`/`21:9`)도 설정 가능
- 소유권 분리 유지
- 프론트: 프로젝트에 "Scene" 버튼 → 공통 설정 편집 + Scene/Video Prompt 카드

## STEP 7 범위 (완료)

- **TTS Provider Adapter**: `app/tts/` — Adapter 인터페이스 + 레지스트리
  - Local(오프라인 폴백 WAV) / OpenAI / Google / Custom(OpenAI 호환) adapter
- **설정 6종**: `provider` / `model` / `voice` / `language` / `speed` / `pitch`
  - 프로젝트 레벨 기본값 + 요청별 오버라이드, `speed`/`pitch`는 0.25~3.0 클램프
- **Scene별 TTS 생성**: 각 Scene의 내레이션을 합성해 `SceneTTS`(scene 1:1)에 저장
- **실제 오디오 길이 저장**: 생성된 오디오의 **측정된 재생 길이**를 `duration_seconds`에 저장
  - Local은 실 WAV 헤더 기준, OpenAI/Google/Custom은 파싱 기준(`app/tts/audio.py`)
- 오디오 서빙: `GET /api/projects/<id>/scenes/<sid>/audio` (`audio/wav` / `audio/mpeg`)
- 소유권 분리 유지 (본인 프로젝트만 TTS 생성/조회/오디오 접근, 타인은 `404`)
- 프론트: 프로젝트에 "Scene" 버튼 → TTS 설정(6종) 카드 + Scene별 오디오 플레이어

## STEP 8 범위 (완료)

- **Video Provider Adapter**: `app/video/` — Adapter 인터페이스 + 레지스트리
  - Local(오프라인 APNG 렌더 폴백) / OpenAI / Google / Custom(OpenAI 호환) adapter
- **설정 7종**: `provider` / `model` / `api_url` / `api_key` / `resolution` / `fps` / `aspect_ratio`
  - 프로젝트 레벨 기본값 + 요청별 오버라이드, `fps`는 1~60 클램프, `resolution`은 `WxH` 정규화
- **Scene Prompt → AI Video**: 각 Scene의 구조화된 `video_prompt`(10 컴포넌트)를 프롬프트로 합성
- **저장 + DB 연결**: 생성된 클립을 `SceneVideo`(scene 1:1)에 저장
  - 실제 측정/지정 길이는 `duration_seconds`에 저장 (`VideoClip` 결과 기준)
- 파일 서빙: `GET /api/projects/<id>/scenes/<sid>/file` (`image/apng` / `video/mp4` 등)
- 소유권 분리 유지 (본인 프로젝트만 비디오 생성/조회/다운로드, 타인은 `404`)
- 프론트: 프로젝트에 "Scene" 버튼 → Video 설정(7종) 카드 + Scene별 비디오 미리보기

## STEP 9 범위 (완료)

- **자동 합성**: 각 Scene의 생성된 비디오 클립 + TTS 오디오 + 자막(Typewriter Subtitle)을
  **Remotion**(React/Node)으로 합성해 **Final MP4**를 생성
- **Scene ↔ 오디오 자동 동기화**: Scene 표시 길이를 **TTS 실제 오디오 길이**로 자동 조정
  (리드인 0.35s + 리드아웃 0.25s 여백, `display = max(duration, audio + lead)`), 수동 시간 입력 불필요
- **자막 자동 타이밍**: 문장 단위로 분리(`split_caption_chunks`, 기본 28자) 후 오디오 타이밍에 맞춰
  `from`/`durationInFrames` 계산, `timing_summary`로 전체 타임라인 요약 제공
- **타임라인 매니페스트**: `{fps, width, height, aspect_ratio, durationInFrames, durationSeconds, scenes[]}` — 각 Scene은
  `from` / `durationInFrames` / `durationSeconds` / `videoUrl` / `audioUrl` / `captions[]` 포함
- **프로젝트 설정 반영**: `fps` / `resolution` / `aspect_ratio`가 최종 프레임에 반영
  (기본 해상도 `1920x1080`이라도 `9:16`이면 `1080x1920`으로 자동 방향 보정)
- **`VideoRender` 모델**: 프로젝트 1:1 — `manifest_json`, `status`, `fps/width/height/duration`,
  `output_bytes`, `error` 저장
- **렌더 오케스트레이션** (`app/services/render.py`): 매니페스트 실체화 → `remotion/public/renders/<run_id>/`에
  Scene 클립/오디오 복사 → `npx remotion render` → 결과 MP4를 `output_bytes`에 저장
- **멱등 폴백**: Node/`node_modules/remotion` 부재 시 `failed` 상태 + 사유 저장, 크래시 없음
- **셸 스크립트**: `scripts/setup_remotion.sh` (Node/deps/browser 설치 + typecheck), `scripts/render_video.sh <project_id>` (CLI 렌더)
- 소유권 분리 유지 (본인 프로젝트만 합성/렌더/최종 MP4 접근, 타인은 `404`)
- 프론트: 프로젝트에 "Scene" 버튼 → "Remotion 최종 합성" 카드 (타임라인 생성 / MP4 렌더 / 최종 MP4 재생·다운로드)

## STEP 10 범위 (완료)

- **비동기 Job 시스템**: 전체 파이프라인을 하나의 Job으로 비동기 실행
  `QUEUED → ANALYZING → SCRIPT → PROMPT → TTS → VIDEO → RENDERING → COMPLETED`
  (터미널: `FAILED` / `CANCELLED`)
- **`VideoJob` 모델**: 프로젝트 1:N — `status` / `stage` / `stage_label` / `progress`(0–100) /
  `detail` / `error` / `result` / `attempt` / `cancel_requested` / `started_at` / `finished_at`
- **단계 매핑**:
  - `ANALYZING` 장르/입력 분석 → `SCRIPT` Story/Transformation/Narration →
    `PROMPT` Scene/Vid Prompt → `TTS` Scene별 음성 → `VIDEO` Scene별 AI 비디오 →
    `RENDERING` 타임라인 + Remotion MP4
- **진행률**: 단계별 누적 퍼센트 밴드 + Scene 순회 시 per-scene 업데이트
- **취소**: `cancel_requested` 플래그로 **협조적 취소** — 단계 경계 및 Scene 순회마다 체크,
  미실행 `QUEUED` Job은 즉시 `CANCELLED`
- **재시도**: 터미널(`FAILED`/`CANCELLED`) Job만 재시도 — 상태 리셋 + `attempt` 증가 후 재실행
- **오류 처리**: Scene별 오류는 해당 Scene 행에 기록(비치명), 예기치 않은 예외/렌더 실패는
  `FAILED` + 사유/스택 기록
- **worker**: `ThreadPoolExecutor` 기반 백그라운드 실행, `JOBS_BLOCKING=1`(또는 테스트) 시
  동기 실행으로 결정적으로 동작
- **프론트**: "전체 파이프라인(비동기 Job)" 카드 — 실행/취소/재시도 버튼, 진행 바, 단계 배지, 1초 폴링
- 소유권 분리 유지 (본인 프로젝트만 Job 생성/조회/취소/재시도, 타인은 `404`)

---

## STEP 11 범위 (완료) — 관리자(ADMIN) 대시보드

- **ADMIN 전용 대시보드** (`/admin`, `/api/admin/*`): 서버 측 `roles_required("ADMIN")` 인가 —
  일반 `USER`는 `403`
- **10개 패널**:
  - **사용자**: 전체 사용자 조회 / 역할(USER·ADMIN) 전환 / 활성·비활성
  - **장르**: 장르 목록 + 추가/편집/삭제 (6개 AI 설정 포함)
  - **AI Providers**: Provider 카드 — API Key / Base URL / 활성·기본 토글, 연결 테스트
  - **AI Models**: 모델 목록 + 추가/활성/기본/삭제
  - **프롬프트 템플릿**: 템플릿 CRUD + **변수 치환 미리보기**
  - **TTS**: 지원 어댑터 조회 + 기본 TTS 설정 6종(Provider/Model/Voice/Language/Speed/Pitch)
  - **비디오 Providers**: 어댑터 키별 API Key/Base URL + 기본 Video 설정 7종
  - **Jobs**: 전체 사용자 Job 목록(상태 필터), 관리자 취소/재시도
  - **로그**: 시스템 로그 목록(레벨 필터) + 수동 기록
  - **시스템 설정**: key/value(JSON) 스토리지 CRUD
- **프롬프트 템플릿 변수** (지원 목록): `{{genre}}`, `{{topic}}`, `{{style}}`, `{{duration}}`,
  `{{language}}`, `{{blueprint}}`, `{{scene}}`, `{{consistencyLock}}`
  - 치환은 **화이트리스트 기반** — `str.format`/attribute 접근은 절대 평가하지 않음
- **`PromptTemplate` / `SystemSetting` / `AdminLog` 모델** (STEP 11 신규)
- **감사 로그**: 관리자 CRUD + Job 실행/취소/재시도 시 `AdminLog`에 행위자 기록
- 프론트는 `admin.js` + `admin.css` — 비관리자는 패널 자체를 숨기고 안내 문구 표시
- STEP 1–10 기능 전부 유지 (기존 페이지·API·Job 엔진 변경 없음)

---

## STEP 12 범위 (완료) — 다국어 + 최종 통합

- **언어 DB** (`languages`): 기본 지원 7개 — 한국어 / English / 日本語 / 中文 / Español /
  Français / Deutsch (코드 `ko` `en` `ja` `zh` `es` `fr` `de`, BCP-47 locale + 언어별 TTS 기본값)
- **프로젝트별 언어 버전** (`project_locales`): 프로젝트 × 언어마다 독립 파이프라인 상태 머신
  `QUEUED → TRANSLATING → TRANSLATED → SCRIPT → TTS → SUBTITLE → RENDERING → COMPLETED`
  (터미널 `FAILED` / `CANCELLED`)
- **로커스 파이프라인**:
  ```
  Master Story → Translation/Localization → Language Script → Language TTS
  → Language Subtitle → Remotion → Language MP4
  ```
- **번역/현지화**: 기본 AI Provider로 번역(연결 시), 아니면 결정적 폴백(`[English] …` 형태)
- **Scene Video 재사용**: `reuse_video=True`(기본)이면 마스터 Scene 비디오를 그대로 사용,
  `reuse_video=False`/영상 재생성 시 언어별 `LocaleVideo`를 생성
- **언어별 독립 재시도**: 각 로케일은 `attempt` 증가로 독립 재시도 가능 (취소/재시도/영상 재생성)
- **언어 자막(SRT)**: `<locale>/subtitle`로 제공, Scene별 TTS 실제 시간 기반 타이밍
- **언어 MP4**: `<locale>/final`로 제공 (Remotion이 준비된 서버에서 렌더)
- **모델**: `Language`, `ProjectLocale`, `SceneLocale`, `LocaleTTS`, `LocaleVideo`, `LocaleRender`
- **프론트**: 프로젝트 상세의 "다국어 버전" 패널 — 언어 생성/실행/취소/재시도/영상 재생성 + MP4/자막 링크,
  2초 폴링
- 소유권 분리 유지 (본인 프로젝트만 로케일 생성/조회/취소/재시도, 타인은 `404`)

---

## 설치 가이드 (플랫폼별)

| 플랫폼 | 가이드 | 설치 명령 |
| ------ | ------ | --------- |
| **Linux / macOS** | (아래 shell 스크립트) | `bash scripts/setup.sh` |
| **Windows** | [`INSTALL_WINDOWS.md`](INSTALL_WINDOWS.md) | `powershell -ExecutionPolicy Bypass -File scripts\install_windows.ps1` |
| **Termux (Android)** | [`INSTALL_TERMUX.md`](INSTALL_TERMUX.md) | `bash scripts/install_termux.sh` |

**데이터베이스 선택** — PostgreSQL(기본) 또는 **SQLite(서버 불필요)**:

| 플랫폼 | SQLite 설치 |
| ------ | ----------- |
| Linux / macOS | `USE_SQLITE=1 bash scripts/setup.sh` |
| Windows | `powershell -ExecutionPolicy Bypass -File scripts\install_windows.ps1 -UseSQLite` |
| Termux (권장) | `USE_SQLITE=1 bash scripts/install_termux.sh` |

SQLite 모드는 단일 파일 DB(`instance/aivideo.db`, 첫 부팅 시 자동 생성)를
사용해 PostgreSQL 설치/초기화 단계를 생략합니다 — 로컬 개발·체험에 적합하고,
동시 작업이 많은 팀/운영 환경에는 PostgreSQL을 권장합니다.
`DATABASE_URL`(`sqlite:///...`) 또는 `SQLITE_PATH`로 수동 설정도 가능합니다.

> **Windows/Termux 공통 한계**: 최종 MP4 합성용 **Remotion**은 공식 지원
> 플랫폼(Windows/macOS/Linux)의 헤드리스 Chrome을 요구합니다. **Termux(Android)
> 에서는 최종 MP4 렌더링이 대개 불가**하며, Windows에서는
> `install_windows.ps1 -InstallRemotion`(Node.js 18+)으로 활성화할 수 있습니다.
> 회원가입/프로젝트/스토리·스크립트/TTS/Scene별 AI 비디오 기능은 모든 플랫폼에서
> 동일하게 동작합니다.

## 기술 스택

| 영역       | 기술                                     |
| ---------- | ---------------------------------------- |
| 언어       | Python 3.11+                             |
| 웹 프레임워크 | Flask 3.x                          |
| ORM        | Flask-SQLAlchemy 3.x                     |
| DB         | PostgreSQL 16+ (or SQLite — server-less, `USE_SQLITE=1`) |
| 인증       | Flask-JWT-Extended (JWT) + scrypt        |
| AI 통신    | requests (OpenAI/Google/Anthropic/Custom) |
| WSGI 서버  | Gunicorn (production)                    |
| 환경설정   | python-dotenv                            |

---

## 디렉터리 구조

```
ai-video/
├── app/
│   ├── __init__.py              # create_app factory (+ JWT, seed)
│   ├── config.py                # env 기반 설정
│   ├── extensions.py            # db, jwt
│   ├── auth/
│   │   ├── decorators.py        # roles_required 인가 데코레이터
│   │   └── services.py          # current_user 헬퍼
│   ├── ai/                      # AI Provider Adapter 구조
│   │   ├── base.py              # AIAdapter 인터페이스
│   │   ├── registry.py          # get_adapter() 팩토리
│   │   ├── openai_adapter.py
│   │   ├── google_adapter.py
│   │   ├── anthropic_adapter.py
│   │   └── custom_adapter.py
│   ├── blueprints/
│   │   ├── __init__.py
│   │   ├── main.py              # /, /projects, /login, /register, /settings
│   │   ├── api.py               # /api/info
│   │   ├── health.py            # /api/health
│   │   ├── auth.py              # /api/auth/* (인증)
│   │   ├── admin.py             # /api/admin/* (ADMIN 전용)
│   │   ├── projects.py          # /api/projects/* (CRUD)
│   │   ├── genres.py            # /api/genres/* (장르 + 6설정)
│   │   ├── ai_settings.py       # /api/settings/* (Provider/Model)
│   │   ├── pipeline.py          # /api/projects/<id>/pipeline|blueprint|script
│   │   ├── scenes.py            # /api/projects/<id>/scenes|world
│   │   ├── tts.py               # /api/projects/<id>/tts|scenes/<sid>/tts|audio
│   │   ├── video.py             # /api/projects/<id>/video|scenes/<sid>/video|file
│   │   ├── composition.py       # /api/projects/<id>/composition|render|final (STEP 9)
│   │   ├── jobs.py              # /api/projects/<id>/jobs (STEP 10 비동기 Job)
│   │   ├── admin_dashboard.py   # /api/admin/* (STEP 11 — 프롬프트/TTS/Video/Job/로그/설정)
│   │   ├── locale.py            # /api/projects/<id>/locales (STEP 12 다국어)
│   │   └── languages.py         # /api/languages (STEP 12 언어 목록/수정)
│   ├── services/
│   │   ├── pipeline.py          # Story→Transformation→Script→Scene 생성
│   │   ├── tts.py               # Scene별 TTS 합성 + 측정 길이 저장
│   │   ├── video.py             # Scene별 Video 합성 + 측정 길이 저장
│   │   ├── composition.py       # 타임라인 매니페스트 빌드 (Scene↔오디오 동기화, 언어 타임라인)
│   │   ├── render.py            # Remotion 렌더 오케스트레이션 (MP4 저장, 언어 렌더)
│   │   ├── jobs.py              # Job 엔진 (상태/진행률/취소/재시도/오류)
│   │   └── localize.py          # 다국어 파이프라인 (번역/스크립트/TTS/자막/렌더) (STEP 12)
│   ├── tts/                     # TTS Provider Adapter
│   │   ├── base.py              # TTSAdapter / TTSSettings / TTSAudio / TTSAdapterError
│   │   ├── registry.py          # get_tts_adapter() 팩토리
│   │   ├── audio.py             # WAV/MP3 길이 측정
│   │   ├── local_adapter.py     # 오프라인 폴백 (실 WAV)
│   │   ├── openai_adapter.py
│   │   ├── google_adapter.py
│   │   └── custom_adapter.py    # OpenAI 호환
│   ├── video/                   # Video Provider Adapter
│   │   ├── base.py              # VideoAdapter / VideoSettings / VideoClip / VideoAdapterError
│   │   ├── registry.py          # get_video_adapter() 팩토리
│   │   ├── apng.py              # APNG 인코더/리더 (stdlib zlib)
│   │   ├── local_adapter.py     # 오프라인 폴백 (animted APNG)
│   │   ├── openai_adapter.py
│   │   ├── google_adapter.py
│   │   └── custom_adapter.py    # OpenAI 호환
│   ├── models/                  # + StoryBlueprint, TransformationBlueprint, NarrationScript, SceneWorld, Scene, SceneTTS, SceneVideo, VideoRender, PromptTemplate, SystemSetting, AdminLog, Language, ProjectLocale, SceneLocale, LocaleTTS, LocaleVideo, LocaleRender
│   ├── templates/               # Jinja2 템플릿 (base, index, projects, login, register, settings, admin)
│   └── static/                  # css, js (style, projects, settings, admin.css / api, app, projects, settings, admin.js)
├── remotion/                    # Remotion(React) 합성 프로젝트
│   ├── package.json
│   ├── remotion.config.ts
│   └── src/                     # Root.tsx, FinalVideo.tsx, types.ts, index.ts
├── tests/                       # pytest (health, auth, projects, genres_ai, scenes, tts, video, composition, jobs, locale)
├── scripts/                     # 배포/운영 셸 스크립트 (setup_remotion.sh, render_video.sh)
├── run.py                       # dev 실행
├── wsgi.py                      # gunicorn 진입점
├── gunicorn.conf.py
├── requirements.txt
├── requirements-dev.txt
├── .env.example
└── README.md
```

---

## 빠른 시작 (로컬)

```bash
cd ai-video

# 1) venv + deps + .env 준비
bash scripts/setup.sh

# 2) .env 수정 (DATABASE_URL / SECRET_KEY)
cp .env.example .env      # 없으면 setup.sh가 자동 생성
# → DATABASE_URL=postgresql://user:password@host:5432/aivideo

# 3) 개발 서버 실행
bash scripts/run_dev.sh
# 접속: http://localhost:8000
```

---

## DB 준비

```bash
# PostgreSQL에 역할/DB 생성 (superuser 사용)
bash scripts/init_db.sh
```

`init_db.sh`는 `.env`의 `DB_*` 값을 읽어 role/db를 만듭니다. 이미 존재하면
건너뜁니다.

---

## 테스트

```bash
# requirements-dev.txt 설치 후:
pytest
```

`tests/conftest.py`는 별도 `DATABASE_URL`이 없으면 `pgserver`(번들 PostgreSQL)로
임시 DB를 띄워 테스트합니다. 실제 서버 DB로 테스트하려면:

```bash
DATABASE_URL=postgresql://user:pass@host:5432/db pytest
```

---

## Health Check

```bash
curl http://localhost:8000/api/health
```

응답 예시 (DB 정상):

```json
{
  "status": "ok",
  "service": "ai-video",
  "version": "0.1.0",
  "uptime_seconds": 12.34,
  "database": {
    "connected": true,
    "dialect": "postgresql",
    "error": null
  }
}
```

DB 연결에 실패하면 `status`는 `degraded`, HTTP 상태 코드는 `503`입니다.

---

## API (STEP 1 + STEP 2)

기본:

| Method | Path          | 설명                     |
| ------ | ------------- | ------------------------ |
| GET    | `/`           | 기본 대시보드 UI         |
| GET    | `/api/health` | 앱 + DB 상태 확인        |
| GET    | `/api/info`   | 서비스 메타 정보         |

인증 (`/api/auth`):

| Method | Path          | 인증 | 설명                     |
| ------ | ------------- | ---- | ------------------------ |
| POST   | `/register`   | -    | 회원가입 (role=USER)     |
| POST   | `/login`      | -    | 로그인 → access/refresh  |
| POST   | `/refresh`    | RT   | refresh 토큰으로 access 재발급 |
| POST   | `/logout`     | AT   | 로그아웃 (토큰 폐기)     |
| GET    | `/profile`    | AT   | 내 프로필 조회           |
| PUT    | `/profile`    | AT   | 내 프로필 수정           |
| PUT    | `/password`   | AT   | 비밀번호 변경            |

관리자 (`/api/admin`) — `ADMIN` 전용, `USER`는 `403`:

| Method | Path                  | 설명                     |
| ------ | --------------------- | ------------------------ |
| GET    | `/users`              | 전체 사용자 조회         |
| GET    | `/users/<id>`         | 특정 사용자 조회         |
| PUT    | `/users/<id>/role`    | 역할 변경 (USER/ADMIN)   |
| PUT    | `/users/<id>/active`  | 계정 활성/비활성         |

관리자 대시보드 확장 (`/api/admin`) — `ADMIN` 전용 (STEP 11):

| Method | Path                                  | 설명                                 |
| ------ | ------------------------------------- | ------------------------------------ |
| GET    | `/prompt-templates`                   | 템플릿 목록 + 지원 변수               |
| POST   | `/prompt-templates`                   | 템플릿 생성                           |
| GET    | `/prompt-templates/<id>`              | 템플릿 조회                           |
| PUT    | `/prompt-templates/<id>`              | 템플릿 수정                           |
| DELETE | `/prompt-templates/<id>`              | 템플릿 삭제 (기본 템플릿 제외)         |
| POST   | `/prompt-templates/render`            | `{{...}}` 변수 치환 미리보기           |
| GET    | `/tts`                                | TTS 어댑터 + 기본 설정 조회           |
| PUT    | `/tts/settings`                       | TTS 기본 설정 저장 (6종)              |
| GET    | `/video/providers`                    | Video 어댑터 + 기본 설정 조회         |
| PUT    | `/video/providers`                    | Video 설정 저장 (7종 + 어댑터별 key)  |
| GET    | `/jobs`                               | 전체 Job 목록 (`?status=`)            |
| GET    | `/jobs/<id>`                          | 특정 Job 조회 (임의 소유자)           |
| POST   | `/jobs/<id>/cancel`                   | 관리자 임의 Job 취소                  |
| POST   | `/jobs/<id>/retry`                    | 관리자 임의 Job 재시도                |
| GET    | `/logs`                               | 시스템 로그 (`?level=`, `?scope=`)    |
| POST   | `/logs`                               | 로그 수동 기록                        |
| GET    | `/system-settings`                    | 시스템 설정 목록                      |
| POST   | `/system-settings`                    | 시스템 설정 생성                      |
| GET    | `/system-settings/<key>`              | 특정 설정 조회                        |
| PUT    | `/system-settings/<key>`              | 특정 설정 수정 (JSON 값)              |
| DELETE | `/system-settings/<key>`              | 특정 설정 삭제                        |

프로젝트 (`/api/projects`) — 인증 필요, **자신의 프로젝트만 접근**:

| Method | Path           | 설명                          |
| ------ | -------------- | ----------------------------- |
| GET    | ``             | 내 프로젝트 목록 (페이지네이션) |
| POST   | ``             | 프로젝트 생성                  |
| GET    | `/projects/<id>` | 내 프로젝트 조회             |
| PUT    | `/projects/<id>` | 내 프로젝트 수정             |
| DELETE | `/projects/<id>` | 내 프로젝트 삭제             |

프로젝트 입력 필드:

| 필드             | 설명                                |
| ---------------- | ----------------------------------- |
| `genre`          | 장르 (필수)                         |
| `topic`          | 주제 (필수)                         |
| `duration_seconds` | 30 / 60 / 90 / 120 (필수)         |
| `story_style`    | 스토리 스타일 (필수)                |
| `video_style`    | 영상 스타일 (필수)                  |

> 타 사용자의 프로젝트에 접근/수정/삭제하면 `404`를 반환합니다(존재 여부 비노출).

언어 (`/api/languages`) — 인증 필요 (STEP 12):

| Method | Path               | 인증  | 설명                          |
| ------ | ------------------ | ----- | ----------------------------- |
| GET    | ``                 | AT    | 지원 언어 목록 (7개)           |
| GET    | `/languages/<code>` | AT    | 특정 언어 조회                |
| PUT    | `/languages/<code>` | ADMIN | 언어 활성/이름/TTS 기본값 수정 |

로컬라이제이션 (`/api/projects/<id>/locales`) — 인증 필요, **소유자만** (STEP 12):

| Method | Path                                      | 설명                          |
| ------ | ----------------------------------------- | ----------------------------- |
| GET    | `/locales`                                | 프로젝트의 언어 버전 목록     |
| POST   | `/locales`                                | 언어 버전 생성/실행 (`language`, `reuse_video`) |
| GET    | `/locales/<code>`                         | 언어 버전 상세 (상태/Scene/TTS/렌더) |
| POST   | `/locales/<code>/cancel`                  | 언어 로케일 취소              |
| POST   | `/locales/<code>/retry`                   | 언어 로케일 독립 재시도       |
| POST   | `/locales/<code>/video`                   | 언어별 Scene 영상 재생성 (`reuse_video=False`) |
| GET    | `/locales/<code>/subtitle`                | 언어 자막 (SRT)               |
| GET    | `/locales/<code>/final`                   | 언어 최종 MP4                 |
| GET    | `/locales/<code>/scenes/<sid>/audio`      | 언어별 Scene 오디오           |
| GET    | `/projects/<id>/languages`                | 지원 언어 + 프로젝트 활성 상태 |

파이프라인 (`/api/projects/<id>/...`) — 소유자만 접근:

| Method | Path                          | 설명                                   |
| ------ | ----------------------------- | -------------------------------------- |
| POST   | `/pipeline`                   | 전체 파이프라인 실행 (Story→Trans→Script) |
| GET    | `/pipeline`                   | 현재 파이프라인 상태 조회               |
| POST   | `/blueprint`                  | Story Blueprint 생성                    |
| GET    | `/blueprint`                  | Story Blueprint 조회                    |
| POST   | `/transformation`             | Transformation Blueprint 생성           |
| GET    | `/transformation`             | Transformation Blueprint 조회           |
| POST   | `/script`                     | Narration Script 생성                    |
| GET    | `/script`                     | Narration Script 조회                    |

Story Blueprint 비트: `hook`(후크) · `question`(질문) · `problem`(문제) · `twist`(반전) · `transformation`(변환) · `reveal`(폭로) · `conclusion`(결론)

Narration Script는 영상 길이(30/60/90/120초)에 맞춰 음절 수를 버짓으로 대본을 생성합니다(약 3.6 음절/초).

Scene (`/api/projects/<id>/...`) — 소유자만 접근:

| Method | Path           | 설명                                            |
| ------ | -------------- | ----------------------------------------------- |
| POST   | `/scenes`      | Scene 생성 (Blueprint+Script 기반)               |
| GET    | `/scenes`      | Scene 목록 + 공통 설정 조회                       |
| GET    | `/world`       | 공통 설정(Scene World) 조회                       |
| PUT    | `/world`       | 공통 설정 수정 (모든 Scene에 적용)                 |

Scene 필드: `scene_number` / `duration_seconds` / `purpose` / `narration` / `visual` / `transformation` / `video_prompt`

Video Prompt 컴포넌트: `subject` / `environment` / `action` / `transformation` / `motion` / `camera` / `lighting` / `material` / `final_state` / `consistency`

공통 설정(Scene World): `character` / `location` / `object` / `material` / `color` / `lighting` / `camera` / `visual_style`

화면 비율(`aspect_ratio`): 프로젝트 필드, 기본 `9:16`, 허용값 `["9:16","16:9","1:1","4:5","5:4","4:3","3:4","21:9"]`

TTS (`/api/projects/<id>/...`) — 소유자만 접근, 설정은 6종(`provider`/`model`/`voice`/`language`/`speed`/`pitch`):

| Method | Path                              | 설명                                            |
| ------ | --------------------------------- | ----------------------------------------------- |
| POST   | `/tts`                            | 모든 Scene에 TTS 생성 (+ 프로젝트 TTS 기본 저장) |
| GET    | `/tts`                            | TTS 상태 조회 (설정 + Scene별 결과)              |
| GET    | `/tts/settings`                   | 프로젝트 TTS 기본 설정 조회                       |
| PUT    | `/tts/settings`                   | 프로젝트 TTS 기본 설정 저장 (short/`tts_` 키 허용)|
| POST   | `/scenes/<sid>/tts`               | 단일 Scene TTS 생성                               |
| GET    | `/scenes/<sid>/tts`               | 단일 Scene TTS 조회                               |
| GET    | `/scenes/<sid>/audio`             | 저장된 오디오 서빙 (`audio/wav`/`audio/mpeg`)      |

> `speed`/`pitch`는 저장 시 `0.25`~`3.0` 범위로 클램프됩니다. 각 Scene의 TTS는
> 생성된 오디오의 **실제 재생 길이**를 `duration_seconds`(초)로 저장합니다.

Video (`/api/projects/<id>/...`) — 소유자만 접근, 설정은 7종(`provider`/`model`/`api_url`/`api_key`/`resolution`/`fps`/`aspect_ratio`):

| Method | Path                              | 설명                                            |
| ------ | --------------------------------- | ----------------------------------------------- |
| POST   | `/video`                          | 모든 Scene에 비디오 생성 (+ 프로젝트 Video 기본 저장) |
| GET    | `/video`                          | 비디오 상태 조회 (설정 + Scene별 결과)              |
| GET    | `/video/settings`                 | 프로젝트 Video 기본 설정 조회                       |
| PUT    | `/video/settings`                 | 프로젝트 Video 기본 설정 저장 (short/`video_` 키 허용) |
| POST   | `/scenes/<sid>/video`             | 단일 Scene 비디오 생성                               |
| GET    | `/scenes/<sid>/video`             | 단일 Scene 비디오 조회                               |
| GET    | `/scenes/<sid>/file`              | 저장된 클립 서빙 (`image/apng`/`video/mp4` 등)        |

> `fps`는 저장 시 `1`~`60`으로 클램프, `resolution`은 `WxH`로 정규화됩니다. 각 Scene의
> 비디오는 생성된 클립의 **실제 길이**를 `duration_seconds`(초)로 저장합니다.

Composition / Remotion (`/api/projects/<id>/...`) — 소유자만 접근:

| Method | Path                     | 설명                                                       |
| ------ | ------------------------ | ---------------------------------------------------------- |
| POST   | `/composition`           | 타임라인 매니페스트 생성 (`build_render`, 상태 `generated`) |
| GET    | `/composition`           | 현재 렌더 페이로드 조회 (매니페스트 포함)                   |
| POST   | `/render`                | Remotion 실행 → Final MP4 (완료 시 200, 실패 시 400+사유)    |
| GET    | `/final`                 | 최종 MP4 서빙 (`video/mp4`, 미렌더 시 404)                  |

> 각 Scene 표시 길이는 **TTS 실제 오디오 길이**에 자동 동기화됩니다. 최종 프레임의
> `fps`/`resolution`/`aspect_ratio`는 프로젝트 설정을 따릅니다. 렌더 실행 환경에
> Node/Remotion 브라우저가 없으면 `failed` 상태 + 사유를 저장합니다.

Job (`/api/projects/<id>/...`) — 소유자만 접근, 전체 파이프라인을 비동기 Job으로 실행:

| Method | Path                     | 설명                                        |
| ------ | ------------------------ | ------------------------------------------- |
| POST   | `/jobs`                  | Job 생성 + 실행 (202)                        |
| GET    | `/jobs`                  | 프로젝트의 Job 목록 (최신순)                 |
| GET    | `/jobs/<job_id>`         | Job 상태 조회 (진행률/단계/오류)             |
| POST   | `/jobs/<job_id>/cancel`  | 취소 (진행 중 → `cancel_requested`, `QUEUED` → 즉시 `CANCELLED`) |
| POST   | `/jobs/<job_id>/retry`   | 터미널 Job 재시도 (attempt 증가)             |

Job 상태: `QUEUED` · `ANALYZING` · `SCRIPT` · `PROMPT` · `TTS` · `VIDEO` · `RENDERING` · `COMPLETED` · `FAILED` · `CANCELLED`
> `JOBS_BLOCKING=1`(또는 테스트)이면 요청 스레드에서 동기 실행되어 결정적으로 동작합니다.

장르 (`/api/genres`):

| Method | Path            | 인증      | 설명                    |
| ------ | --------------- | --------- | ----------------------- |
| GET    | ``              | 로그인    | 장르 목록 (6개 설정 포함) |
| GET    | `/genres/<id>`  | 로그인    | 장르 단건 조회          |
| POST   | ``              | ADMIN     | 장르 생성               |
| PUT    | `/genres/<id>`  | ADMIN     | 장르 수정 (6개 설정)    |
| DELETE | `/genres/<id>`  | ADMIN     | 장르 삭제 (기본장르 불가) |

장르 설정 필드(각 장르당):

| 필드            | 설명      |
| --------------- | --------- |
| `story`         | 스토리    |
| `visual`        | 비주얼    |
| `camera`        | 카메라    |
| `transformation`| 변환      |
| `narration`     | 내레이션  |
| `prompt`        | 프롬프트  |

AI 설정 (`/api/settings`) — `ADMIN` 전용:

| Method | Path                            | 설명                    |
| ------ | ------------------------------- | ----------------------- |
| GET    | `/providers`                    | Provider 목록 (+모델)   |
| GET    | `/providers/<id>`               | Provider 단건 조회      |
| POST   | `/providers`                    | Provider 생성           |
| PUT    | `/providers/<id>`               | Provider 수정 (API Key 등) |
| DELETE | `/providers/<id>`               | Provider 삭제           |
| POST   | `/providers/<id>/test`          | 연결 테스트 (Adapter)   |
| GET    | `/models`                       | 모델 목록               |
| POST   | `/models`                       | 모델 생성               |
| PUT    | `/models/<id>`                   | 모델 수정               |
| DELETE | `/models/<id>`                   | 모델 삭제               |

> **API Key 입력**: 반드시 일반 `type="text"` input을 사용합니다. `type="password"`는 절대 사용하지 않습니다.

> `AT` = access token, `RT` = refresh token. `Authorization: Bearer <token>` 헤더 사용.

### 초기 관리자 계정

최초 부팅 시 아래 값으로 관리자 계정이 자동 생성됩니다 (`ADMIN_*` env로 변경 가능).
기본값은 `.env.example`에 있습니다: `admin@example.com` / `admin123`.

---

## 배포 (다른 서버)

```bash
# 1) 코드를 서버로 복사한 뒤
bash scripts/setup.sh
bash scripts/init_db.sh

# 2) production 배포 (gunicorn + systemd)
bash scripts/deploy.sh

systemctl status aivideo
journalctl -u aivideo -f
curl -s http://localhost:8000/api/health

# 제거
bash scripts/uninstall.sh
bash scripts/uninstall.sh --purge
```

---

## 환경변수

| 이름           | 기본값                  | 설명                        |
| -------------- | ----------------------- | --------------------------- |
| `FLASK_ENV`    | `development`           | 실행 환경                   |
| `FLASK_DEBUG`  | `1`                     | 디버그 모드                 |
| `SECRET_KEY`   | 변경 필요(≥32자)        | 시크릿 키                   |
| `APP_HOST`     | `0.0.0.0`               | 바인딩 호스트               |
| `APP_PORT`     | `8000`                  | 바인딩 포트                 |
| `DATABASE_URL` | (조합)                  | PostgreSQL 접속 URI         |
| `DB_HOST`      | `localhost`             | DB 호스트                   |
| `DB_PORT`      | `5432`                  | DB 포트                     |
| `DB_NAME`      | `aivideo`               | DB 이름                     |
| `DB_USER`      | `aivideo`               | DB 사용자                   |
| `DB_PASSWORD`  | `aivideo_password`      | DB 비밀번호                 |
| `JWT_SECRET_KEY` | `SECRET_KEY`와 동일     | JWT 서명 키 (운영 시 분리 권장) |
| `JWT_ACCESS_EXPIRES_MINUTES` | `30` | access 토큰 만료(분)  |
| `JWT_REFRESH_EXPIRES_DAYS` | `7`  | refresh 토큰 만료(일)  |
| `ADMIN_EMAIL`  | `admin@example.com`     | 초기 관리자 이메일           |
| `ADMIN_PASSWORD` | `admin123`            | 초기 관리자 비밀번호         |
| `ADMIN_NAME`   | `관리자`                | 초기 관리자 이름             |
| `JOBS_BLOCKING` | `0`                     | Job을 동기 실행(테스트/디버그 시 `1`) |
| `JOB_MAX_WORKERS` | `2`                   | Job worker 스레드 수         |

---

## 로드맵

| 단계 | 내용                       |
| ---- | -------------------------- |
| STEP 1 | 기본 프로젝트 (완료)     |
| STEP 2 | 인증 — users/roles, JWT, USER/ADMIN (완료) |
| STEP 3 | 프로젝트 — video_projects CRUD, 소유권 분리 (완료) |
| STEP 4 | 장르 + AI 설정 — Genre(6설정), Provider/Model Adapter (완료) |
| STEP 5 | Story + Script — Story/Transformation Blueprint, 길이 맞춤 TTS 대본 (완료) |
| STEP 6 | Scene + Prompt — Scene/공통설정/Video Prompt, 화면비율(기본 9:16) (완료) |
| STEP 7 | TTS — Provider Adapter(설정 6종), Scene별 TTS + 실제 오디오 길이 저장 (완료) |
| STEP 8 | AI Video — Provider Adapter(설정 7종), Scene Prompt → AI Video → 저장 (완료) |
| STEP 9 | Remotion 자동 합성 — Scene Video + TTS + Subtitle → Final MP4, Scene↔오디오 동기화 (완료) |
| STEP 10 | 비동기 Job — 전체 파이프라인 Job(상태 10종), 진행률/취소/재시도/오류 처리 (완료) |
| STEP 11 | 관리자(ADMIN) 대시보드 — 사용자/장르/AI/프롬프트/TTS/Video/Job/로그/시스템 설정 (완료) |
| STEP 12 | 다국어 + 최종 통합 — 언어 DB(7개), 프로젝트별 언어 버전(번역/TTS/자막/렌더), Scene Video 재사용, 언어별 독립 재시도 (완료) |
