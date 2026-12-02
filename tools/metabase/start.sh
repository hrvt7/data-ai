#!/usr/bin/env bash
# Metabase indítása a helyi gépen: http://localhost:$METABASE_PORT (ADR 0019).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=/dev/null
source "$HERE/versions.env"
LOCAL="$HERE/.local"
export MB_PLUGINS_DIR="$LOCAL/plugins"
export MB_DB_FILE="$LOCAL/metabase.db"
export MB_JETTY_HOST=127.0.0.1
export MB_JETTY_PORT="$METABASE_PORT"
export MB_ANON_TRACKING_ENABLED=false
export MB_CHECK_FOR_UPDATES=false
exec "$LOCAL/jre/bin/java" -Xmx1g -jar "$LOCAL/metabase-$METABASE_VERSION.jar"
