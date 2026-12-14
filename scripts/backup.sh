#!/bin/sh
# Output contains encrypted application data plus credential hashes. Protect the directory.
set -eu
umask 077
BAE_BACKUP_DIR=${1:?Podaj katalog docelowy poza publicznym katalogiem WWW}
mkdir -p "$BAE_BACKUP_DIR"
PART=$(mktemp "$BAE_BACKUP_DIR/.bae-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX")
BAE_BACKUP_PATH="$BAE_BACKUP_DIR/$(basename "$PART" | sed 's/^\.//').dump"
trap 'rm -f "$PART"' EXIT
trap 'exit 1' HUP INT TERM
docker compose exec -T db pg_dump -U bae -d bae -Fc > "$PART"
test -s "$PART"
docker compose exec -T db pg_restore --list < "$PART" >/dev/null
mv "$PART" "$BAE_BACKUP_PATH"
trap - EXIT
sha256sum "$BAE_BACKUP_PATH"
printf 'Zapisano sprawdzony strukturalnie dump: %s\nZachowaj osobno zaszyfrowaną kopię katalogu secrets.\n' "$BAE_BACKUP_PATH"
