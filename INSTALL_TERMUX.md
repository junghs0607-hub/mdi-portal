# Termux (Android) 설치 가이드 — AI Video Platform

이 앱은 **Flask + PostgreSQL(또는 SQLite)** 웹 서버입니다. Android의
**Termux**에서도 동일하게 설치·실행할 수 있습니다. (Windows용은
`INSTALL_WINDOWS.md` 참고)

> **Termux에서는 SQLite 모드가 권장**됩니다. PostgreSQL 설치와 `psycopg2`
> 컴파일이 필요 없어 설치 시간이 훨씬 짧습니다:
> ```bash
> USE_SQLITE=1 bash scripts/install_termux.sh
> ```

> **핵심 한계 (반드시 읽을 것)**
> - 최종 MP4 합성용 **Remotion**은 헤드리스 Chrome을 필요로 하는데, Android(Termux)에서는
>   공식적으로 지원되는 Chrome 빌드가 없어 **최종 MP4 렌더링은 대개 불가**합니다.
>   대신 회원가입/프로젝트/스토리·스크립트/장르/TTS/Scene별 AI 비디오(외부 API) 기능은
>   정상 동작합니다. Remotion 합성만 대체 수단이 필요합니다(아래 '한계' 섹션).
> - PostgreSQL 모드에서 `psycopg2-binary`는 Android용 prebuilt 휠이 없어
>   설치 스크립트가 **소스에서 직접 컴파일**합니다(`clang` + `postgresql` 자동 설치).
>   SQLite 모드에서는 이 단계 자체가 없습니다.

---

## 1. 사전 준비

1. **Termux 설치** — 가능하면 **F-Droid/GitHub 릴리스** 빌드를 쓰세요.
   (Play Store 버전은 더 이상 업데이트되지 않습니다.)
   <https://f-droid.org/packages/com.termux/>
2. (PostgreSQL 모드일 때만) 아래 패키지를 미리 깔아도 좋습니다(스크립트가
   자동으로 설치하지만, 미리 깔면 에러 위치를 알기 쉽습니다).
   **SQLite 모드(`USE_SQLITE=1`)라면 `python`만 필요**합니다:
   ```bash
   pkg update -y
   # PostgreSQL 모드
   pkg install -y python postgresql clang
   # SQLite 모드
   pkg install -y python
   ```

## 2. 설치

프로젝트 루트(`app/` 디렉터리가 있는 폴더)에서:

**SQLite 모드 (권장, PostgreSQL 불필요):**
```bash
USE_SQLITE=1 bash scripts/install_termux.sh
```

**PostgreSQL 모드:**
```bash
bash scripts/install_termux.sh
```

옵션(환경변수):

| 옵션 | 효과 |
| ---- | ---- |
| `USE_SQLITE=1` | **PostgreSQL 없이** SQLite 파일 DB 사용 (`instance/aivideo.db`) |
| `PORT=9000` | `.env`의 `APP_PORT`를 9000으로 설정 |
| `INSTALL_REMOTION=1` | Node.js + Remotion 의존성 설치 시도 (렌더링은 불가할 수 있음) |
| `SKIP_DB=1` | PostgreSQL 시작/확인 건너뜀 |
| `DEV_DEPS=1` | `requirements-dev.txt` 설치 (개발/테스트용) |

스크립트가 하는 일 (PostgreSQL 모드 기준):

1. `pkg install python postgresql clang` (SQLite 모드는 `python`만)
2. `.venv` 생성 + 의존성 설치 — `psycopg2-binary`만 빼고 설치한 뒤
   `psycopg2`를 **소스 컴파일**로 설치 (Android 휠 부재 때문, SQLite 모드는 생략)
3. `.env` 생성 — `SECRET_KEY` / `JWT_SECRET_KEY` 자동 무작위 생성
4. PostgreSQL 클러스터 시작 + 연결 확인 (SQLite 모드는 파일 경로 확인)
5. (옵션) Remotion 준비
6. 앱 부팅 검증 (DB가 없어도 부팅되는지 확인)

> 스크립트는 재실행해도 안전합니다. 기존 `.venv` / `.env`는 유지됩니다.

## 3. 데이터베이스 초기화 (1회만, PostgreSQL 모드)

