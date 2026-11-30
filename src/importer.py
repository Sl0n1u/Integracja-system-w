"""Główna logika jednokierunkowego przepływu danych CSV -> PostgreSQL."""

from __future__ import annotations

from dataclasses import dataclass
import logging
from pathlib import Path

from src.config import DatabaseConfig
from src.database import ProductRepository
from src.reader import RowError, read_products_csv

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ImportSummary:
    """Podsumowanie pojedynczego uruchomienia importu."""

    source_file: Path
    total_rows: int
    valid_rows: int
    inserted_rows: int
    updated_rows: int
    row_errors: list[RowError]


def run_import(
    csv_path: Path,
    db_config: DatabaseConfig,
    init_schema_path: Path | None = None,
) -> ImportSummary:
    """Wykonuje jednokierunkowy import produktów z pliku CSV do bazy PostgreSQL."""
    logger.info("Rozpoczynam odczyt pliku źródłowego: %s", csv_path)
    read_result = read_products_csv(csv_path)

    for error in read_result.errors:
        logger.warning("Pominięto wiersz %d: %s", error.line_number, error.message)

    logger.info(
        "Odczyt zakończony. Wiersze ogółem: %d, poprawne: %d, błędne: %d.",
        read_result.total_rows,
        len(read_result.records),
        len(read_result.errors),
    )

    with ProductRepository(db_config) as repository:
        if init_schema_path is not None:
            logger.info("Inicjalizuję schemat tabeli z pliku: %s", init_schema_path)
            repository.init_schema(init_schema_path)

        if not read_result.records:
            logger.warning("Brak poprawnych rekordów do zapisania w bazie danych.")
            return ImportSummary(
                source_file=csv_path,
                total_rows=read_result.total_rows,
                valid_rows=0,
                inserted_rows=0,
                updated_rows=0,
                row_errors=read_result.errors,
            )

        logger.info(
            "Zapisuję %d poprawnych rekordów do bazy PostgreSQL (%s:%d/%s)...",
            len(read_result.records),
            db_config.host,
            db_config.port,
            db_config.dbname,
        )
        inserted_rows, updated_rows = repository.upsert_products(read_result.records)

    logger.info(
        "Import zakończony pomyślnie. Dodano: %d, zaktualizowano: %d.",
        inserted_rows,
        updated_rows,
    )

    return ImportSummary(
        source_file=csv_path,
        total_rows=read_result.total_rows,
        valid_rows=len(read_result.records),
        inserted_rows=inserted_rows,
        updated_rows=updated_rows,
        row_errors=read_result.errors,
    )
