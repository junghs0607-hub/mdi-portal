# MDI Portal — 코드 분석 (2026-08-27)

## 1. 프로젝트 개요

| 구분 | 내용 |
|---|---|
| 형태 | Spring Boot 3.2.0(Java 17) + **Vanilla JS ES Modules** (빌드도구/프레임워크 없음) |
| 템플릿 | Thymeleaf (`index.html`, `login.html`, `error/*.html`) |
| 보안 | Spring Security 폼 로그인(세션 JSESSIONID), 역할 ADMIN/USER |
| DB | SQLite(xerial-jdbc) + HikariCP(pool size 1, WAL) + MyBatis(어노테이션 매퍼) |
| 패키징 | 실행 가능 JAR, `run.sh` / `scripts/{install,update,uninstall}.sh` |
| 데이터 | 기본 계정 admin/admin123, user1·user2/user123 / 기본 앱 7개 |

> README·pom 설명은 "JSP + Vanilla JS SPA"로 되어 있으나 실제로는 **Thymeleaf**임(명명 불일치).

## 2. 아키텍처 / 데이터 흐름

```
login.html (vanilla form) ──POST /api/auth/login──▶ Spring Security (formLogin)
                                                        │ session
index.html ── module app.js boot() ──▶ GET /api/me, /api/apps, /api/personalization
   │                                    │
   ├─ store/store.js      : 옵저버블 스토어 (pub/sub, 프라이빗 필드, '*' 와일드카드)
   ├─ mdi/tabs.js         : 탭 열기/닫기/활성/순서변경, iframe 프레임 캐시(Map), Ctrl+Tab·Ctrl+W, DnD 재정렬, 드롭 실드
   ├─ app-list/app-list.js: 사이드바 앱 목록, 검색 필터, 앱 드래그 → 탭으로 드롭
   ├─ services/api.js     : fetch 래퍼(401 처리, JSON 에러)
   ├─ services/personalization.js : 개인화 복원 + 변경 시 디바운스(900ms) 자동 저장(PUT)
   └─ layout/{tnb,toast}.js
```

- 백엔드 API: `GET /api/health·me·apps·personalization`, `PUT /api/personalization`
- 개인화는 `user_mdi_personalization.config`에 JSON 문자열 통짜 저장(upsert)
- principal = **userId** (`CustomUserDetailsService`에서 username→userId 치환)

## 3. 🔴 치명적 결함: HTML ↔ JS ↔ CSS 3중 불일치

**현재 상태로는 화면이 거의 동작하지 않음.** (JS가 전부 `?.` 가드로 작성돼 crash 없이 *조용히* 죽음)

### 3-1. getElementById 불일치 (17개 중 13개 FAIL)

| JS가 찾는 ID | index.html 실제 ID | 영향 |
|---|---|---|
| `tabs-track` | `mdi-tabs-container` | 탭바 렌더 안 됨 |
| `tabs-viewport` | `mdi-tabs-viewport` | 탭 스크롤 죽음 |
| `tab-arrow-left/right` | `tab-scroll-left/right` | 스크롤 버튼 죽음 |
| `frames-wrap` | `mdi-frames-container` | iframe 콘텐츠 렌더 안 됨 |
| `empty-state` | `mdi-empty-state` | empty 상태 토글 죽음 |
| `mdi-area` | `mdi-content-area` | drop-shield 부착 실패 → 드래그 드롭 죽음 |
| `app-list` | `app-list-body` | 앱 목록 렌더 안 됨 |
| `sidebar` | `app-list-panel` | 접힘 토글 죽음 |
| `btn-sidebar-toggle` | `btn-toggle-sidebar` | 사이드바 토글 버튼 죽음 |
| `toasts` | `toast-container` | 토스트 안 뜸 |
| `user-name` | `user-display-name` | 사용자명 "로딩중..." 고정 |
| `drop-shield` | (JS가 `#mdi-area`에 생성 → 부착 자체 실패) | DnD 실드 없음 |

`app-search`, `btn-logout`, `drag-overlay`, `mdi-tab-bar`만 일치.

