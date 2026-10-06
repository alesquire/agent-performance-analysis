#!/usr/bin/env bash
# Task 05 toolchain for the benchmark VM (profile "py" of the wsl-bench-env skill). Run as root, needs internet
# (host networkingMode=mirrored). Idempotent.
#   PostgreSQL 18 (PGDG apt, as task 04)  -> packaged cluster disabled; the benchmark starts its own
#   uv + CPython 3.14 (python-build-standalone, newest version the OTel instrumentations support)
#   The application's virtual environments are built by 01-build-app.sh (also needs internet).
set -euo pipefail
PG_MAJOR=${PG_MAJOR:-18}
PY_VERSION=${PY_VERSION:-3.14}
BENCH_USER=al
export DEBIAN_FRONTEND=noninteractive

apt-get install -y -qq build-essential >/dev/null

# --- PostgreSQL ---------------------------------------------------------------------------------
if ! dpkg -s "postgresql-$PG_MAJOR" >/dev/null 2>&1; then
  install -d /usr/share/postgresql-common/pgdg
  curl -fsSL -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc https://www.postgresql.org/media/keys/ACCC4CF8.asc
  echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt noble-pgdg main" \
    > /etc/apt/sources.list.d/pgdg.list
  apt-get update -qq && apt-get install -y -qq "postgresql-$PG_MAJOR" >/dev/null
fi
systemctl disable --now postgresql >/dev/null 2>&1 || true

# --- uv + Python --------------------------------------------------------------------------------
if ! command -v uv >/dev/null; then
  curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin UV_NO_MODIFY_PATH=1 sh >/dev/null
fi
mkdir -p /opt/perf/python /opt/perf/src && chown -R "$BENCH_USER:$BENCH_USER" /opt/perf
# Interpreters in a shared, fixed place (not ~/.local) so every unit and user finds the same one.
UV_PYTHON_INSTALL_DIR=/opt/perf/python uv python install "$PY_VERSION" >/dev/null
chown -R "$BENCH_USER:$BENCH_USER" /opt/perf/python
PY=$(UV_PYTHON_INSTALL_DIR=/opt/perf/python uv python find --managed-python "$PY_VERSION")
echo "toolchain: $(uv --version); $PY ($("$PY" --version)); postgres $(/usr/lib/postgresql/$PG_MAJOR/bin/postgres --version)"
