# Integracja systemów — Import CSV → PostgreSQL (Ocena 3.0)

Prosty skrypt w Pythonie realizujący jednokierunkowy transfer danych z pliku CSV (`products.csv`) do relacyjnej bazy danych PostgreSQL (tabela `products`).

## Pliki w projekcie

- `main.py` — skrypt wczytujący dane z CSV, walidujący wiersze i zapisujący je w PostgreSQL (z automatycznym utworzeniem tabeli i obsługą aktualizacji `ON CONFLICT DO UPDATE`).
- `products.csv` — początkowy plik wejściowy (12 produktów spożywczych).
- `products2.csv` — drugi plik wejściowy do demonstracji aktualizacji cen i stanów magazynowych, dodania nowego produktu (`PRD-013`) oraz obsługi błędów walidacji (1 nieprawidłowa cena, 1 nieprawidłowy stan magazynowy).
- `.env.example` — szablon konfiguracji połączenia z bazą danych.
- `requirements.txt` — wymagane biblioteki (`psycopg`, `python-dotenv`).

## Wymagania

- Python 3.11+
- Lokalny serwer PostgreSQL z utworzoną bazą danych (np. `CREATE DATABASE integration_db;`)

## Uruchomienie

1. Skopiuj plik konfiguracyjny i uzupełnij dane dostępowe do bazy:
   ```powershell
   Copy-Item .env.example .env
   ```

2. Utwórz środowisko wirtualne i zainstaluj zależności:
   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. Uruchom import domyślnego pliku `products.csv`:
   ```powershell
   python main.py
   ```
   Opcjonalnie możesz podać ścieżkę do innego pliku CSV (np. w celu aktualizacji danych i przetestowania obsługi błędów):
   ```powershell
   python main.py products2.csv
   ```

## Walidacja i obsługa błędów

- Skrypt sprawdza obecność wymaganych kolumn (`external_id`, `name`, `category`, `price`, `stock`, `updated_at`) oraz poprawność typów w każdym wierszu.
- Błędne wiersze są pomijane z komunikatem w konsoli, a poprawne trafiają do bazy w ramach jednej transakcji (w razie błędu zapisu następuje wycofanie zmian).
- Obsługiwane są również błędy konfiguracji `.env`, brak pliku źródłowego oraz problemy z połączeniem do PostgreSQL.
