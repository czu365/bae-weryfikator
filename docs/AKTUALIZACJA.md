# Aktualizacja 0.2.1 → 0.2.2

**Nie wykonuj docker compose down -v, nie inicjalizuj sekretów, nie rozpakowuj paczki bezpośrednio na istniejące pliki.** Wersja 0.2.2 nie dodaje migracji bazy.

1. Ustal istniejący katalog z compose.yaml, .env i secrets/. Zrób osobną zaszyfrowaną kopię sekretów oraz konfiguracji. Zweryfikuj miejsce na dysku i dostęp do rejestrów obrazów.
2. Rozpakuj dedykowaną paczkę aktualizacyjną poza katalogiem aplikacji.
3. Uruchom kontrolę (bez zmian):
   `python3 upgrade.py --target /ścieżka/do/bae-weryfikator --check`
4. Jeśli kontrola jest poprawna, w oknie serwisowym:
   `python3 upgrade.py --target /ścieżka/do/bae-weryfikator --apply`
5. Skrypt kopiuje pliki z kontrolą SHA-256, buduje obrazy, zatrzymuje web/worker/api, tworzy dump PostgreSQL, uruchamia migracje kontrolne i API oraz odtwarza stan uruchomienia workera. Nie usuwa wolumenów i nie zmienia .env ani secrets/.
6. Sprawdź `docker compose ps -a`, wersję 0.2.2 w interfejsie, logowanie MFA i połączenie INT/PROD. Upewnij się, że konfiguracja BAE i zadania są zachowane. Sprawdź zaufany HTTPS z komputera urzędu.

Jeśli pracujesz z własnym projektem Compose (-p), podaj `--project-name NAZWA`. Skrypt odmawia automatycznej podmiany lokalnie zmienionych plików i instalacji z override Compose. Nie omijaj tej kontroli; połącz zmiany ręcznie po przeglądzie różnic i zachowaj własne ustawienia.

W razie awarii skrypt podejmuje próbę odtworzenia poprzednich plików i usług, bez odtwarzania bazy ani cofania przetworzonych zapytań. Kopie plików i dump pozostają w katalogu backups/upgrade-*. Jeżeli rollback również się nie powiedzie, zatrzymaj przetwarzanie, sprawdź logi i przywróć pliki ze snapshots; nie odtwarzaj dumpa na istniejącej bazie. Działający worker może wznowić oczekujące zadania po udanej aktualizacji; wstrzymaj je wcześniej w UI, jeśli nie chcesz wysyłać zapytań podczas testu.

Dotychczasowe aktywne MFA pozostaje ważne. Konta bez MFA wymagają kodu z panelu Administracja → Użytkownicy → Wydaj kod lub `docker compose exec api python -m app.cli issue-activation LOGIN`. Żadnych rzeczywistych połączeń BAE nie testuje skrypt.
