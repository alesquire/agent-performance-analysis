#!/usr/bin/env bash
# Creates the benchmark PostgreSQL cluster once (as user al): initdb + the demo's init.sql (10 products in
# catalog.products). Runs never write to it (read-only mix), so the cluster is reused by every run.
#   pg-init.sh [--force]
set -euo pipefail
source "$(dirname "$0")/bench.env"
INIT_SQL=/mnt/d/Puzzle/jfr/JFR/opentelemetry-demo/src/postgresql/init.sql
if [[ -d $PG_DATA && ${1:-} != --force ]]; then echo "cluster exists: $PG_DATA"; exit 0; fi
rm -rf "$PG_DATA"
"$PG_BIN/initdb" -D "$PG_DATA" -U postgres --auth=trust -E UTF8 --locale=C.UTF-8 >/dev/null
# shellcheck disable=SC2086
"$PG_BIN/pg_ctl" -D "$PG_DATA" -o "$PG_OPTS" -w -l "$PG_DATA/init.log" start >/dev/null
"$PG_BIN/psql" -h /tmp -p "$PG_PORT" -U postgres -v ON_ERROR_STOP=0 -q -f "$INIT_SQL" 2>&1 | grep -v "^$" | head -5 || true
"$PG_BIN/psql" -h /tmp -p "$PG_PORT" -U postgres -d astronomy_db -Atc "select count(*) from catalog.products"
"$PG_BIN/pg_ctl" -D "$PG_DATA" -w stop >/dev/null
echo "cluster ready: $PG_DATA"
