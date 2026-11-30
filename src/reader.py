"""Odczyt i walidacja pliku źródłowego CSV (System A)."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

REQUIRED_COLUMNS: tuple[str, ...] = (
    "external_id",
    "name",
    "category",
    "price",
    "stock",
    "updated_at",
)


class DataSourceError(Exception):
    """Ogólny błąd odczytu danych źródłowych."""


class CSVFormatError(DataSourceError):
    """Błąd struktury lub nagłówków pliku CSV."""


@dataclass(frozen=True)
class ProductRecord:
    """Zwalidowany rekord produktu gotowy do zapisu w bazie danych."""

    external_id: str
    name: str
    category: str
    price: Decimal
    stock: int
    updated_at: datetime


@dataclass(frozen=True)
class RowError:
    """Informacja o pojedynczym błędnym wierszu CSV."""

    line_number: int
    message: str
    raw_row: dict[str, Any]


@dataclass(frozen=True)
class ReadResult:
    """Wynik odczytu pliku źródłowego CSV."""

    records: list[ProductRecord]
    errors: list[RowError]
    total_rows: int


def _parse_row(row: dict[str | None, Any]) -> ProductRecord:
    """Waliduje i konwertuje pojedynczy wiersz słownikowy na ProductRecord."""
    if None in row:
        raise ValueError("Wiersz zawiera nadmiarowe kolumny względem nagłówka CSV.")

    if any(row.get(col) is None for col in REQUIRED_COLUMNS):
        raise ValueError("Wiersz ma zbyt mało kolumn względem nagłówka CSV.")

    external_id = str(row["external_id"]).strip()
    name = str(row["name"]).strip()
    category = str(row["category"]).strip()

    if not external_id:
        raise ValueError("Pole 'external_id' nie może być puste.")
    if not name:
        raise ValueError("Pole 'name' nie może być puste.")
    if not category:
        raise ValueError("Pole 'category' nie może być puste.")

    raw_price = str(row["price"]).strip()
    try:
        price = Decimal(raw_price)
    except InvalidOperation as exc:
        raise ValueError(f"Nieprawidłowa cena '{raw_price}' (oczekiwano liczby dziesiętnej).") from exc

    if not price.is_finite() or price < Decimal("0"):
        raise ValueError(f"Cena '{raw_price}' nie może być ujemna ani nieliczbowa.")

    raw_stock = str(row["stock"]).strip()
    try:
        stock = int(raw_stock)
    except ValueError as exc:
        raise ValueError(f"Nieprawidłowy stan magazynowy '{raw_stock}' (oczekiwano liczby całkowitej).") from exc

    if stock < 0:
        raise ValueError(f"Stan magazynowy '{stock}' nie może być ujemny.")

    raw_updated_at = str(row["updated_at"]).strip()
    try:
        updated_at = datetime.fromisoformat(raw_updated_at)
    except ValueError as exc:
        raise ValueError(
            f"Nieprawidłowa data '{raw_updated_at}' (oczekiwano formatu YYYY-MM-DD HH:MM:SS)."
        ) from exc

    return ProductRecord(
        external_id=external_id,
        name=name,
        category=category,
        price=price.quantize(Decimal("0.01")),
        stock=stock,
        updated_at=updated_at,
    )


def read_products_csv(file_path: Path) -> ReadResult:
    """Odczytuje plik CSV i zwraca listę poprawnych rekordów oraz napotkane błędy wierszy."""
    if not file_path.exists():
        raise DataSourceError(f"Plik źródłowy nie istnieje: {file_path}")
    if not file_path.is_file():
        raise DataSourceError(f"Podana ścieżka nie jest plikiem: {file_path}")

    records: list[ProductRecord] = []
    errors: list[RowError] = []
    total_rows = 0

    try:
        with file_path.open(mode="r", encoding="utf-8-sig", newline="") as csv_file:
            reader = csv.DictReader(csv_file)

            if not reader.fieldnames:
                raise CSVFormatError(f"Plik CSV jest pusty lub nie zawiera nagłówka: {file_path}")

            normalized_headers = [header.strip() for header in reader.fieldnames]
            reader.fieldnames = normalized_headers

            missing_columns = [col for col in REQUIRED_COLUMNS if col not in normalized_headers]
            if missing_columns:
                missing_str = ", ".join(missing_columns)
                raise CSVFormatError(
                    f"Brak wymaganych kolumn w pliku CSV: {missing_str}."
                )

            for line_number, raw_row in enumerate(reader, start=2):
                total_rows += 1
                try:
                    records.append(_parse_row(raw_row))
                except ValueError as exc:
                    errors.append(
                        RowError(
                            line_number=line_number,
                            message=str(exc),
                            raw_row=dict(raw_row),
                        )
                    )
    except PermissionError as exc:
        raise DataSourceError(f"Brak uprawnień do odczytu pliku: {file_path}") from exc
    except UnicodeDecodeError as exc:
        raise CSVFormatError(
            f"Błąd kodowania pliku {file_path}. Upewnij się, że plik jest zapisany w UTF-8."
        ) from exc
    except csv.Error as exc:
        raise CSVFormatError(f"Błąd parsowania pliku CSV ({file_path}): {exc}") from exc
    except OSError as exc:
        raise DataSourceError(f"Błąd wejścia/wyjścia podczas odczytu pliku {file_path}: {exc}") from exc

    return ReadResult(records=records, errors=errors, total_rows=total_rows)
