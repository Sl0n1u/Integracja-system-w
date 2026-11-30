"""Punkt startowy CLI dla skryptu integrującego CSV -> PostgreSQL."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
import sys

from src.config import ConfigError, load_db_config
from src.database import DatabaseConnectionError, DatabaseWriteError
from src.importer import ImportSummary, run_import
from src.reader import DataSourceError

DEFAULT_CSV_PATH = Path("data/source_data.csv")
DEFAULT_SCHEMA_PATH = Path("sql/schema.sql")


def configure_logging() -> None:
    """Konfiguruje czytelny format logów w konsoli."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parsuje argumenty linii poleceń."""
    parser = argparse.ArgumentParser(
        description="Jednokierunkowy importer danych z pliku CSV do bazy PostgreSQL."
    )
    parser.add_argument(
        "-f",
        "--file",
        type=Path,
        default=DEFAULT_CSV_PATH,
        help=f"Ścieżka do pliku źródłowego CSV (domyślnie: {DEFAULT_CSV_PATH}).",
    )
    parser.add_argument(
        "--env",
        type=Path,
        default=None,
        help="Opcjonalna ścieżka do pliku .env z konfiguracją bazy.",
    )
    parser.add_argument(
        "--init-schema",
        action="store_true",
        help=f"Utwórz tabelę docelową z pliku {DEFAULT_SCHEMA_PATH}, jeśli nie istnieje.",
    )
    return parser.parse_args(argv)


def print_summary(summary: ImportSummary) -> None:
    """Wypisuje czytelne podsumowanie zakończonego importu."""
    print("\n" + "=" * 54)
    print("PODSUMOWANIE IMPORTU (CSV -> PostgreSQL)")
    print("=" * 54)
    print(f"Plik źródłowy       : {summary.source_file}")
    print(f"Odczytane wiersze   : {summary.total_rows}")
    print(f"Poprawne rekordy    : {summary.valid_rows}")
    print(f"Dodane do bazy      : {summary.inserted_rows}")
    print(f"Zaktualizowane      : {summary.updated_rows}")
    print(f"Pominięte (błędy)   : {len(summary.row_errors)}")
    print("=" * 54)


def main(argv: list[str] | None = None) -> int:
    """Główna funkcja aplikacji zwracająca kod wyjścia procesu."""
    configure_logging()
    args = parse_args(argv)

    try:
        db_config = load_db_config(env_path=args.env)
        schema_path = DEFAULT_SCHEMA_PATH if args.init_schema else None
        summary = run_import(
            csv_path=args.file,
            db_config=db_config,
            init_schema_path=schema_path,
        )
    except ConfigError as exc:
        logging.error("Błąd konfiguracji: %s", exc)
        return 1
    except DataSourceError as exc:
        logging.error("Błąd danych źródłowych: %s", exc)
        return 1
    except DatabaseConnectionError as exc:
        logging.error("Błąd połączenia z bazą: %s", exc)
        return 1
    except DatabaseWriteError as exc:
        logging.error("Błąd zapisu do bazy: %s", exc)
        return 1
    except Exception as exc:  # noqa: BLE001
        logging.error("Nieoczekiwany błąd krytyczny: %s", exc)
        return 1

    print_summary(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
