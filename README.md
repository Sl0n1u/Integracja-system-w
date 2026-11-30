# Integracja systemów — Jednokierunkowy import CSV → PostgreSQL (Ocena 3.0)

Proste rozwiązanie integrujące dwa niezależne systemy: **system plikowy (CSV)** jako źródło danych oraz relacyjną bazę danych **PostgreSQL** jako system docelowy.

## Schemat działania

```text
System A (plik CSV)  ──►  Skrypt importujący (Python)  ──►  System B (PostgreSQL)
                          • odczyt UTF-8
                          • walidacja kolumn i typów
                          • obsługa wyjątków
                          • zapis transakcyjny (UPSERT)
```

Skrypt odczytuje listę produktów z pliku CSV, waliduje poprawność każdego wiersza (pomijając błędne rekordy z czytelnym komunikatem w konsoli), a następnie zapisuje poprawne dane w tabeli `products` bazy PostgreSQL w ramach jednej transakcji (`INSERT ... ON CONFLICT DO UPDATE`). Dzięki temu wielokrotne uruchomienie skryptu bezpiecznie aktualizuje istniejące rekordy zamiast generować błędy duplikatów.

---

## Wymagania wstępne

- **Python 3.11+**
- **PostgreSQL** (uruchomiona usługa lokalna, domyślnie `localhost:5432`)

---

## Struktura projektu

```text
.
├── data/
│   ├── source_data.csv        # Przykładowe poprawne dane wejściowe (12 produktów)
│   └── invalid_sample.csv     # Plik testowy z celowymi błędami w wybranych wierszach
├── sql/
│   └── schema.sql             # Definicja tabeli docelowej products
├── src/
│   ├── config.py              # Wczytywanie i walidacja konfiguracji z .env
│   ├── reader.py              # Odczyt CSV i walidacja rekordów
│   ├── database.py            # Połączenie z PostgreSQL i zapis transakcyjny
│   └── importer.py            # Orkiestracja jednokierunkowego przepływu danych
├── main.py                    # Punkt startowy CLI
├── requirements.txt           # Zależności projektu
├── .env.example               # Szablon konfiguracji połączenia z bazą
└── README.md                  # Dokumentacja projektu
```

---

## Instrukcja uruchomienia krok po kroku

### 1. Przygotowanie bazy danych PostgreSQL

Utwórz docelową bazę danych `integration_db` (np. w pgAdmin lub przez `psql`):

```sql
CREATE DATABASE integration_db;
```

Schemat tabeli znajduje się w pliku `sql/schema.sql`. Możesz go wykonać ręcznie w bazie lub automatycznie podczas pierwszego uruchomienia skryptu za pomocą flagi `--init-schema`.

### 2. Konfiguracja połączenia (`.env`)

Skopiuj plik `.env.example` jako `.env` i uzupełnij dane dostępowe do lokalnego PostgreSQL:

```powershell
Copy-Item .env.example .env
```

Domyślne parametry:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=integration_db
DB_USER=postgres
DB_PASSWORD=postgres
```

### 3. Środowisko wirtualne i instalacja zależności

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 4. Uruchomienie importu

Pierwsze uruchomienie (z automatycznym utworzeniem tabeli `products`):

```powershell
python main.py --init-schema
```

Kolejne uruchomienia na domyślnym pliku `data/source_data.csv`:

```powershell
python main.py
```

Import wskazanego pliku CSV:

```powershell
python main.py --file data/invalid_sample.csv
```

---

## Format danych wejściowych (CSV)

Plik CSV musi być zakodowany w **UTF-8** i zawierać następujące kolumny nagłówkowe:

| Kolumna | Typ | Opis |
| :--- | :--- | :--- |
| `external_id` | tekst (unikalny) | Zewnętrzny identyfikator produktu (np. `PRD-001`) |
| `name` | tekst | Nazwa produktu (niepusta) |
| `category` | tekst | Kategoria produktu (niepusta) |
| `price` | liczba dziesiętna (`>= 0`) | Cena produktu z kropką dziesiętną (np. `449.00`) |
| `stock` | liczba całkowita (`>= 0`) | Stan magazynowy |
| `updated_at` | znacznik czasu | Data aktualizacji w formacie `YYYY-MM-DD HH:MM:SS` |

---

## Obsługa wyjątków i niezawodność

Skrypt obsługuje kluczowe sytuacje błędne bez przerywania działania nieczytelnym śladem stosu:

1. **Brak konfiguracji (`ConfigError`)** — informacja o brakujących zmiennych w `.env` lub błędnym porcie.
2. **Brak pliku lub uprawnień (`DataSourceError`)** — czytelny komunikat przy nieistniejącej ścieżce.
3. **Błędna struktura CSV (`CSVFormatError`)** — wykrywanie pustego pliku, złego kodowania lub brakujących kolumn.
4. **Błędne rekordy w pliku CSV** — walidacja każdego wiersza osobno (np. tekst zamiast ceny, ujemny stan magazynowy, pusta nazwa); wadliwe wiersze są logowane z numerem linii i pomijane, a poprawne trafiają do bazy.
5. **Błąd połączenia z PostgreSQL (`DatabaseConnectionError`)** — jasny komunikat w przypadku błędnego hasła, nazwy bazy lub zatrzymanej usługi.
6. **Błąd zapisu SQL (`DatabaseWriteError`)** — zapis odbywa się w transakcji (`with conn.transaction()`), co gwarantuje automatyczny `ROLLBACK` w razie awarii i brak częściowo zapisanych danych.

---

## Przykładowa weryfikacja w bazie danych

Sprawdzenie zaimportowanych rekordów z poziomu `psql`:

```sql
SELECT external_id, name, category, price, stock, updated_at, imported_at
FROM products
ORDER BY external_id;
```
