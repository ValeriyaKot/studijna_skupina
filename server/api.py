
from fastapi import FastAPI, HTTPException, Depends

from server.db import get_connection
from server.modely import (
    PouzivatelCreate,
    PouzivatelLogin,
    SkupinaCreate,
    SkupinaUpdate
)

from server.auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
    get_admin_user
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


@app.get("/skupiny")
def get_skupiny(current_user: dict = Depends(get_current_user)):

    con = get_connection()

    if current_user["rola"] == "admin":

        result = con.execute(
            """
            SELECT id, nazov, popis, vytvoril_id
            FROM skupiny
            ORDER BY id
            """
        ).fetchall()

    else:
        result = con.execute(
            """
            SELECT s.id, s.nazov, s.popis, s.vytvoril_id
            FROM skupiny s
            JOIN clenovia_skupin c
                ON s.id = c.skupina_id
            WHERE c.pouzivatel_id = ?
            ORDER BY s.id
            """,
            [current_user["id"]]
        ).fetchall()

    con.close()

    skupiny = []

    for row in result:
        skupiny.append({
            "id": row[0],
            "nazov": row[1],
            "popis": row[2],
            "vytvoril_id": row[3]
        })

    return skupiny


@app.get("/skupiny/{skupina_id}")
def get_skupina(
    skupina_id: int,
    current_user: dict = Depends(get_current_user)
):

    con = get_connection()

    result = con.execute(
        """
        SELECT s.id, s.nazov, s.popis, s.vytvoril_id
        FROM skupiny s
        WHERE s.id = ?
        """,
        [skupina_id]
    ).fetchone()

    if result is None:
        con.close()
        raise HTTPException(
            status_code=404,
            detail="Skupina neexistuje"
        )

    if current_user["rola"] != "admin":

        member = con.execute(
            """
            SELECT pouzivatel_id
            FROM clenovia_skupin
            WHERE pouzivatel_id = ? AND skupina_id = ?
            """,
            [current_user["id"], skupina_id]
        ).fetchone()

        if member is None:
            con.close()
            raise HTTPException(
                status_code=403,
                detail="Nemate pristup k tejto skupine"
            )

    con.close()

    return {
        "id": result[0],
        "nazov": result[1],
        "popis": result[2],
        "vytvoril_id": result[3]
    }



@app.post("/skupiny")
def create_skupina(
    skupina: SkupinaCreate,
    admin: dict = Depends(get_admin_user)
):

    con = get_connection()
    result = con.execute(
        "SELECT COALESCE(MAX(id), 0) + 1 FROM skupiny"
    ).fetchone()

    new_id = result[0]

    con.execute(
        """
        INSERT INTO skupiny
        (id, nazov, popis, vytvoril_id)
        VALUES (?, ?, ?, ?)
        """,
        [
            new_id,
            skupina.nazov,
            skupina.popis,
            admin["id"]
        ]
    )

    con.execute(
        """
        INSERT INTO clenovia_skupin
        (pouzivatel_id, skupina_id)
        VALUES (?, ?)
        """,
        [admin["id"], new_id]
    )

    con.close()

    return {
        "message": "Skupina bola vytvorena",
        "skupina_id": new_id,
        "nazov": skupina.nazov
    }

@app.put("/skupiny/{skupina_id}")
def update_skupina(
    skupina_id: int,
    skupina: SkupinaUpdate,
    admin: dict = Depends(get_admin_user)
):

    con = get_connection()
    result = con.execute(
        """
        SELECT nazov, popis
        FROM skupiny
        WHERE id = ?
        """,
        [skupina_id]
    ).fetchone()

    if result is None:
        con.close()
        raise HTTPException(
            status_code=404,
            detail="Skupina neexistuje"
        )

    data = skupina.model_dump(exclude_unset=True)

    novy_nazov = data.get("nazov", result[0])
    novy_popis = data.get("popis", result[1])

    if novy_nazov is None:
        con.close()
        raise HTTPException(
            status_code=422,
            detail="Nazov skupiny nemoze byt prazdny"
        )

    con.execute(
        """
        UPDATE skupiny
        SET nazov = ?, popis = ?
        WHERE id = ?
        """,
        [novy_nazov, novy_popis, skupina_id]
    )

    con.close()

    return {
        "message": "Skupina bola upravena",
        "skupina_id": skupina_id
    }


@app.delete("/skupiny/{skupina_id}")
def delete_skupina(
    skupina_id: int,
    admin: dict = Depends(get_admin_user)
):

    con = get_connection()

    result = con.execute(
        "SELECT id FROM skupiny WHERE id = ?",
        [skupina_id]
    ).fetchone()

    if result is None:
        con.close()
        raise HTTPException(
            status_code=404,
            detail="Skupina neexistuje"
        )

    con.execute(
        "DELETE FROM ulohy WHERE skupina_id = ?",
        [skupina_id]
    )
    con.execute(
        "DELETE FROM clenovia_skupin WHERE skupina_id = ?",
        [skupina_id]
    )
    con.execute(
        "DELETE FROM skupiny WHERE id = ?",
        [skupina_id]
    )

    con.close()

    return {
        "message": "Skupina bola vymazana",
        "skupina_id": skupina_id
    }