### 3-2. 설정 전역 객체 불일치
- JS: `window.__CFG__?.maxTabs / debounce / api`
- HTML: `window.__PORTAL_CONFIG__ = { maxTabs, debounceMs, apiBase }`
- → 설정이 전부 무시되고 fallback 값 사용중 (기본값이 같아 우연히 동작)

### 3-3. CSS ↔ HTML 클래스 불일치
- index.html이 쓰는 `.portal-root .tnb-mdi-tabs .tab-scroll-btn .mdi-tabs-viewport .mdi-tabs-container .portal-layout .app-list-panel .app-list-header .app-list-search .app-list-body .mdi-content-area .mdi-frames-container .mdi-empty-state .toast-container` → **portal.css에 전부 없음**
- 반면 CSS는 JS용 클래스(`.app-item .tab .frame-wrap .mdi-frame .toast .drag-overlay .collapsed .drag-over`)는 보유 → **CSS는 JS에 맞춰진 구버전, HTML만 리뉴얼된 상태**
- login.html도 마찬가지: HTML은 `.login-container .form-group .form-input .btn-login .login-error` 사용, CSS는 `.login-page .login-wrap .field .err-box #lf` 정의 → 로그인 페이지도 스타일 깨짐

### 3-4. 흥미로운 단서
`portal.db`에 2026-08-27 22:49에 저장된 admin 탭 개인화 존재 → **과거 어느 시점엔 ID가 맞는 버전으로 실제 동작했음**. 이후 HTML(신규 디자인)만 교체되며 배선이 끊긴 것으로 추정.

## 4. 🟠 백엔드 중복/불일치

| 항목 | 내용 |
|---|---|
| DB 초기화 이중화 | `DatabaseConfig`와 `DatabaseInitConfig`가 사실상 동일한 테이블 생성+시딩을 @PostConstruct로 이중 수행 (순서 비결정적). 게다라 시드 데이터가 서로 다름: `app_user`(사용자관리) 역할이 전자 `ALL` / 후자 `ADMIN` → 어느 것이 먼저 시딩되느냐에 따라 USER 역할에게 관리자 앱 노출 여부가 갈림 |
| UserDetailsService 이중화 | `CustomUserDetailsService` ≡ `PortalUserDetailsService` (기능 동일, SecurityConfig는 전자 사용) |
| `allow-bean-definition-overriding: true` | 중복 빈 문제를 무마하려는 꼼수로 추정 |
| 비밀번호 `{noop}` | 평문 저장(데모용). 프로덕션 시 bcrypt 필수 |
| CSRF | `/api/**` 전면 예외 — 세션 쿠키 기반이라 state-changing PUT에 위험(데모면 허용 범위) |
| maximumSessions(5) | `HttpSessionEventPublisher` 미등록으로 실제로 동작 안 함 |
| 시드 앱 URL | `/board.jsp`, `/home` 등 **존재하지 않는 경로** → iframe 내 404 에러 페이지 표시됨 (에러 컨트롤러가 HTML 반환) |
| run.sh | 에러 메시지가 존재하지 않는 `scripts/fix3.sh` 안내 |
| Lombok | 디펜던시 있으나 어디서도 미사용 (모델이 수동 getter/setter) |

## 5. 🟡 프론트엔드 잔여 이슈 (동작하게 만든 후에도)

