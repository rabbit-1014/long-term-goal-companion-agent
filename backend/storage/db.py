from pathlib import Path
import sqlite3


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_DB_PATH = DEFAULT_DATA_DIR / "app.db"


def resolve_db_path(db_path: str | Path | None = None) -> Path | str:
    """Resolve SQLite（轻量数据库）path without creating files on import."""
    if db_path is None:
        return DEFAULT_DB_PATH
    if str(db_path) == ":memory:":
        return ":memory:"
    return Path(db_path)


def get_db_connection(db_path: str | Path | None = None) -> sqlite3.Connection:
    """Open a SQLite（轻量数据库）connection for app or temporary test paths."""
    resolved_path = resolve_db_path(db_path)
    if resolved_path != ":memory:":
        Path(resolved_path).parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(resolved_path)
    connection.row_factory = sqlite3.Row
    return connection