> **SQLite 모드(`USE_SQLITE=1`)라면 이 단계가 불필요합니다.** DB 파일은
> 첫 부팅 시 자동 생성됩니다. 바로 [4. 실행](#4-실행)으로 건너뛰세요.

```bash
bash scripts/init_db_termux.sh
```

- Termux의 `postgresql` 패키지는 **현재 유저를 superuser**로 만들므로,
  기본적으로 현재 유저(`whoami`)로 로컬 소켓 연결 후 role/DB를 만듭니다.
- 다른 superuser로 하고 싶으면: `SUPERUSER=postgres bash scripts/init_db_termux.sh`
- DB 이름/비밀번호는 `.env`의 `DATABASE_URL`(또는 `DB_*`)에서 읽습니다.

## 4. 실행

```bash
bash scripts/start_dev_termux.sh
```

- 브라우저(같은 기기): **http://localhost:8000**
- Health check: http://localhost:8000/api/health
- 다른 포트: `PORT=9000 bash scripts/start_dev_termux.sh`
- 스크립트가 PostgreSQL이 꺼져 있으면 자동으로 켜줍니다.

**첫 로그인 계정**: `.env`의 `ADMIN_EMAIL` / `ADMIN_PASSWORD`
(기본 `admin@example.com` / `admin123` — 반드시 변경).

> Android가 백그라운드 프로세스를 종료하지 않도록:
> ```bash
> termux-wake-lock
> ```
> 를 먼저 실행해 두세요.

## 5. 일상 명령

| 작업 | 명령 |
| ---- | ---- |
| 개발 서버 시작 | `bash scripts/start_dev_termux.sh` |
| 설치(재)실행 | `bash scripts/install_termux.sh` |
| DB 초기화(1회) | `bash scripts/init_db_termux.sh` |
| PostgreSQL 시작/중지 | `pg_ctlcluster <버전> main start` / `... stop` |
| 런타임 제거 | `bash scripts/uninstall_termux.sh` |

`uninstall_termux.sh`는 `.venv`·로그·캐시·`remotion/node_modules`만 지우며
소스와 PostgreSQL은 건드리지 않습니다. `.env` 삭제는 `REMOVE_ENV=1`으로만 가능.

## 6. 한계 및 대안 (Remotion 최종 MP4)

Remotion은 공식 지원 플랫폼(Windows/macOS/Linux)의 Chrome을 사용합니다.
Termux에서는 헤드리스 Chrome 구동이 불안정/불가하므로 **최종 MP4 자동 합성**은
대개 동작하지 않습니다. 대안:

- **서버 렌더링**: PC(Windows/Linux/macOS)에서 `scripts/setup_remotion.sh`로
  Remotion을 준비한 뒤, 같은 프로젝트 DB/자료를 사용해 MP4를 렌더링합니다.
- **Scene별 AI 비디오만 활용**: TTS + Scene별 생성 영상(APNG/MP4)은 정상입니다.
  최종 합성을 외부 편집기로 묶는 방식도 가능합니다.
- **모의(에뮬레이터/데스크톱)**: Remotion 렌더링이 꼭 필요하면 데스크톱에서 운영하세요.

## 7. 자주 묻는 문제

**`psycopg2` 컴파일 실패**
`pkg install -y clang postgresql`이 제대로 됐는지 확인하고 재시도하세요.
필요하면 `pkg install -y python libpq` 후 `.venv`를 지우고 다시 설치:
`rm -rf .venv && bash scripts/install_termux.sh`

**PostgreSQL이 안 켜짐**
```bash
pkg install -y postgresql
pg_ctlcluster $(ls -d $PREFIX/lib/postgresql/*/bin | sort -V | tail -n1 | xargs dirname | xargs basename) main start
```
`pg_isready`로 연결 가능 여부를 확인하세요.

**앱은 떠는데 DB 오류가 뜸**
`/api/health`를 확인하고 `bash scripts/init_db_termux.sh`를 실행했는지,
`.env`의 `DATABASE_URL` 호스트/포트/비밀번호가 맞는지 확인하세요.

**앱이 특정 포트에 안 바인드됨 / 접근 불가**
같은 기기 브라우저에서 `http://localhost:PORT`로 접근하세요.
다른 기기에서 접근하려면 로컬 네트워크 포트 공유(터널링)가 필요합니다.
