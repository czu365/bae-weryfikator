# Historia zmian

## 0.2.2 — 2026-12-14 (beta)

- W metodzie adresowej niepotwierdzone aktualne dane adresowe wymagają ręcznej oceny, bez automatycznego przypisania wyniku found.
- Nie kasujemy wstrzymanych zadań z jeszcze aktywną dzierżawą wyszukiwania; retencja ponownie weryfikuje stan pod blokadą zadania.
- Pierwsza aktywacja MFA wymaga jednorazowego kodu (15 min) wydawanego przez administratora, bez zmiany już aktywnego MFA.
- Zaufanie do adresu klienta tylko od skonfigurowanego proxy; Caddy nadpisuje X-Forwarded-For.
- Naprawa obrazu testów, konfiguracji ścieżki kontraktu i migracji SQLite przy obecnym haśle PostgreSQL.
- Rotacja logów kontenerów, ograniczenie kontekstu budowania, maskowanie parametrów SQL w wyjątkach, bezpieczniejszy backup i odtwarzanie.
- Testy regresji, instrukcja aktualizacji, licencja AGPL-3.0-only dla kodu projektu, zasady raportowania podatności.
- Brak nowych migracji schematu. Zachowaj istniejące dane, konfigurację i sekrety. Nie uruchamiaj generatora sekretów podczas aktualizacji.

## 0.2.1

- Weryfikacja pojedyncza i masowa, audyt sprawdzeń oraz eksportów, role, TOTP i kolejka trwała.
