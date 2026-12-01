
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Depends

from server.db import get_connection, init_db
import csv
import json
import io

from fastapi import UploadFile, File
from pydantic import ValidationError

from server.modely import (
    PouzivatelCreate, PouzivatelLogin,
    SkupinaCreate, SkupinaUpdate,
    UlohaCreate, UlohaUpdate
)

from server.auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
    get_admin_user
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Studijna skupina",
    description="Aplikacia na spravu studijnych skupin a uloh",
    version="1.0",
    lifespan=lifespan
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


@app.post("/skupiny/{skupina_id}/pridat-sa")
def pridat_sa_do_skupiny(
    skupina_id: int,
    current_user: dict = Depends(get_current_user)
):
    con = get_connection()

    skupina = con.execute(
        "SELECT id FROM skupiny WHERE id = ?",
        [skupina_id]
    ).fetchone()

    if skupina is None:
        con.close()
        raise HTTPException(
            status_code=404,
            detail="Skupina neexistuje"
        )

    clenstvo = con.execute(
        """
        SELECT pouzivatel_id
        FROM clenovia_skupin
        WHERE pouzivatel_id = ? AND skupina_id = ?
        """,
        [current_user["id"], skupina_id]
    ).fetchone()

    if clenstvo is not None:
        con.close()
        return {"message": "Uz ste clenom skupiny"}

    con.execute(
        """
        INSERT INTO clenovia_skupin (pouzivatel_id, skupina_id)
        VALUES (?, ?)
        """,
        [current_user["id"], skupina_id]
    )

    con.close()

    return {"message": "Uspesne ste sa pridali do skupiny"}


@app.get("/skupiny/{skupina_id}/ulohy")
def zobrazit_ulohy_skupiny(
    skupina_id: int,
    current_user: dict = Depends(get_current_user)
):
    con = get_connection()

    skupina = con.execute(
        "SELECT id FROM skupiny WHERE id = ?",
        [skupina_id]
    ).fetchone()

    if skupina is None:
        con.close()
        raise HTTPException(
            status_code=404,
            detail="Skupina neexistuje"
        )

    if current_user["rola"] != "admin":
        clenstvo = con.execute(
            """
            SELECT pouzivatel_id
            FROM clenovia_skupin
            WHERE pouzivatel_id = ? AND skupina_id = ?
            """,
            [current_user["id"], skupina_id]
        ).fetchone()

        if clenstvo is None:
            con.close()
            raise HTTPException(
                status_code=403,
                detail="Nemate pristup k tejto skupine"
            )

    vysledok = con.execute(
        """
        SELECT id, skupina_id, nazov, popis, stav, termin
        FROM ulohy
        WHERE skupina_id = ?
        ORDER BY id
        """,
        [skupina_id]
    ).fetchall()

    con.close()

    return [
        {
            "id": uloha[0],
            "skupina_id": uloha[1],
            "nazov": uloha[2],
            "popis": uloha[3],
            "stav": uloha[4],
            "termin": uloha[5]
        }
        for uloha in vysledok
    ]


@app.get("/ulohy/{uloha_id}")
def zobrazit_ulohu(
    uloha_id: int,
    current_user: dict = Depends(get_current_user)
):
    con = get_connection()

    uloha = con.execute(
        """
        SELECT id, skupina_id, nazov, popis, stav, termin
        FROM ulohy
        WHERE id = ?
        """,
        [uloha_id]
    ).fetchone()

    if uloha is None:
        con.close()
        raise HTTPException(
            status_code=404,
            detail="Uloha neexistuje"
        )

    if current_user["rola"] != "admin":
        clenstvo = con.execute(
            """
            SELECT pouzivatel_id
            FROM clenovia_skupin
            WHERE pouzivatel_id = ? AND skupina_id = ?
            """,
            [current_user["id"], uloha[1]]
        ).fetchone()

        if clenstvo is None:
            con.close()
            raise HTTPException(
                status_code=403,
                detail="Nemate pristup k tejto ulohe"
            )

    con.close()

    return {
        "id": uloha[0],
        "skupina_id": uloha[1],
        "nazov": uloha[2],
        "popis": uloha[3],
        "stav": uloha[4],
        "termin": uloha[5]
    }


