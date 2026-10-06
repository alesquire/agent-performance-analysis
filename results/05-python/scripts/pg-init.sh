#!/usr/bin/env bash
# Creates the benchmark PostgreSQL cluster once (as user al): initdb, role/database petclinic, and
# spring-petclinic-rest's db/postgres/schema.sql + data.sql (copied to petclinic-py/db). Runs never write to it
# (read-only mix), so the cluster is reused by every run.
#   pg-init.sh [--force]
set -euo pipefail
source "$(dirname "$0")/bench.env"
if [[ -d $PG_DATA && ${1:-} != --force ]]; then echo "cluster exists: $PG_DATA"; exit 0; fi
rm -rf "$PG_DATA"
"$PG_BIN/initdb" -D "$PG_DATA" -U postgres --auth=trust -E UTF8 --locale=C.UTF-8 >/dev/null
# shellcheck disable=SC2086
"$PG_BIN/pg_ctl" -D "$PG_DATA" -o "$PG_OPTS" -w -l "$PG_DATA/init.log" start >/dev/null
psql() { "$PG_BIN/psql" -h /tmp -p "$PG_PORT" -v ON_ERROR_STOP=1 -q "$@"; }
psql -U postgres -c "CREATE ROLE petclinic LOGIN PASSWORD 'petclinic'" -c "CREATE DATABASE petclinic OWNER petclinic"
psql -U petclinic -d petclinic -f "$SRC_REPO/db/schema.sql" -f "$SRC_REPO/db/data.sql"
psql -U petclinic -d petclinic -Atc "select (select count(*) from owners), (select count(*) from pets), (select count(*) from visits), (select count(*) from vets)"
"$PG_BIN/pg_ctl" -D "$PG_DATA" -w stop >/dev/null
echo "cluster ready: $PG_DATA"