1. **개인화 저장 유실 가능**: 디바운스 타이머가 `beforeunload`/`visibilitychange`에서 플러시되지 않음 → 탭 조작 후 900ms 내 종료 시 변경 손실
2. **Ctrl+W 가로채기**: 대부분의 브라우저에서 예약어라 `preventDefault()` 무효 → 브라우저 탭이 닫힘
3. **iframe error 이벤트**: HTTP 404 등에는 발생하지 않음 → 로더가 사라지고 iframe 안에 에러 페이지가 그대로 보임 (시드 앱 URL이 전부 죽은 경로라 항상 이 상태)
4. **역할 변경 반영 없음**: 복원한 탭 목록을 현재 사용자 역할의 앱 목록과 대조하지 않음 → USER가 ADMIN 앱 탭을 들고 있어도 그대로 복원됨
5. **api.js 펼침 순서 버그**: `{ credentials, headers, ...opts }`에서 `opts.headers`가 병합 헤더를 통째로 덮어씀 (현재 호출처는 문제 없으나 지뢰)
6. **역할 LIKE 매칭**: `roles LIKE '%USER%'` — `SUPERUSER` 같은 값에 오탐 가능
7. **tabs.js 모듈 로드 순서 의존**: `#mdi-area` 요소를 모듈 top-level에서 조회 → `defer` 없는 module이라 동작은 하나, 요소가 뒤에 있으면 실패하는 구조 (현재는 script가 body 끝에 있어 OK)

## 6. 총평

- **설계 자체는 깔끔함**: 관찰 가능한 단일 스토어 + 모듈 분리 + 디바운스 자동저장 + iframe 캐시 + DnD UX는 프레임워크 없이 잘 짠 편. 백엔드도 컨벤션(Controller-Service-Repository) 준수.
- **그러나 현재 브랜치는 '리뉴얼된 HTML + 구버전 JS/CSS'의 혼재로 기능 전반(탭·앱목록·토스트·DnD·개인화 복원 표시)이 죽어 있음.** DB 흔적상 과거엔 정상 동작.
- 우선순위 제안: ① ID/클래스/설정객체 3중 불일치 정합(HTML 기준으로 JS 매핑 수정 또는 그 반대) → ② 백엔드 이중화 제거(DatabaseInitConfig·PortalUserDetailsService 삭제, 시드 데이터 단일화) → ③ 유실 저장 플러시·Ctrl+W·iframe fallback 등 UX 보강 → ④ 보안(bcrypt, CSRF, 세션 이벤트) 정리

---

## 7. 수정 이력 (2026-08-27, 커밋 a5167f0)

위 4단계 우선순위를 모두 적용했다. 기준 방향은 **신규 HTML 마크업을 정준(canonical)으로 JS/CSS 정합**.

### ① 프론트 정합성 (P0)
- `tabs.js` `app-list.js` `tnb.js` `toast.js`의 `getElementById` 13건을 index.html 실제 ID로 수정 (`tabs-track`→`mdi-tabs-container`, `empty-state`→`mdi-empty-state`, `mdi-area`→`mdi-content-area`, `app-list`→`app-list-body`, `sidebar`→`app-list-panel`, `btn-sidebar-toggle`→`btn-toggle-sidebar`, `toasts`→`toast-container`, `user-name`→`user-display-name` 등)
- 설정 전역 객체를 `window.__PORTAL_CONFIG__`(maxTabs/debounceMs/apiBase)로 통일, `__CFG__` 잔삭제거
- `portal.css`를 신규 클래스 체계로 재작성: `.tnb-mdi-tabs .tab-scroll-btn .mdi-tabs-viewport .mdi-tabs-container .portal-layout .app-list-panel .app-list-header .app-list-search .app-list-body .mdi-content-area .mdi-frames-container .mdi-empty-state .footer-status .status-dot .drag-overlay-content .toast-container` + 로그인 페이지 신규 클래스(`.login-body .form-group .form-input .btn-login .login-error` 등)
- 검증: JS 9파일 `node --check` 통과, ID/클래스 교차 검증 스크립트 전부 OK

### ② 백엔드 중복 제거 (P1)
- `DatabaseInitConfig.java`, `PortalUserDetailsService.java` 삭제 → `DatabaseConfig`/`CustomUserDetailsService`로 단일화
- 시드 불일치 해소: `app_user`(사용자관리)는 **ADMIN 전용**으로 통일 (기존 DB와 동일)
- `spring.main.allow-bean-definition-overriding` 제거

