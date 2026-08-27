# MDI Portal

Spring Boot 3(Thymeleaf) + **Vanilla JS(ES Modules) SPA** 기반 개인화 MDI 포털

- 프레임워크 없는 순수 바닐라 JS (빌드 도구 불필요)
- MDI 탭 멀티스크린 + 사용자별 레이아웃 자동 저장(디바운스)
- Spring Security 세션 인증 (ADMIN/USER 역할별 앱 노출, bcrypt, CSRF 쿠키 방식)
- SQLite + MyBatis

## 빠른 시작

```bash
# 설치 및 빌드
./scripts/install.sh

# 실행
./run.sh
```

접속
```
URL: http://localhost:8080
Admin: admin / admin123
User:  user1 / user123
```

## 키보드 단축키

| 단축키 | 동작 |
|---|---|
| `Ctrl+Tab` / `Ctrl+Shift+Tab` | 다음/이전 탭 이동 |
| `Alt+W` | 현재 탭 닫기 (`Ctrl+W`는 브라우저 예약키라 사용 불가) |

## 내부 앱 페이지

MDI 탭은 같은 서버의 페이지를 iframe으로 로드한다. 모두 인증이 필요하며,
`/admin/**`(사용자 관리)은 ADMIN 역할 전용이다.

| 앱 | 경로 | 설명 |
|---|---|---|
| 홈 | `/home` | 대시보드(환영/통계/바로가기). 바로가기 클릭 시 포털 탭으로 열림 |
| 서비스 | `/service` | 헬스체크 + 앱 카탈로그 |
| 게시판 | `/board` | 공지사항 목록/검색/상세 |
| 리포트 | `/report` | KPI + 월별 바 차트 + 점유율 도넛 (외부 라이브러리 없음) |
| 사용자관리 | `/admin/users` | ADMIN 전용. 사용자 역할/활성/정보 수정 |
| 마이페이지 | `/mypage` | 내 정보(이름/이메일) 수정. 저장 시 포털 상단 이름 즉시 반영 |
| 도움말 | `/help` | 사용법/단축키/FAQ |

내부 페이지 → 포털 통신은 같은 출처 브리지(`window.__portal.openApp/refreshUser`,
`assets/js/pages/portal-bridge.js`)로 연결된다.

## API

```
GET  /api/me
PUT  /api/me                       이름/이메일 수정 (X-XSRF-TOKEN 필요)
GET  /api/apps
GET  /api/personalization
PUT  /api/personalization          (X-XSRF-TOKEN 헤더 필요 - 쿠키에서 읽어 전송)
POST /api/auth/login
POST /api/auth/logout              (X-XSRF-TOKEN 헤더 필요)
GET  /api/admin/users              ADMIN 전용
PUT  /api/admin/users/{userId}     ADMIN 전용 (자기 역할/활성 변경은 금지)
```

CSRF 토큰은 모든 응답의 `XSRF-TOKEN` 쿠키로 발급되며, 프론트의 `api.js`가 자동으로
`X-XSRF-TOKEN` 헤더로 첨부한다.

## 테스트

### 프론트엔드 E2E (백엔드/DB 불필요)

실제 `index.html` + `app.js`(esbuild 번들)를 jsdom DOM에서 구동해 부팅 → 개인화 복원(권한 필터) →
탭 조작 → 검색 → 자동저장까지 검증한다.

```bash
cd scripts/frontend-e2e
npm install
npm test
```

### 임포트 검증 (gh CLI 필요)

Java 외부 임포트 50개를 pom 버전에 맞는 실제 의존성 소스와 대조 검증한다.

```bash
bash scripts/verify-imports.sh
```

### CI (GitHub Actions)

빌드 + 부팅/로그인/CSRF/권한 필터링 스모크 테스트 워크플로우를 제공한다.
Arena 에이전트 토큰은 `workflows` 쓰기 권한이 없어 자동 등록이 불가하므로
아래와 같이 한 번만 수동 등록하면 이후 push마다 자동 검증된다.

```bash
cp scripts/ci-workflow.example.yml .github/workflows/ci.yml
git add .github/workflows/ci.yml && git commit -m "Add CI" && git push
```

## 업데이트

```bash
./scripts/update.sh
```

## 제거

```bash
./scripts/uninstall.sh
```
