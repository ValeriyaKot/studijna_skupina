
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Depends

from server.db import get_connection, init_db
import csv
import json
import io

from fastapi import UploadFile, File
from pydantic import ValidationError

from server.modely import (
    PouzivatelCreate, PouzivatelLogin, PouzivatelRolaUpdate,
    SkupinaCreate, SkupinaUpdate,
    UlohaCreate, UlohaUpdate, StavUlohy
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


@app.get("/pouzivatelia")
def get_pouzivatelia(admin: dict = Depends(get_admin_user)):
    con = get_connection()
    try:
        rows = con.execute(
            """
            SELECT id, meno, email, rola
            FROM pouzivatelia
            ORDER BY id
            """
        ).fetchall()
    finally:
        con.close()

    return [
        {
            "id": row[0],
            "meno": row[1],
            "email": row[2],
            "rola": row[3]
        }
        for row in rows
    ]


@app.put("/pouzivatelia/{user_id}/rola")
def zmenit_rolu_pouzivatela(
    user_id: int,
    zmena: PouzivatelRolaUpdate,
    admin: dict = Depends(get_admin_user)
):
    if user_id == admin["id"] and zmena.rola != "admin":
        raise HTTPException(
            status_code=400,
            detail="Nemozete odobrat rolu admin sam sebe"
        )

    con = get_connection()
    try:
        user = con.execute(
            "SELECT id, meno, email, rola FROM pouzivatelia WHERE id = ?",
            [user_id]
        ).fetchone()

        if user is None:
            raise HTTPException(
                status_code=404,
                detail="Pouzivatel neexistuje"
            )

        con.execute(
            "UPDATE pouzivatelia SET rola = ? WHERE id = ?",
            [zmena.rola, user_id]
        )
    finally:
        con.close()

    return {
        "message": "Rola pouzivatela bola zmenena",
        "user_id": user_id,
        "rola": zmena.rola
    }


@app.get("/skupiny")
def get_skupiny(
    vsetky: bool = False,
    current_user: dict = Depends(get_current_user)
):

    con = get_connection()

    if vsetky or current_user["rola"] == "admin":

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
        SELECT u.id, u.skupina_id, u.nazov, u.popis, u.stav, u.termin, u.priradeny_id, p.meno
        FROM ulohy u
        LEFT JOIN pouzivatelia p ON u.priradeny_id = p.id
        WHERE u.skupina_id = ?
        ORDER BY u.id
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
            "termin": uloha[5],
            "priradeny_id": uloha[6],
            "priradeny_meno": uloha[7]
        }
        for uloha in vysledok
    ]