### ③ UX 보강 (P2)
- 개인화 유실 방지: `pagehide`/`visibilitychange` 시 디바운스 대기 중 변경을 `fetch(keepalive)`로 즉시 플러시
- 역할 변경 반영: 부팅 시 복원하는 탭을 현재 사용자 권한의 앱 목록으로 필터 (activeTabId 무효 시 첫 탭으로 보정)
- `Ctrl+W`(브라우저 예약키) → `Alt+W`로 교체
- iframe 내 에러 페이지 감지: 에러 템플릿에 `data-portal-error` 마커 추가, 같은 출처 프레임에서 감지해 "로드 실패 + 다시 시도" UI 표시 (기존엔 404 페이지가 그대로 보였음)
- `api.js` 헤더 병합 순서 버그 수정 (`opts.headers`가 기본 헤더를 통째로 덮어쓰던 문제)

### ④ 보안 정리 (P3)
- 비밀번호 `{noop}` 평문 → **bcrypt**: 시드 해시 교체, 기존 설치 DB는 기동 시 자동 마이그레이션, 리포지토리 동봉 `portal.db`도 직접 교체
- CSRF 재활성화: `CookieCsrfTokenRepository(withHttpOnlyFalse)` + `CsrfTokenRequestAttributeHandler` + `CsrfCookieFilter`(Spring Security 6.2 공식 SPA 패턴) — `/api/auth/login`만 예외, 프론트 `api.js`가 `XSRF-TOKEN` 쿠키 → `X-XSRF-TOKEN` 헤더로 자동 첨부
- `maximumSessions(5)`가 실제 동작하도록 `HttpSessionEventPublisher` 등록
- 앱 역할 조회 `LIKE '%USER%'` 부분오탐(SUPERUSER 등) → 콤마 경계 정확 매칭(`instr`)

### 검증 및 한계
- **프론트엔드 E2E 22/22 통과**: 실제 `index.html` + `app.js` 번들을 jsdom에서 구동해 부팅/개인화 복원(권한 필터·activeTabId 보정·ui 복원)/탭 열기·닫기·중복 방지/검색/디바운스 자동저장/사이드바 토글/empty state 전환을 실제 DOM에서 확인 (`scripts/frontend-e2e`, `npm test`로 재실행 가능)
- Java 21개 전 파일 `java-parser` 구문 검증 통과, Spring Security 6.2.0 실제 소스와 API 시그니처 대조 확인 (CSRF 쿠키 메커니즘·토큰 UUID 형식 검증)
- **한계**: 샌드박스에서 Maven Central 접속이 차단되고 Arena GitHub 앱에 `workflows` 쓰기 권한이 없어 빌드/구동 자동 검증(CI) 등록 불가 → 스모크 테스트 워크플로우를 `scripts/ci-workflow.example.yml`로 제공. `.github/workflows/ci.yml`로 복사해 push하면 빌드 + 로그인/CSRF/권한 필터링 자동 검증됨
- 시드 앱 URL(`/board.jsp` 등)은 여전히 존재하지 않는 경로 → 이제 iframe 안에 404 대신 "로드 실패 + 다시 시도" UI가 표시됨 (실제 콘텐츠 앱 등록은 다음 과제)

---

## 8. 실제 콘텐츠 앱 페이지 구현 (2026-08-27, 2차 작업)

시드 앱 7개의 죽은 URL에 실제 페이지를 연결했다.

### 내부 페이지 (templates/app/*.html + assets/js/pages/*.js)
| 앱 | 경로 | 구현 |
|---|---|---|
| 홈 | `/home` | 환영 배너(서버 렌더 사용자명/역할), 통계 카드, 바로가기 그리드(클릭 → 포털 탭 열기), 최근 공지 |
| 서비스 | `/service` | 헬스체크(응답시간 측정) + 앱 카탈로그 테이블 |
| 게시판 | `/board` | 공지 목록/검색/상세 보기 (데모 데이터, 클라이언트 필터) |
| 리포트 | `/report` | KPI 카드 + CSS 바 차트 + conic-gradient 도넛 + 이벤트 테이블 (라이브러리 0) |
| 사용자관리 | `/admin/users` | ADMIN 전용 사용자 테이블 — 역할/활성/이름/이메일 수정 (자기 계정 보호 잠금) |
| 마이페이지 | `/mypage` | 이름/이메일 수정 → 저장 시 포털 TNB 즉시 갱신 |
| 도움말 | `/help` | 사용법/단축키/FAQ (JS 없음, details/summary) |

