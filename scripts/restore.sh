#!/bin/sh
# Restore only into a separate, EMPTY instance. Restore keys first.
set -eu
BAE_DUMP_FILE=${1:?Podaj plik kopii pg_dump}
test -s "$BAE_DUMP_FILE"
RUNNING=$(docker compose ps --status running --services)
if printf '%s\n' "$RUNNING" | grep -Eq '^(web|api|worker|migrate)$'; then
  printf 'Zatrzymaj web, api, worker i migrate. Odtwarzaj na osobnej instancji.\n' >&2; exit 1
fi
docker compose exec -T db pg_restore --list < "$BAE_DUMP_FILE" >/dev/null
BAE_TABLE_COUNT=$(docker compose exec -T db psql -U bae -d bae -Atc "SELECT count(*) FROM information_schema.tables WHERE table_schema='public'")
if [ "$BAE_TABLE_COUNT" != 0 ]; then
  printf 'Baza nie jest pusta. Odtwarzaj na osobnej instancji; istniejąca baza pozostaje bez zmian.\n' >&2; exit 1
fi
docker compose exec -T db pg_restore -U bae -d bae --no-owner --single-transaction --exit-on-error < "$BAE_DUMP_FILE"
printf 'Odtworzono bazę. Nie uruchamiaj workera przed weryfikacją kluczy, środowiska i stanu kolejki.\n'
