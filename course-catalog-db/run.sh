#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

# libpq reads PGHOST, PGPORT, PGUSER, PGDATABASE and PGPASSFILE.
export PGHOST="${PGHOST:-localhost}"
export PGPORT="${PGPORT:-5432}"
export PGUSER="${PGUSER:-catalog_app}"
export PGDATABASE="${PGDATABASE:-course_catalog}"
psql_bin="${PSQL_BIN:-psql}"
if [[ "${1:-help}" =~ ^(reset|queries|verify)$ ]]; then
  if ! command -v "$psql_bin" >/dev/null 2>&1; then
    echo 'psql не найден. Укажите полный путь через PSQL_BIN.' >&2
    exit 1
  fi
fi

case "${1:-help}" in
  reset)
    # Explicit reset: schema.sql removes the existing teaching tables.
    "$psql_bin" -X -v ON_ERROR_STOP=1 -f schema.sql -f seed.sql -f verify.sql
    ;;
  queries)
    "$psql_bin" -X -v ON_ERROR_STOP=1 -f queries.sql
    ;;
  verify)
    "$psql_bin" -X -v ON_ERROR_STOP=1 -f verify.sql
    ;;
  *)
    echo 'Использование: bash run.sh {reset|queries|verify}'
    echo 'reset удаляет таблицы, создаёт схему, загружает данные и проверяет результат.'
    echo 'queries выполняет примеры запросов; verify проверяет исходные учебные данные.'
    ;;
esac
