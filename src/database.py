"""Warstwa komunikacji i zapisu transakcyjnego w bazie PostgreSQL (System B)."""

from __future__ import annotations

from pathlib import Path

import psycopg

from src.config import DatabaseConfig
from src.reader import ProductRecord


class DatabaseConnectionError(Exception):
    """Błąd nawiązania połączenia z serwerem PostgreSQL."""


class DatabaseWriteError(Exception):
    """Błąd wykonywania zapytań lub zapisu danych w PostgreSQL."""


UPSERT_PRODUCT_SQL = """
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


class ProductRepository:
    """Repozytorium obsługujące zapis produktów w PostgreSQL."""

    def __init__(self, config: DatabaseConfig) -> None:
        self._config = config
        self._conn: psycopg.Connection | None = None

    def __enter__(self) -> ProductRepository:
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def connect(self) -> None:
        """Nawiązuje połączenie z bazą PostgreSQL."""
        try:
            self._conn = psycopg.connect(
                host=self._config.host,
                port=self._config.port,
                dbname=self._config.dbname,
                user=self._config.user,
                password=self._config.password,
                connect_timeout=5,
            )
        except psycopg.OperationalError as exc:
            raise DatabaseConnectionError(
                f"Nie udało się połączyć z bazą PostgreSQL "
                f"({self._config.user}@{self._config.host}:{self._config.port}/{self._config.dbname}). "
                f"Sprawdź, czy usługa działa oraz czy dane w .env są poprawne. Szczegóły: {exc}"
            ) from exc
        except psycopg.Error as exc:
            raise DatabaseConnectionError(f"Błąd połączenia z bazą danych: {exc}") from exc

    def close(self) -> None:
        """Zamyka aktywne połączenie z bazą danych."""
        if self._conn is not None and not self._conn.closed:
            self._conn.close()
        self._conn = None

    def _require_connection(self) -> psycopg.Connection:
        if self._conn is None or self._conn.closed:
            raise DatabaseConnectionError("Brak aktywnego połączenia z bazą danych.")
        return self._conn

    def init_schema(self, schema_path: Path) -> None:
        """Tworzy strukturę tabeli na podstawie pliku SQL."""
        conn = self._require_connection()
        if not schema_path.is_file():
            raise DatabaseWriteError(f"Nie znaleziono pliku schematu SQL: {schema_path}")

        try:
            schema_sql = schema_path.read_text(encoding="utf-8")
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute(schema_sql)
        except (OSError, psycopg.Error) as exc:
            raise DatabaseWriteError(f"Nie udało się zainicjalizować schematu tabeli: {exc}") from exc

    def upsert_products(self, records: list[ProductRecord]) -> tuple[int, int]:
        """Zapisuje listę produktów w jednej transakcji (INSERT lub UPDATE przy konflikcie).

        Zwraca krotkę: (liczba_dodanych, liczba_zaktualizowanych).
        """
        conn = self._require_connection()
        if not records:
            return (0, 0)

        inserted_count = 0
        updated_count = 0

        try:
            with conn.transaction():
                with conn.cursor() as cur:
                    for record in records:
                        cur.execute(
                            UPSERT_PRODUCT_SQL,
                            (
                                record.external_id,
                                record.name,
                                record.category,
                                record.price,
                                record.stock,
                                record.updated_at,
                            ),
                        )
                        row = cur.fetchone()
                        if row and row[0]:
                            inserted_count += 1
                        else:
                            updated_count += 1
        except psycopg.Error as exc:
            raise DatabaseWriteError(
                f"Błąd zapisu danych do bazy PostgreSQL (transakcja została wycofana): {exc}"
            ) from exc

        return (inserted_count, updated_count)
