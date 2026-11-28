
import bcrypt
import jwt
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from server.db import get_connection



SECRET_KEY = "moja_tajna_kluc"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(
        password.encode("utf-8"),
        password_hash.encode("utf-8")
    )

def create_access_token(user_id: int, role: str):
    payload = {
        "sub": str(user_id),
        "role": role,
        "exp": datetime.now(timezone.utc)
        + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    }

    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

    return token


security = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security)
):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Nie ste prihlaseny"
        )

    token = credentials.credentials

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        user_id = int(payload["sub"])

    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Neplatny alebo expirovany token"
        )

    con = get_connection()

    user = con.execute(
        """
        SELECT id, meno, email, rola
        FROM pouzivatelia
        WHERE id = ?
        """,
        [user_id]
    ).fetchone()

    con.close()

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Pouzivatel neexistuje"
        )

    return {
        "id": user[0],
        "meno": user[1],
        "email": user[2],
        "rola": user[3]
    }

def get_admin_user(
    current_user: dict = Depends(get_current_user)
):
    if current_user["rola"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="Nemate opravnenie"
        )

    return current_user

