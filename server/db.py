
import duckdb
from pathlib import Path


DB_PATH = Path(__file__).resolve().parent.parent / "studijna_skupina.duckdb"

def get_connection():
    return duckdb.connect(str(DB_PATH))


def create_tables():

    con = get_connection()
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
            termin DATE
        )
    """)

    con.close()


if __name__ == "__main__":
    create_tables()
    print("Databaza bola vytvorena.")