@app.post("/ulohy")
def vytvorit_ulohu(
    uloha: UlohaCreate,
    admin: dict = Depends(get_admin_user)
):
    con = get_connection()

    skupina = con.execute(
        "SELECT id FROM skupiny WHERE id = ?",
        [uloha.skupina_id]
    ).fetchone()

    if skupina is None:
        con.close()
        raise HTTPException(
            status_code=404,
            detail="Skupina neexistuje"
        )

    new_id = con.execute(
        "SELECT COALESCE(MAX(id), 0) + 1 FROM ulohy"
    ).fetchone()[0]

    con.execute(
        """
        INSERT INTO ulohy
        (id, skupina_id, nazov, popis, stav, termin)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        [
            new_id,
            uloha.skupina_id,
            uloha.nazov,
            uloha.popis,
            uloha.stav,
            uloha.termin
        ]
    )

    con.close()

    return {
        "message": "Uloha bola vytvorena",
        "uloha_id": new_id
    }


@app.put("/ulohy/{uloha_id}")
def upravit_ulohu(
    uloha_id: int,
    uloha: UlohaUpdate,
    admin: dict = Depends(get_admin_user)
):
    con = get_connection()

    povodna_uloha = con.execute(
        """
        SELECT nazov, popis, stav, termin
        FROM ulohy
        WHERE id = ?
        """,
        [uloha_id]
    ).fetchone()

    if povodna_uloha is None:
        con.close()
        raise HTTPException(
            status_code=404,
            detail="Uloha neexistuje"
        )

    data = uloha.model_dump(exclude_unset=True)

    novy_nazov = data.get("nazov", povodna_uloha[0])
    novy_popis = data.get("popis", povodna_uloha[1])
    novy_stav = data.get("stav", povodna_uloha[2])
    novy_termin = data.get("termin", povodna_uloha[3])

    if novy_nazov is None:
        con.close()
        raise HTTPException(
            status_code=422,
            detail="Nazov ulohy nemoze byt prazdny"
        )

    if novy_stav is None:
        con.close()
        raise HTTPException(
            status_code=422,
            detail="Stav ulohy nemoze byt prazdny"
        )

    con.execute(
        """
        UPDATE ulohy
        SET nazov = ?, popis = ?, stav = ?, termin = ?
        WHERE id = ?
        """,
        [
            novy_nazov,
            novy_popis,
            novy_stav,
            novy_termin,
            uloha_id
        ]
    )

    con.close()

    return {"message": "Uloha bola upravena"}


@app.delete("/ulohy/{uloha_id}")
def vymazat_ulohu(
    uloha_id: int,
    admin: dict = Depends(get_admin_user)
):
    con = get_connection()

    uloha = con.execute(
        "SELECT id FROM ulohy WHERE id = ?",
        [uloha_id]
    ).fetchone()

    if uloha is None:
        con.close()
        raise HTTPException(
            status_code=404,
            detail="Uloha neexistuje"
        )

    con.execute(
        "DELETE FROM ulohy WHERE id = ?",
        [uloha_id]
    )

    con.close()

    return {"message": "Uloha bola vymazana"}


@app.post("/ulohy/import")
async def importovat_ulohy(
    subor: UploadFile = File(...),
    admin: dict = Depends(get_admin_user)
):
    obsah = await subor.read()

    nazov_suboru = subor.filename.lower()

    try:
        text_suboru = obsah.decode("utf-8-sig")

        if nazov_suboru.endswith(".csv"):
            citac = csv.DictReader(io.StringIO(text_suboru))
            zaznamy = list(citac)

        elif nazov_suboru.endswith(".json"):
            zaznamy = json.loads(text_suboru)

            if not isinstance(zaznamy, list):
                raise ValueError("JSON musi obsahovat zoznam zaznamov")

        else:
            raise ValueError("Podporovane su iba CSV a JSON subory")

    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as chyba:
        raise HTTPException(
            status_code=400,
            detail=str(chyba)
        )

    con = get_connection()

    uspesne = 0
    chybne = []

    for cislo, zaznam in enumerate(zaznamy, start=1):

        try:
            uloha = UlohaCreate.model_validate(zaznam)
            skupina = con.execute(
                "SELECT id FROM skupiny WHERE id = ?",
                [uloha.skupina_id]
            ).fetchone()

            if skupina is None:
                raise ValueError(
                    f"Skupina s ID {uloha.skupina_id} neexistuje"
                )


            new_id = con.execute(
                "SELECT COALESCE(MAX(id), 0) + 1 FROM ulohy"
            ).fetchone()[0]


            con.execute(
                """
                INSERT INTO ulohy
                (id, skupina_id, nazov, popis, stav, termin)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    new_id,
                    uloha.skupina_id,
                    uloha.nazov,
                    uloha.popis,
                    uloha.stav,
                    uloha.termin
                ]
            )

            uspesne += 1

        except (ValidationError, ValueError) as chyba:
            chybne.append({
                "riadok": cislo,
                "chyba": str(chyba)
            })

    con.close()

    return {
        "message": "Import bol dokonceny",
        "pocet_uspesnych": uspesne,
        "pocet_chybnych": len(chybne),
        "chybne_zaznamy": chybne
    }


