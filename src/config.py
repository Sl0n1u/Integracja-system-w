"""Wczytywanie i walidacja konfiguracji połączenia z bazą PostgreSQL."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv


class ConfigError(Exception):
    """Wyjątek zgłaszany przy brakującej lub błędnej konfiguracji."""


@dataclass(frozen=True)
class DatabaseConfig:
    """Parametry połączenia z bazą danych PostgreSQL."""

    host: str
    port: int
    dbname: str
    user: str
    password: str


def load_db_config(env_path: Path | None = None) -> DatabaseConfig:
    """Wczytuje konfigurację bazy z pliku .env oraz zmiennych środowiskowych."""
    if env_path is not None:
        if not env_path.is_file():
            raise ConfigError(f"Nie znaleziono pliku konfiguracyjnego: {env_path}")
        load_dotenv(dotenv_path=env_path, override=False)
    else:
        load_dotenv(override=False)

    required_non_empty = ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER")
    missing = [key for key in required_non_empty if not os.getenv(key, "").strip()]
    if os.getenv("DB_PASSWORD") is None:
        missing.append("DB_PASSWORD")

    if missing:
        missing_str = ", ".join(missing)
        raise ConfigError(
            f"Brak wymaganych zmiennych konfiguracyjnych: {missing_str}. "
            "Skopiuj plik .env.example jako .env i uzupełnij dane dostępowe."
        )

    raw_port = os.getenv("DB_PORT", "").strip()
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise ConfigError(
            f"Nieprawidłowy numer portu DB_PORT='{raw_port}'. Oczekiwano liczby całkowitej."
        ) from exc

    if not (1 <= port <= 65535):
        raise ConfigError(f"Numer portu DB_PORT={port} musi mieścić się w zakresie 1-65535.")

    return DatabaseConfig(
        host=os.getenv("DB_HOST", "").strip(),
        port=port,
        dbname=os.getenv("DB_NAME", "").strip(),
        user=os.getenv("DB_USER", "").strip(),
        password=os.getenv("DB_PASSWORD", ""),
    )