### 신규 백엔드 API
- `PUT /api/me` — 프로필 수정(이름/이메일만. 역할 자기 변경 불가)
- `GET /api/admin/users`, `PUT /api/admin/users/{userId}` — 컨트롤러 내 권한 재검사 + SecurityConfig에서 `/admin/**`, `/api/admin/**` hasRole(ADMIN)
- 자기 자신의 역할/활성화 변경 금지(관리자 접근 상실 방지), 비밀번호 등 민감 필드 응답 제외
- `UserRepository`: 활성 무관 조회(`findAnyByUserId`), `updateProfile`/`updateAccount` 분리, `findAll`이 비활성 사용자도 반환하도록 수정(비활성화 시 재활성 불가 결함 해결)

### 부모↔iframe 브리지
- `app.js`가 `window.__portal = { openApp, refreshUser }` 노출. 내부 페이지는 `portal-bridge.js`로 안전하게 호출(단독 접근/크로스 오리진 시 no-op)
- 홈 바로가기 → 포털 탭 열기, 마이페이지 저장 → TNB 사용자명 갱신

### 레거시 URL 마이그레이션
- 시드 URL을 실제 경로로 변경(`/board.jsp`→`/board` 등) + 기존 DB는 기동 시 기본값 그대로인 행만 자동 갱신
- `app_type` `jsp`→`iframe` 통일, 동봉 `portal.db`의 앱 URL·개인화 탭 메타데이터 직접 마이그레이션
- `restorePersonal`이 탭의 이름/URL/아이콘을 항상 현재 앱 목록 기준으로 최신화 (저장 시점 이후 앱 정보가 바뀌어도 자동 반영)

### 검증
- 프론트 E2E **28/28 통과** (신규: 탭 메타데이터 최신화, 레거시 이름 갱신, `window.__portal` 노출/openApp 동작/권한 없는 앱 false 반환)
- Java 전 파일 java-parser 재검증 통과, JS 16파일 node --check 통과
- 템플릿→에셋 참조 정합 13/13, CI YAML 파싱 검증
- CI 스모크에 내부 페이지 3종 렌더, `PUT /api/me`, `/api/admin/users`, USER의 /admin 403·/mypage 200 검증 추가

---

## 9. 컴파일 오류 수정: HttpSessionEventPublisher 임포트 (2026-08-28)

사용자 로컬 빌드에서 발견된 오류:

```
cannot find symbol: class HttpSessionEventPublisher
location: package jakarta.servlet.http
```

**원인**: SecurityConfig에서 `HttpSessionEventPublisher`를 잘못된 패키지(`jakarta.servlet.http`)로 임포트.
정확한 위치는 **`org.springframework.security.web.session`** (spring-security-web). java-parser는 구문만
검사하고 심볼을 해석하지 않아 로컬 검증에서 놓친 오류였다.

**조치**:
1. 임포트 수정 (`org.springframework.security.web.session.HttpSessionEventPublisher`) — Spring Security 6.2.0
   실제 소스에서 클래스 위치/존재 확인
2. **재발 방지**: `scripts/verify-imports.sh` 추가 — 프로젝트의 모든 외부 임포트(50개)를 pom 버전에
   맞는 실제 의존성 소스(Spring Security 6.2.0 / Spring Framework 6.1.1 / Boot 3.2.0 / MyBatis 3.5.13 /
   Jackson 2.15.3 / HikariCP 5.0.1, GitHub API)와 대조해 심볼 존재를 검증. **50/50 통과 확인**
3. 교훈: 구문 검사(java-parser)는 심볼 오류를 잡지 못한다. javac+의존성 없는 환경에선 import 레벨
   대조 검증이라도 수행해야 한다. (근본적으로는 CI 등록이 정답 — `scripts/ci-workflow.example.yml` 참조)

