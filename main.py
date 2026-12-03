import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
import os
import sys

from dotenv import load_dotenv
import psycopg

DEFAULT_CSV = "products.csv"
REQUIRED_COLUMNS = ("external_id", "name", "category", "price", "stock", "updated_at")

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS products (
    id SERIAL PRIMARY KEY,
    external_id VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    category VARCHAR(100) NOT NULL,
    price NUMERIC(10, 2) NOT NULL CHECK (price >= 0),
    stock INTEGER NOT NULL CHECK (stock >= 0),
    updated_at TIMESTAMP NOT NULL,
    imported_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

UPSERT_SQL = """
INSERT INTO products (external_id, name, category, price, stock, updated_at)
VALUES (%s, %s, %s, %s, %s, %s)
ON CONFLICT (external_id) DO UPDATE SET
    name = EXCLUDED.name,
    category = EXCLUDED.category,
    price = EXCLUDED.price,
    stock = EXCLUDED.stock,
    updated_at = EXCLUDED.updated_at,
    imported_at = CURRENT_TIMESTAMP
RETURNING (xmax = 0) AS inserted;
"""


def get_db_params() -> dict:
    """Pobiera parametry połączenia z pliku .env / zmiennych środowiskowych."""
    load_dotenv()

    required = ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD")
    missing = [
        key for key in required
        if os.getenv(key) is None or (key != "DB_PASSWORD" and not os.getenv(key).strip())
    ]
    if missing:
        raise ValueError(
            f"Brak wymaganych zmiennych w pliku .env: {', '.join(missing)}. "
            "Skopiuj .env.example jako .env i uzupełnij dane."
        )

    try:
        port = int(os.getenv("DB_PORT").strip())
    except ValueError as exc:
        raise ValueError("DB_PORT musi być liczbą całkowitą.") from exc

    return {
        "host": os.getenv("DB_HOST").strip(),
        "port": port,
        "dbname": os.getenv("DB_NAME").strip(),
        "user": os.getenv("DB_USER").strip(),
        "password": os.getenv("DB_PASSWORD"),
        "connect_timeout": 5,
    }


def parse_row(row: dict) -> tuple:
    """Waliduje pojedynczy wiersz CSV i zwraca krotkę gotową do zapisu w SQL."""
    if None in row or any(row.get(col) is None for col in REQUIRED_COLUMNS):
        raise ValueError("nieprawidłowa liczba kolumn")

    external_id = row["external_id"].strip()
    name = row["name"].strip()
    category = row["category"].strip()
    if not external_id or not name or not category:
        raise ValueError("pola external_id, name i category nie mogą być puste")

    try:
        price = Decimal(row["price"].strip())
    except InvalidOperation as exc:
        raise ValueError(f"nieprawidłowa cena '{row['price']}'") from exc
    if not price.is_finite() or price < 0:
        raise ValueError(f"cena musi być >= 0 (podano '{row['price']}')")

    try:
        stock = int(row["stock"].strip())
    except ValueError as exc:
        raise ValueError(f"nieprawidłowy stan magazynowy '{row['stock']}'") from exc
    if stock < 0:
        raise ValueError(f"stan magazynowy nie może być ujemny ({stock})")

    try:
        updated_at = datetime.fromisoformat(row["updated_at"].strip())
    except ValueError as exc:
        raise ValueError(f"nieprawidłowa data '{row['updated_at']}'") from exc

    return (external_id, name, category, price.quantize(Decimal("0.01")), stock, updated_at)


def read_csv(file_path: str) -> tuple[list[tuple], int]:
    """Odczytuje plik CSV. Błędne wiersze pomija z komunikatem w konsoli."""
    records = []
    skipped = 0

    with open(file_path, mode="r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if not reader.fieldnames:
            raise ValueError("Plik CSV jest pusty lub nie zawiera nagłówka.")

        reader.fieldnames = [col.strip() for col in reader.fieldnames]
        missing = [col for col in REQUIRED_COLUMNS if col not in reader.fieldnames]
        if missing:
            raise ValueError(f"Brak wymaganych kolumn w CSV: {', '.join(missing)}")

        for line_no, row in enumerate(reader, start=2):
            try:
                records.append(parse_row(row))
            except ValueError as err:
                skipped += 1
                print(f"[UWAGA] Pominięto wiersz {line_no}: {err}")

    return records, skipped


def import_to_postgres(records: list[tuple], db_params: dict) -> tuple[int, int]:
    """Tworzy tabelę (jeśli nie istnieje) i zapisuje rekordy w jednej transakcji."""
    inserted = 0
    updated = 0

    with psycopg.connect(**db_params) as conn:
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute(CREATE_TABLE_SQL)
                for record in records:
                    cur.execute(UPSERT_SQL, record)
                    if cur.fetchone()[0]:
                        inserted += 1
                    else:
                        updated += 1

    return inserted, updated


def main() -> int:
    csv_path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_CSV
    print(f"Importowanie pliku: {csv_path}")

    try:
        db_params = get_db_params()
        records, skipped = read_csv(csv_path)

        if not records:
            print("Brak poprawnych rekordów do zapisania.")
            return 0

        inserted, updated = import_to_postgres(records, db_params)
    except FileNotFoundError:
        print(f"[BŁĄD] Nie znaleziono pliku: {csv_path}")
        return 1
    except (ValueError, UnicodeDecodeError, csv.Error) as err:
        print(f"[BŁĄD] {err}")
        return 1
    except psycopg.OperationalError as err:
        print(f"[BŁĄD] Nie udało się połączyć z PostgreSQL: {err}")
        return 1
    except psycopg.Error as err:
        print(f"[BŁĄD] Błąd zapisu do bazy danych (transakcja wycofana): {err}")
        return 1
    except Exception as err:
        print(f"[BŁĄD] Nieoczekiwany błąd: {err}")
        return 1

    print(
        f"Gotowe! Poprawne: {len(records)} | "
        f"Dodane: {inserted} | Zaktualizowane: {updated} | Pominięte: {skipped}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
