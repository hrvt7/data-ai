#!/usr/bin/env bash
# Metabase helyi telepítése (ADR 0019): Java 21 (Temurin JRE), Metabase, DuckDB-driver,
# és a katalógus-adatbázis. Minden a tools/metabase/.local mappába kerül (nincs gitben).
# Használat: tools/metabase/setup.sh [munkaterület-mappa, alapból: workspace]
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
# shellcheck source=/dev/null
source "$HERE/versions.env"
LOCAL="$HERE/.local"
WORKSPACE="$(cd "${1:-$ROOT/workspace}" && pwd)"
mkdir -p "$LOCAL/plugins"

case "$(uname -s)" in Darwin) os=mac ;; Linux) os=linux ;; *) echo "Nem támogatott rendszer"; exit 1 ;; esac
case "$(uname -m)" in arm64|aarch64) arch=aarch64 ;; x86_64) arch=x64 ;; *) echo "Nem támogatott processzor"; exit 1 ;; esac

if [ ! -x "$LOCAL/jre/bin/java" ]; then
  echo "Java $JAVA_MAJOR letöltése…"
  curl -fsSL -o "$LOCAL/jre.tar.gz" \
    "https://api.adoptium.net/v3/binary/latest/$JAVA_MAJOR/ga/$os/$arch/jre/hotspot/normal/eclipse"
  rm -rf "$LOCAL/jre.tmp" && mkdir -p "$LOCAL/jre.tmp"
  tar -xzf "$LOCAL/jre.tar.gz" -C "$LOCAL/jre.tmp"
  home="$(dirname "$(dirname "$(find "$LOCAL/jre.tmp" -path '*/bin/java' -type f | head -1)")")"
  rm -rf "$LOCAL/jre" && mv "$home" "$LOCAL/jre"
  rm -rf "$LOCAL/jre.tmp" "$LOCAL/jre.tar.gz"
fi

if [ ! -f "$LOCAL/metabase-$METABASE_VERSION.jar" ]; then
  echo "Metabase $METABASE_VERSION letöltése…"
  curl -fsSL -o "$LOCAL/metabase.jar.tmp" "https://downloads.metabase.com/v$METABASE_VERSION/metabase.jar"
  mv "$LOCAL/metabase.jar.tmp" "$LOCAL/metabase-$METABASE_VERSION.jar"
fi

if [ ! -f "$LOCAL/plugins/duckdb-$DUCKDB_DRIVER_VERSION.metabase-driver.jar" ]; then
  echo "DuckDB-driver $DUCKDB_DRIVER_VERSION letöltése…"
  rm -f "$LOCAL"/plugins/duckdb*.jar
  curl -fsSL -o "$LOCAL/plugins/duckdb-$DUCKDB_DRIVER_VERSION.metabase-driver.jar" \
    "https://github.com/motherduckdb/metabase_duckdb_driver/releases/download/$DUCKDB_DRIVER_VERSION/duckdb.metabase-driver.jar"
fi

CURRENT="$WORKSPACE/bi/current"
if [ ! -f "$CURRENT/catalog.sql" ]; then
  echo "Nincs BI-tábla: előbb futtasd: uv run cri bi-export --workspace \"$WORKSPACE\""
  exit 1
fi
echo "Katalógus építése (DuckDB $CATALOG_DUCKDB_VERSION)…"
rm -f "$LOCAL/catalog.duckdb.tmp"
uv run --no-project --with "duckdb==$CATALOG_DUCKDB_VERSION" python -I -c '
import sys, duckdb
con = duckdb.connect(sys.argv[1])
con.execute(open(sys.argv[2], encoding="utf-8").read())
con.close()
' "$LOCAL/catalog.duckdb.tmp" "$CURRENT/catalog.sql"
mv "$LOCAL/catalog.duckdb.tmp" "$LOCAL/catalog.duckdb"
echo "Kész. Indítás: tools/metabase/start.sh"
