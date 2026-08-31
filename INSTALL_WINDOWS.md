# Windows 설치 가이드 (AI Video Platform)

이 앱은 **Flask + PostgreSQL** 웹 서버 앱입니다. Windows에서는 다음 4단계로
설치합니다. (Linux/macOS는 `scripts/setup.sh` 사용)

> GitHub Release의 **`mdi-portal-install-v0.2.0.zip`**를 받아 압축 풀면 아래
> 절차대로 바로 진행할 수 있습니다.

---

## 1. 사전 요구 사항

| 항목 | 버전 | 설명 |
| ---- | ---- | ---- |
| Python | **3.11+** | [python.org](https://www.python.org/downloads/) — 설치 시 **`Add python.exe to PATH` 체크 필수** |
| PostgreSQL | **16+** | **PostgreSQL 모드만** 필요 — [postgresql.org/download/windows](https://www.postgresql.org/download/windows/) 또는 Docker. SQLite 모드면 불필요 |
| Node.js | **18+** (선택) | 최종 MP4 렌더링(Remotion)이 필요할 때만 — [nodejs.org](https://nodejs.org/) |

> **PostgreSQL 없이 실행하고 싶다면**: 아래 [SQLite 모드](#sqlite-모드postgresql-없이)를
> 사용하세요. 단일 파일 데이터베이스로, 설치 단계가 하나 줄어듭니다.

PostgreSQL이 이미 다른 포트/호스트로 실행 중이라면 Docker 없이 그대로
사용해도 됩니다 (아래 `.env`에서 `DATABASE_URL`만 맞춰주세요).

Docker로 DB 올리기 (가장 간편):

```powershell
docker run -d --name aivideo-pg `
  -e POSTGRES_USER=aivideo `
  -e POSTGRES_PASSWORD=aivideo_password `
  -e POSTGRES_DB=aivideo `
  -p 5432:5432 postgres:16
```

## 2. 설치 실행

압축을 푼 프로젝트 루트( `app/` 디렉터리가 있는 폴더)에서:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install_windows.ps1
```

최종 MP4 렌더링(Remotion)까지 함께 준비하려면:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install_windows.ps1 -InstallRemotion
```

옵션:

| 옵션 | 효과 |
| ---- | ---- |
| `-UseSQLite` | **PostgreSQL 없이** SQLite 파일 DB 사용 (아래 섹션) |
| `-Port 9000` | `.env`의 `APP_PORT`를 9000으로 설정 |
| `-InstallRemotion` | `remotion/`에 Node 의존성 + 헤드리스 브라우저 설치 |
| `-SkipDbCheck` | PostgreSQL 연결 확인 생략 |
| `-DevDependencies` | `requirements-dev.txt` 설치 (개발/테스트용) |

스크립트가 하는 일:

1. Python 3.11+ 탐색
2. `.venv` 가상환경 생성 + `requirements.txt` 설치
3. `.env` 생성 — `SECRET_KEY` / `JWT_SECRET_KEY`는 **자동으로 무작위 생성**
4. 데이터베이스 확인 (PostgreSQL 연결 확인, SQLite 모드면 파일 경로 확인)
5. (옵션) Remotion 준비
6. 앱 부팅 검증

> 스크립트는 다시 실행해도 안전합니다. 기존 `.venv` / `.env`는 유지됩니다.

### SQLite 모드 (PostgreSQL 없이)

PostgreSQL 서버 없이 **단일 파일 데이터베이스**로 실행하는 모드입니다.
로컬 개발·체험에 적합하며, PostgreSQL 설치/초기화 단계를 전부 생략합니다.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\install_windows.ps1 -UseSQLite
```

- `DATABASE_URL`이 `instance\aivideo.db`를 가리키도록 자동 설정됩니다
- DB 파일은 **첫 부팅 시 자동 생성**됩니다 (3단계의 `init_db` 불필요)
- 다음 단계: `scripts\start_dev.ps1` → http://localhost:8000

**PostgreSQL vs SQLite 선택 가이드**

| | PostgreSQL (기본) | SQLite |
| - | - | - |
| 서버 설치 | 필요 | 불필요 |
| 동시 작업 | 높음 (서버형) | 낮음 (파일 잠금) |
| 용도 | 팀/운영 환경 | 로컬 개발, 체험, 소형 |
| 백업 | DB 덤프 | `instance\aivideo.db` 파일 복사 |

> 이미 설치되어 `.env`가 있는 프로젝트도 `-UseSQLite`로 전환할 수 있습니다
> (`.env`의 `DATABASE_URL`만 SQLite 경로로 바뀝니다).

## 3. 데이터베이스 초기화 (1회만, PostgreSQL 모드)

> **SQLite 모드(-UseSQLite)라면 이 단계가 불필요합니다.**

앱이 사용할 role + database를 만듭니다. PostgreSQL **superuser** 자격이
필요합니다 (Docker/신규 설치 기준 `postgres`). 실행 시 비밀번호를 물어봅니다.

앱이 사용할 role + database를 만듭니다. PostgreSQL **superuser** 자격이
필요합니다 (Docker/신규 설치 기준 `postgres`). 실행 시 비밀번호를 물어봅니다.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\init_db_windows.ps1
```

- superuser가 다르면: `-SuperUser myadmin -SuperPassword secret`
- DB 이름/비밀번호는 `.env`의 `DATABASE_URL`(또는 `DB_*`)에서 읽습니다

> Docker 명령으로 `POSTGRES_USER/DB`를 이미 만들었다면 이 단계는 건너뛰셔도
> 됩니다 (role이 이미 존재하니).

## 4. 실행

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start_dev.ps1
```

- 브라우저: **http://localhost:8000**
- Health check: http://localhost:8000/api/health
- 다른 포트: `powershell -ExecutionPolicy Bypass -File scripts\start_dev.ps1 -Port 9000`

**첫 로그인 계정**: `.env`의 `ADMIN_EMAIL` / `ADMIN_PASSWORD`
(기본값 `admin@example.com` / `admin123` — 반드시 변경하세요).
앱이 처음 뜨는 순간 ROLE/ADMIN 시드가 자동 실행됩니다.

---

## 일상 명령

| 작업 | 명령 |
| ---- | ---- |
| 개발 서버 시작 | `powershell -ExecutionPolicy Bypass -File scripts\start_dev.ps1` |
| 설치(재)실행 | `powershell -ExecutionPolicy Bypass -File scripts\install_windows.ps1` |
| DB 초기화(1회) | `powershell -ExecutionPolicy Bypass -File scripts\init_db_windows.ps1` |
| 런타임 제거 | `powershell -ExecutionPolicy Bypass -File scripts\uninstall_windows.ps1` |

`uninstall_windows.ps1`은 `.venv`, 로그, 캐시, `remotion\node_modules`만
지웁니다 — 소스 코드는 건드리지 않습니다. `.env` 지우기는 `-RemoveEnv`
옵션으로만 가능합니다.

## 자주 묻는 문제

**`powershell -File` 실행 정책 오류**
항상 `-ExecutionPolicy Bypass` 플래그를 사용하세요 (위 명령처럼).
시스템 전역 변경이 필요하면 `Set-ExecutionPolicy RemoteSigned` 한 번만
실행하면 됩니다.

**`Python was not found`**
python.org 설치 프로그램에서 설치할 때 `Add python.exe to PATH`를 체크했는지
확인 후 새 터미널에서 다시 실행하세요.

**`PostgreSQL reachable` 확인 실패**
PostgreSQL 서비스(또는 Docker 컨테이너)가 실행 중인지, `.env`의
`DATABASE_URL`의 호스트/포트/비밀번호가 맞는지 확인하세요.

**포트 8000이 이미 사용 중**
`start_dev.ps1 -Port 9000` 또는 다른 포트 사용.

**최종 MP4가 안 만들어짐**
Node.js 18+가 필요하고, `-InstallRemotion`으로 Remotion 의존성 설치가
되어야 합니다. (`npm ci` + 헤드리스 브라우저)
