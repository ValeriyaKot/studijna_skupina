
from fastapi import FastAPI, HTTPException, Depends

from server.db import get_connection
from server.modely import PouzivatelCreate, PouzivatelLogin
from server.auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user
)


app = FastAPI(
    title="Studijna skupina",
    description="Aplikacia na spravu studijnych skupin a uloh",
    version="1.0"
)


@app.post("/register")
def register(user: PouzivatelCreate):

    con = get_connection()
    existing_user = con.execute(
        "SELECT id FROM pouzivatelia WHERE email = ?",
        [user.email]
    ).fetchone()

    if existing_user is not None:
        con.close()
        raise HTTPException(
            status_code=400,
            detail="Pouzivatel s tymto emailom uz existuje"
        )


    password_hash = hash_password(user.heslo)
    result = con.execute(
        "SELECT COALESCE(MAX(id), 0) + 1 FROM pouzivatelia"
    ).fetchone()

    new_id = result[0]

    con.execute(
        """
        INSERT INTO pouzivatelia
        (id, meno, email, heslo_hash, rola)
        VALUES (?, ?, ?, ?, ?)
        """,
        [new_id, user.meno, user.email, password_hash, "clen"]
    )

    con.close()

    return {
        "message": "Registracia bola uspesna",
        "user_id": new_id
    }



@app.post("/login")
def login(user: PouzivatelLogin):

    con = get_connection()

    result = con.execute(
        """
        SELECT id, meno, email, heslo_hash, rola
        FROM pouzivatelia
        WHERE email = ?
        """,
        [user.email]
    ).fetchone()

    con.close()

    if result is None:
        raise HTTPException(
            status_code=401,
            detail="Nespravny email alebo heslo"
        )

    password_hash = result[3]

    if not verify_password(user.heslo, password_hash):
        raise HTTPException(
            status_code=401,
            detail="Nespravny email alebo heslo"
        )

    token = create_access_token(
        user_id=result[0],
        role=result[4]
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "meno": result[1],
        "rola": result[4]
    }

@app.get("/me")
def get_me(current_user: dict = Depends(get_current_user)):

    return current_user