@app.get("/ulohy")
def zobrazit_ulohy(
    skupina_id: int | None = None,
    stav: StavUlohy | None = None,
    current_user: dict = Depends(get_current_user)
):
    con = get_connection()
    try:
        if skupina_id is not None:
            skupina = con.execute(
                "SELECT id FROM skupiny WHERE id = ?",
                [skupina_id]
            ).fetchone()

            if skupina is None:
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
                    raise HTTPException(
                        status_code=403,
                        detail="Nemate pristup k tejto skupine"
                    )

        params = []
        conditions = []

        if current_user["rola"] == "admin":
            query = """
                SELECT u.id, u.skupina_id, u.nazov, u.popis, u.stav, u.termin, u.priradeny_id, p.meno
                FROM ulohy u
                LEFT JOIN pouzivatelia p ON u.priradeny_id = p.id
            """
        else:
            query = """
                SELECT u.id, u.skupina_id, u.nazov, u.popis, u.stav, u.termin, u.priradeny_id, p.meno
                FROM ulohy u
                JOIN clenovia_skupin c
                    ON u.skupina_id = c.skupina_id
                LEFT JOIN pouzivatelia p ON u.priradeny_id = p.id
            """
            conditions.append("c.pouzivatel_id = ?")
            params.append(current_user["id"])

        if skupina_id is not None:
            conditions.append("u.skupina_id = ?")
            params.append(skupina_id)

        if stav is not None:
            conditions.append("u.stav = ?")
            params.append(stav)

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        query += " ORDER BY u.id"

        vysledok = con.execute(query, params).fetchall()
    finally:
        con.close()

    return [
        {
            "id": uloha[0],
            "skupina_id": uloha[1],
            "nazov": uloha[2],
            "popis": uloha[3],
            "stav": uloha[4],
            "termin": uloha[5],
            "priradeny_id": uloha[6],
            "priradeny_meno": uloha[7]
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
        SELECT u.id, u.skupina_id, u.nazov, u.popis, u.stav, u.termin, u.priradeny_id, p.meno
        FROM ulohy u
        LEFT JOIN pouzivatelia p ON u.priradeny_id = p.id
        WHERE u.id = ?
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
        "termin": uloha[5],
        "priradeny_id": uloha[6],
        "priradeny_meno": uloha[7]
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

    if uloha.priradeny_id is not None:
        pouzivatel = con.execute(
            "SELECT id FROM pouzivatelia WHERE id = ?",
            [uloha.priradeny_id]
        ).fetchone()
        if pouzivatel is None:
            con.close()
            raise HTTPException(
                status_code=404,
                detail="Pouzivatel neexistuje"
            )

    new_id = con.execute(
        "SELECT COALESCE(MAX(id), 0) + 1 FROM ulohy"
    ).fetchone()[0]

    con.execute(
        """
        INSERT INTO ulohy
        (id, skupina_id, nazov, popis, stav, termin, priradeny_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        [
            new_id,
            uloha.skupina_id,
            uloha.nazov,
            uloha.popis,
            uloha.stav,
            uloha.termin,
            uloha.priradeny_id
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
    current_user: dict = Depends(get_current_user)
):
    con = get_connection()

    povodna_uloha = con.execute(
        """
        SELECT skupina_id, nazov, popis, stav, termin, priradeny_id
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

    if current_user["rola"] != "admin":
        clenstvo = con.execute(
            """
            SELECT pouzivatel_id
            FROM clenovia_skupin
            WHERE pouzivatel_id = ? AND skupina_id = ?
            """,
            [current_user["id"], povodna_uloha[0]]
        ).fetchone()

        if clenstvo is None:
            con.close()
            raise HTTPException(
                status_code=403,
                detail="Nemate pristup k tejto ulohe"
            )

        povolene_polia = {"stav", "priradeny_id"}
        if any(pole not in povolene_polia for pole in data):
            con.close()
            raise HTTPException(
                status_code=403,
                detail="Clen moze iba vziat ulohu a menit jej stav"
            )

        povodny_priradeny = povodna_uloha[5]
        if "priradeny_id" in data:
            if data["priradeny_id"] != current_user["id"]:
                con.close()
                raise HTTPException(
                    status_code=403,
                    detail="Mozete priradit ulohu iba sebe"
                )
            if povodny_priradeny is not None and povodny_priradeny != current_user["id"]:
                con.close()
                raise HTTPException(
                    status_code=403,
                    detail="Tuto ulohu si uz vzal iny pouzivatel"
                )
        elif povodny_priradeny != current_user["id"]:
            con.close()
            raise HTTPException(
                status_code=403,
                detail="Mozete menit stav iba na ulohe, ktoru ste si vzali"
            )

    novy_nazov = data.get("nazov", povodna_uloha[1])
    novy_popis = data.get("popis", povodna_uloha[2])
    novy_stav = data.get("stav", povodna_uloha[3])
    novy_termin = data.get("termin", povodna_uloha[4])
    novy_priradeny = data.get("priradeny_id", povodna_uloha[5])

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

    if novy_priradeny is not None:
        pouzivatel = con.execute(
            "SELECT id FROM pouzivatelia WHERE id = ?",
            [novy_priradeny]
        ).fetchone()
        if pouzivatel is None:
            con.close()
            raise HTTPException(
                status_code=404,
                detail="Pouzivatel neexistuje"
            )

    con.execute(
        """
        UPDATE ulohy
        SET nazov = ?, popis = ?, stav = ?, termin = ?, priradeny_id = ?
        WHERE id = ?
        """,
        [
            novy_nazov,
            novy_popis,
            novy_stav,
            novy_termin,
            novy_priradeny,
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

    nazov_suboru = (subor.filename or "").lower()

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

    try:
        for cislo, zaznam in enumerate(zaznamy, start=1):
            try:
                if not isinstance(zaznam, dict):
                    raise ValueError("Zaznam musi byt objekt")

                upraveny_zaznam = dict(zaznam)
                if upraveny_zaznam.get("termin") == "":
                    upraveny_zaznam["termin"] = None
                if upraveny_zaznam.get("popis") == "":
                    upraveny_zaznam["popis"] = None

                uloha = UlohaCreate.model_validate(upraveny_zaznam)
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

            except ValidationError as chyba:
                dovody = "; ".join(
                    f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}"
                    for err in chyba.errors()
                )
                chybne.append({
                    "riadok": cislo,
                    "chyba": dovody
                })
            except ValueError as chyba:
                chybne.append({
                    "riadok": cislo,
                    "chyba": str(chyba)
                })
    finally:
        con.close()

    return {
        "message": "Import bol dokonceny",
        "pocet_uspesnych": uspesne,
        "pocet_chybnych": len(chybne),
        "chybne_zaznamy": chybne
    }


@app.get("/analytika/uspesnost-skupin")
def analytika_uspesnost_skupin(current_user: dict = Depends(get_current_user)):
    con = get_connection()
    try:
        if current_user["rola"] == "admin":
            rows = con.execute(
                """
                SELECT
                    s.id,
                    s.nazov,
                    COUNT(u.id) AS celkom,
                    SUM(CASE WHEN u.stav = 'OPEN' THEN 1 ELSE 0 END) AS pocet_open,
                    SUM(CASE WHEN u.stav = 'IN PROGRESS' THEN 1 ELSE 0 END) AS pocet_in_progress,
                    SUM(CASE WHEN u.stav = 'DONE' THEN 1 ELSE 0 END) AS pocet_done,
                    CASE
                        WHEN COUNT(u.id) = 0 THEN 0.0
                        ELSE ROUND(
                            100.0 * SUM(CASE WHEN u.stav = 'DONE' THEN 1 ELSE 0 END) / COUNT(u.id),
                            1
                        )
                    END AS uspesnost_percent
                FROM skupiny s
                LEFT JOIN ulohy u ON s.id = u.skupina_id
                GROUP BY s.id, s.nazov
                ORDER BY uspesnost_percent DESC, celkom DESC, s.id
                """
            ).fetchall()
        else:
            rows = con.execute(
                """
                SELECT
                    s.id,
                    s.nazov,
                    COUNT(u.id) AS celkom,
                    SUM(CASE WHEN u.stav = 'OPEN' THEN 1 ELSE 0 END) AS pocet_open,
                    SUM(CASE WHEN u.stav = 'IN PROGRESS' THEN 1 ELSE 0 END) AS pocet_in_progress,
                    SUM(CASE WHEN u.stav = 'DONE' THEN 1 ELSE 0 END) AS pocet_done,
                    CASE
                        WHEN COUNT(u.id) = 0 THEN 0.0
                        ELSE ROUND(
                            100.0 * SUM(CASE WHEN u.stav = 'DONE' THEN 1 ELSE 0 END) / COUNT(u.id),
                            1
                        )
                    END AS uspesnost_percent
                FROM skupiny s
                JOIN clenovia_skupin c ON s.id = c.skupina_id
                LEFT JOIN ulohy u ON s.id = u.skupina_id
                WHERE c.pouzivatel_id = ?
                GROUP BY s.id, s.nazov
                ORDER BY uspesnost_percent DESC, celkom DESC, s.id
                """,
                [current_user["id"]]
            ).fetchall()
    finally:
        con.close()

    return [
        {
            "skupina_id": row[0],
            "nazov": row[1],
            "celkom": int(row[2] or 0),
            "open": int(row[3] or 0),
            "in_progress": int(row[4] or 0),
            "done": int(row[5] or 0),
            "uspesnost_percent": float(row[6] or 0.0)
        }
        for row in rows
    ]


@app.get("/analytika/terminy")
def analytika_terminy(current_user: dict = Depends(get_current_user)):
    con = get_connection()
    try:
        if current_user["rola"] == "admin":
            suhrn = con.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN termin < CURRENT_DATE AND stav != 'DONE' THEN 1 ELSE 0 END), 0),
                    COALESCE(SUM(CASE WHEN termin >= CURRENT_DATE AND stav != 'DONE' THEN 1 ELSE 0 END), 0),
                    COALESCE(SUM(CASE WHEN termin IS NULL AND stav != 'DONE' THEN 1 ELSE 0 END), 0),
                    COALESCE(SUM(CASE WHEN stav = 'DONE' THEN 1 ELSE 0 END), 0)
                FROM ulohy
                """
            ).fetchone()

            podla_datumu = con.execute(
                """
                SELECT
                    termin,
                    COUNT(*) AS celkom,
                    SUM(CASE WHEN stav = 'DONE' THEN 1 ELSE 0 END) AS dokoncene,
                    SUM(CASE WHEN stav != 'DONE' THEN 1 ELSE 0 END) AS nedokoncene,
                    SUM(CASE WHEN termin < CURRENT_DATE AND stav != 'DONE' THEN 1 ELSE 0 END) AS po_termine
                FROM ulohy
                WHERE termin IS NOT NULL
                GROUP BY termin
                ORDER BY termin
                """
            ).fetchall()
        else:
            suhrn = con.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN u.termin < CURRENT_DATE AND u.stav != 'DONE' THEN 1 ELSE 0 END), 0),
                    COALESCE(SUM(CASE WHEN u.termin >= CURRENT_DATE AND u.stav != 'DONE' THEN 1 ELSE 0 END), 0),
                    COALESCE(SUM(CASE WHEN u.termin IS NULL AND u.stav != 'DONE' THEN 1 ELSE 0 END), 0),
                    COALESCE(SUM(CASE WHEN u.stav = 'DONE' THEN 1 ELSE 0 END), 0)
                FROM ulohy u
                JOIN clenovia_skupin c ON u.skupina_id = c.skupina_id
                WHERE c.pouzivatel_id = ?
                """,
                [current_user["id"]]
            ).fetchone()

            podla_datumu = con.execute(
                """
                SELECT
                    u.termin,
                    COUNT(*) AS celkom,
                    SUM(CASE WHEN u.stav = 'DONE' THEN 1 ELSE 0 END) AS dokoncene,
                    SUM(CASE WHEN u.stav != 'DONE' THEN 1 ELSE 0 END) AS nedokoncene,
                    SUM(CASE WHEN u.termin < CURRENT_DATE AND u.stav != 'DONE' THEN 1 ELSE 0 END) AS po_termine
                FROM ulohy u
                JOIN clenovia_skupin c ON u.skupina_id = c.skupina_id
                WHERE c.pouzivatel_id = ? AND u.termin IS NOT NULL
                GROUP BY u.termin
                ORDER BY u.termin
                """,
                [current_user["id"]]
            ).fetchall()
    finally:
        con.close()

    return {
        "suhrn": {
            "po_termine": int(suhrn[0] or 0),
            "nadchadzajuce": int(suhrn[1] or 0),
            "bez_terminu": int(suhrn[2] or 0),
            "dokoncene": int(suhrn[3] or 0)
        },
        "podla_datumu": [
            {
                "termin": row[0].isoformat(),
                "celkom": int(row[1] or 0),
                "dokoncene": int(row[2] or 0),
                "nedokoncene": int(row[3] or 0),
                "po_termine": int(row[4] or 0)
            }
            for row in podla_datumu
        ]
    }


@app.get("/analytika/aktivita-skupin")
def analytika_aktivita_skupin(current_user: dict = Depends(get_current_user)):
    con = get_connection()
    try:
        if current_user["rola"] == "admin":
            rows = con.execute(
                """
                SELECT
                    s.id,
                    s.nazov,
                    COUNT(DISTINCT c.pouzivatel_id) AS pocet_clenov,
                    COUNT(DISTINCT u.id) AS pocet_uloh,
                    COALESCE(
                        ROUND(
                            COUNT(DISTINCT u.id) * 1.0 / NULLIF(COUNT(DISTINCT c.pouzivatel_id), 0),
                            2
                        ),
                        0.0
                    ) AS priemer_uloh_na_clena
                FROM skupiny s
                LEFT JOIN clenovia_skupin c ON s.id = c.skupina_id
                LEFT JOIN ulohy u ON s.id = u.skupina_id
                GROUP BY s.id, s.nazov
                ORDER BY pocet_uloh DESC, pocet_clenov DESC, s.id
                """
            ).fetchall()
        else:
            rows = con.execute(
                """
                SELECT
                    s.id,
                    s.nazov,
                    COUNT(DISTINCT c.pouzivatel_id) AS pocet_clenov,
                    COUNT(DISTINCT u.id) AS pocet_uloh,
                    COALESCE(
                        ROUND(
                            COUNT(DISTINCT u.id) * 1.0 / NULLIF(COUNT(DISTINCT c.pouzivatel_id), 0),
                            2
                        ),
                        0.0
                    ) AS priemer_uloh_na_clena
                FROM skupiny s
                LEFT JOIN clenovia_skupin c ON s.id = c.skupina_id
                LEFT JOIN ulohy u ON s.id = u.skupina_id
                WHERE s.id IN (
                    SELECT skupina_id
                    FROM clenovia_skupin
                    WHERE pouzivatel_id = ?
                )
                GROUP BY s.id, s.nazov
                ORDER BY pocet_uloh DESC, pocet_clenov DESC, s.id
                """,
                [current_user["id"]]
            ).fetchall()
    finally:
        con.close()

    return [
        {
            "skupina_id": row[0],
            "nazov": row[1],
            "pocet_clenov": int(row[2] or 0),
            "pocet_uloh": int(row[3] or 0),
            "priemer_uloh_na_clena": float(row[4] or 0.0)
        }
        for row in rows
    ]


