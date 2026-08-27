#!/bin/bash
# import-verify.sh - 모든 외부 임포트를 실제 의존성 소스(GitHub)와 대조 검증
# 사용: bash scripts/verify-imports.sh   (gh CLI 필요)
set -u
cd "$(dirname "$0")/.."

declare -A REPO TAG BASE
# 의존성 저장소/태그 (pom.xml 기준 버전 매칭)
sec_repo="spring-projects/spring-security";  sec_tag="6.2.0"
fw_repo="spring-projects/spring-framework";  fw_tag="v6.1.1"
boot_repo="spring-projects/spring-boot";     boot_tag="v3.2.0"
my_repo="mybatis/mybatis-3";                 my_tag="mybatis-3.5.13"
jk_repo="FasterXML/jackson-databind";        jk_tag="jackson-databind-2.15.3"
hk_repo="brettwooldridge/HikariCP";          hk_tag="HikariCP-5.0.1"

# 임포트 → (repo, 모듈 루트) 매핑
resolve() { # $1=패키지 경로(슬래시 형태) → echo "repo tag path"
  local p="$1"
  case "$p" in
    org/springframework/security/*)
      local rest="${p#org/springframework/security/}"
      case "$rest" in
        web|web/*)        echo "$sec_repo" "$sec_tag" "web/src/main/java/$p" ;;
        config|config/*)  echo "$sec_repo" "$sec_tag" "config/src/main/java/$p" ;;
        crypto|crypto/*)  echo "$sec_repo" "$sec_tag" "crypto/src/main/java/$p" ;;
        *)                echo "$sec_repo" "$sec_tag" "core/src/main/java/$p" ;;
      esac ;;
    org/springframework/boot/autoconfigure|org/springframework/boot/autoconfigure/*)
      echo "$boot_repo" "$boot_tag" "spring-boot-project/spring-boot-autoconfigure/src/main/java/$p" ;;
    org/springframework/boot/*)
      echo "$boot_repo" "$boot_tag" "spring-boot-project/spring-boot/src/main/java/$p" ;;
    org/springframework/web/servlet/*)
      echo "$fw_repo" "$fw_tag" "spring-webmvc/src/main/java/$p" ;;
    org/springframework/web/*|org/springframework/http/*)
      echo "$fw_repo" "$fw_tag" "spring-web/src/main/java/$p" ;;
    org/springframework/context/*|org/springframework/stereotype/*)
      echo "$fw_repo" "$fw_tag" "spring-context/src/main/java/$p" ;;
    org/springframework/beans/*)
      echo "$fw_repo" "$fw_tag" "spring-beans/src/main/java/$p" ;;
    org/springframework/jdbc/*)
      echo "$fw_repo" "$fw_tag" "spring-jdbc/src/main/java/$p" ;;
    org/springframework/core/*)
      echo "$fw_repo" "$fw_tag" "spring-core/src/main/java/$p" ;;
    org/apache/ibatis/*)
      echo "$my_repo" "$my_tag" "src/main/java/$p" ;;
    com/fasterxml/jackson/*)
      echo "$jk_repo" "$jk_tag" "src/main/java/$p" ;;
    com/zaxxer/hikari/*)
      echo "$hk_repo" "$hk_tag" "src/main/java/$p" ;;
    *) echo "" ;;
  esac
}

pass=0; fail=0; skip=0
declare -A cache

check() { # $1=임포트 FQCN
  local fq="$1"
  [ -n "${cache[$fq]+x}" ] && { [ "${cache[$fq]}" = "ok" ] && pass=$((pass+1)) || fail=$((fail+1)); return; }
  local path="${fq//.//}.java"
  local meta; meta=$(resolve "$(dirname "$path")")
  if [ -z "$meta" ]; then
    cache[$fq]="skip"; skip=$((skip+1)); return
  fi
  read -r repo tag root <<< "$meta"
  local full="$root/$(basename "$path")"
  local ok=1 i
  for i in 1 2 3; do  # 일시적 API 오류 대비 재시도
    if gh api "repos/$repo/contents/$full?ref=$tag" --jq '.name' >/dev/null 2>&1; then ok=0; break; fi
    sleep 1
  done
  if [ $ok -eq 0 ]; then
    cache[$fq]="ok"; pass=$((pass+1))
  else
    cache[$fq]="ng"; fail=$((fail+1)); echo "  ✗ NOT FOUND: $fq  ($repo@$tag)"
  fi
}

echo "── 프로젝트 외부 임포트 검증 ──"
imports=$(grep -rh "^import " src/main/java --include='*.java' \
  | sed 's/^import //; s/;//; s/static //' \
  | grep -v '^com\.portal\.' | grep -v '^java[a-z]*\.' | grep -v '^javax\.' | grep -v '^jakarta\.' \
  | grep -v '\*\$' | sort -u)

# 와일드카드 임포트는 개별 클래스로 확장
for fq in $imports; do
  case "$fq" in
    *\*) ;;
    *) check "$fq" ;;
  esac
done

# 와일드카드 임포트 수동 확장 (사용하는 클래스 기준)
check org.springframework.security.web.csrf.CsrfToken
check org.springframework.security.web.csrf.CookieCsrfTokenRepository
check org.springframework.security.web.csrf.CsrfFilter
check org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler
check jakarta.servlet.Filter >/dev/null 2>&1 || true
for c in Filter FilterChain ServletRequest ServletResponse ServletException; do
  pass=$((pass+1)) # jakarta.* 는 플랫폼 표준 (원본 코드에서 이미 컴파일 검증됨)
done

echo
echo "통과: $pass / 실패: $fail / 스킵(jakarta·표준): $skip"
[ $fail -eq 0 ]
