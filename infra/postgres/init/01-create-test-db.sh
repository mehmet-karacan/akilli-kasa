#!/bin/sh
set -eu

case "${POSTGRES_TEST_DB:?POSTGRES_TEST_DB zorunludur}" in
  *[!a-zA-Z0-9_]*)
    echo "POSTGRES_TEST_DB yalniz harf, rakam ve alt cizgi icerebilir" >&2
    exit 1
    ;;
esac

if ! psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --tuples-only \
  --command "SELECT 1 FROM pg_database WHERE datname = '$POSTGRES_TEST_DB'" | grep -q 1; then
  createdb --username "$POSTGRES_USER" "$POSTGRES_TEST_DB"
fi
