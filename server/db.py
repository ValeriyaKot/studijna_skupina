
import bcrypt
import duckdb
from pathlib import Path


DB_PATH = Path(__file__).resolve().parent.parent / "studijna_skupina.duckdb"

DEFAULT_ADMIN_MENO = "Admin"
DEFAULT_ADMIN_EMAIL = "admin@studijna.sk"
DEFAULT_ADMIN_HESLO = "admin123"


def get_connection():
    return duckdb.connect(str(DB_PATH))


def create_tables():
    con = get_connection()
    try:
        con.execute("""
            CREATE TABLE IF NOT EXISTS pouzivatelia (
                id INTEGER PRIMARY KEY,
                meno VARCHAR NOT NULL,
                email VARCHAR UNIQUE NOT NULL,
                heslo_hash VARCHAR NOT NULL,
                rola VARCHAR DEFAULT 'clen'
            )
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS skupiny (
                id INTEGER PRIMARY KEY,
                nazov VARCHAR NOT NULL,
                popis VARCHAR,
                vytvoril_id INTEGER
            )
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS clenovia_skupin (
                pouzivatel_id INTEGER,
                skupina_id INTEGER,
                PRIMARY KEY (pouzivatel_id, skupina_id)
            )
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS ulohy (
                id INTEGER PRIMARY KEY,
                skupina_id INTEGER NOT NULL,
                nazov VARCHAR NOT NULL,
                popis VARCHAR,
                stav VARCHAR DEFAULT 'OPEN',
                termin DATE,
                priradeny_id INTEGER
            )
        """)

        con.execute("""
            ALTER TABLE ulohy
            ADD COLUMN IF NOT EXISTS priradeny_id INTEGER
        """)
    finally:
        con.close()


def ensure_default_admin():
    con = get_connection()
    try:
        admin_count = con.execute(
            "SELECT COUNT(*) FROM pouzivatelia WHERE rola = ?",
            ["admin"]
        ).fetchone()[0]

        if admin_count == 0:
            existing_email = con.execute(
                "SELECT id FROM pouzivatelia WHERE email = ?",
                [DEFAULT_ADMIN_EMAIL]
            ).fetchone()

            if existing_email is None:
                new_id = con.execute(
                    "SELECT COALESCE(MAX(id), 0) + 1 FROM pouzivatelia"
                ).fetchone()[0]

                heslo_hash = bcrypt.hashpw(
                    DEFAULT_ADMIN_HESLO.encode("utf-8"),
                    bcrypt.gensalt()
                ).decode("utf-8")

                con.execute(
                    """
                    INSERT INTO pouzivatelia
                    (id, meno, email, heslo_hash, rola)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    [
                        new_id,
                        DEFAULT_ADMIN_MENO,
                        DEFAULT_ADMIN_EMAIL,
                        heslo_hash,
                        "admin"
                    ]
                )
    finally:
        con.close()


def init_db():
    create_tables()
    ensure_default_admin()


if __name__ == "__main__":
    init_db()
    print("Databaza bola inicializovana.")
