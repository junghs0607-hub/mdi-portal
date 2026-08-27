#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo "=================================================="
echo "  MDI Portal - Install"
echo "=================================================="

# Java check
if ! command -v java &>/dev/null; then
    echo "[ERROR] Java 17+ is required but not found."
    exit 1
fi

JAVA_VER=$(java -version 2>&1 | awk -F'"' '/version/ {print $2}' | cut -d'.' -f1)
if [ "$JAVA_VER" -lt 17 ] 2>/dev/null; then
    echo "[ERROR] Java 17+ required. Found: $JAVA_VER"
    exit 1
fi

# Maven check
if ! command -v mvn &>/dev/null; then
    echo "[ERROR] Maven is required but not found."
    exit 1
fi

cd "$PROJECT_DIR"

echo "[1/5] Creating directories..."
mkdir -p server/db
mkdir -p server/logs
mkdir -p server/backup

echo "[2/5] Building project..."
mvn clean package -DskipTests -q

echo "[3/5] Initializing database..."
DB_PATH="$PROJECT_DIR/server/db/portal.db"
if [ ! -f "$DB_PATH" ]; then
    echo "  Database will be initialized on first startup."
fi

echo "[4/5] Setting permissions..."
chmod +x scripts/*.sh 2>/dev/null || true
find server -type d -exec chmod 755 {} \;
find server -type f -exec chmod 644 {} \; 2>/dev/null || true

echo "[5/5] Creating run script..."
cat > "$PROJECT_DIR/run.sh" << 'RUNEOF'
#!/bin/bash
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
JAR=$(ls "$DIR"/target/*.jar 2>/dev/null | head -1)
if [ -z "$JAR" ]; then echo "JAR not found. Run install.sh first."; exit 1; fi
echo "Starting MDI Portal..."
java -jar "$JAR" \
    --spring.datasource.url="jdbc:sqlite:$DIR/server/db/portal.db" \
    --portal.db.path="$DIR/server/db/portal.db" \
    --logging.file.name="$DIR/server/logs/portal.log" \
    "$@"
RUNEOF
chmod +x "$PROJECT_DIR/run.sh"

echo ""
echo "=================================================="
echo "  Install Complete!"
echo "=================================================="
echo ""
echo "  Start: ./run.sh"
echo "  URL:   http://localhost:8080"
echo "  Login: admin / admin123"
echo ""
