#!/bin/bash
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
JAR=$(ls "$DIR"/target/mdi-portal-*.jar 2>/dev/null | grep -v sources | head -1)

if [ -z "$JAR" ]; then
    echo "[ERROR] JAR not found. Run: cd mdi-portal && bash scripts/fix3.sh"
    exit 1
fi

mkdir -p "$DIR/server/db" "$DIR/server/logs"

echo "Starting MDI Portal..."
echo "  JAR : $JAR"
echo "  DB  : $DIR/server/db/portal.db"
echo "  URL : http://localhost:8080"
echo ""

exec java \
    -Dfile.encoding=UTF-8 \
    -Duser.dir="$DIR" \
    -Dportal.db.path="$DIR/server/db/portal.db" \
    -jar "$JAR" \
    --portal.db.path="$DIR/server/db/portal.db" \
    --logging.file.name="$DIR/server/logs/portal.log" \
    "$@"
