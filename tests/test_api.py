import datetime
import pathlib
import tempfile
import unittest

from fastapi import HTTPException
from pydantic import ValidationError

import server.api as api
import server.auth as auth
import server.db as db
from server.modely import (
    PouzivatelCreate,
    SkupinaCreate,
    SkupinaUpdate,
    UlohaCreate,
    UlohaUpdate,
)


class TestCrudAndValidation(unittest.TestCase):
    def setUp(self):
        self.orig_db_path = db.DB_PATH
        self.tmp_dir = tempfile.TemporaryDirectory()
        db.DB_PATH = pathlib.Path(self.tmp_dir.name) / "test.duckdb"
        db.init_db()
        self.admin = {
            "id": 1,
            "meno": db.DEFAULT_ADMIN_MENO,
            "email": db.DEFAULT_ADMIN_EMAIL,
            "rola": "admin",
        }

    def tearDown(self):
        db.DB_PATH = self.orig_db_path
        self.tmp_dir.cleanup()

    def test_email_validation(self):
        user = PouzivatelCreate(meno="Jan", email="  Jan@Example.SK ", heslo="heslo123")
        self.assertEqual(user.email, "jan@example.sk")

        for bad_email in ["", "neplatny", "jan@", "@test.sk", "jan@localhost", "jan test@test.sk"]:
            with self.assertRaises(ValidationError):
                PouzivatelCreate(meno="Jan", email=bad_email, heslo="heslo123")

    def test_password_validation_and_hashing(self):
        for bad_password in ["", "123", "12345"]:
            with self.assertRaises(ValidationError):
                PouzivatelCreate(meno="Jan", email="jan@test.sk", heslo=bad_password)

        hashed = auth.hash_password("tajneheslo")
        self.assertNotEqual(hashed, "tajneheslo")
        self.assertTrue(hashed.startswith("$2"))
        self.assertTrue(auth.verify_password("tajneheslo", hashed))
        self.assertFalse(auth.verify_password("nespravne", hashed))

    def test_skupiny_crud(self):
        reg = api.register(PouzivatelCreate(meno="Jan", email="jan@test.sk", heslo="heslo123"))
        member = {"id": reg["user_id"], "meno": "Jan", "email": "jan@test.sk", "rola": "clen"}

        created = api.create_skupina(
            SkupinaCreate(nazov="Matematika", popis="Priklady"),
            admin=self.admin,
        )
        gid = created["skupina_id"]
        self.assertEqual(created["nazov"], "Matematika")

        skupiny_admin = api.get_skupiny(current_user=self.admin)
        self.assertEqual(len(skupiny_admin), 1)
        self.assertEqual(api.get_skupiny(current_user=member), [])

        skupina = api.get_skupina(gid, current_user=self.admin)
        self.assertEqual(skupina["nazov"], "Matematika")
        self.assertEqual(skupina["popis"], "Priklady")

        with self.assertRaises(HTTPException) as ctx_403:
            api.get_skupina(gid, current_user=member)
        self.assertEqual(ctx_403.exception.status_code, 403)

        api.update_skupina(
            gid,
            SkupinaUpdate(nazov="Matematika 2", popis="Novy popis"),
            admin=self.admin,
        )
        updated = api.get_skupina(gid, current_user=self.admin)
        self.assertEqual(updated["nazov"], "Matematika 2")
        self.assertEqual(updated["popis"], "Novy popis")

        api.delete_skupina(gid, admin=self.admin)
        self.assertEqual(api.get_skupiny(current_user=self.admin), [])

        with self.assertRaises(HTTPException) as ctx_404:
            api.get_skupina(gid, current_user=self.admin)
        self.assertEqual(ctx_404.exception.status_code, 404)

    def test_ulohy_crud(self):
        reg = api.register(PouzivatelCreate(meno="Jan", email="jan@test.sk", heslo="heslo123"))
        member = {"id": reg["user_id"], "meno": "Jan", "email": "jan@test.sk", "rola": "clen"}
        gid = api.create_skupina(
            SkupinaCreate(nazov="Programovanie", popis="Python"),
            admin=self.admin,
        )["skupina_id"]

        created = api.vytvorit_ulohu(
            UlohaCreate(
                skupina_id=gid,
                nazov="Uloha 1",
                popis="Cvicenie",
                stav="OPEN",
                termin=datetime.date(2026, 12, 10),
            ),
            admin=self.admin,
        )
        uid = created["uloha_id"]

        self.assertEqual(len(api.zobrazit_ulohy(current_user=self.admin)), 1)
        self.assertEqual(len(api.zobrazit_ulohy_skupiny(gid, current_user=self.admin)), 1)
        self.assertEqual(api.zobrazit_ulohu(uid, current_user=self.admin)["nazov"], "Uloha 1")

        with self.assertRaises(HTTPException) as ctx_403:
            api.zobrazit_ulohu(uid, current_user=member)
        self.assertEqual(ctx_403.exception.status_code, 403)

        api.upravit_ulohu(
            uid,
            UlohaUpdate(nazov="Uloha 1 upravena", popis="Novy popis", stav="DONE"),
            current_user=self.admin,
        )
        updated = api.zobrazit_ulohu(uid, current_user=self.admin)
        self.assertEqual(updated["nazov"], "Uloha 1 upravena")
        self.assertEqual(updated["popis"], "Novy popis")
        self.assertEqual(updated["stav"], "DONE")

        api.vymazat_ulohu(uid, admin=self.admin)
        self.assertEqual(api.zobrazit_ulohy(current_user=self.admin), [])

        with self.assertRaises(HTTPException) as ctx_404:
            api.zobrazit_ulohu(uid, current_user=self.admin)
        self.assertEqual(ctx_404.exception.status_code, 404)

    def test_analytika(self):
        reg = api.register(PouzivatelCreate(meno="Jan", email="jan@test.sk", heslo="heslo123"))
        member = {"id": reg["user_id"], "meno": "Jan", "email": "jan@test.sk", "rola": "clen"}

        g1 = api.create_skupina(SkupinaCreate(nazov="Skupina A", popis="A"), admin=self.admin)["skupina_id"]
        g2 = api.create_skupina(SkupinaCreate(nazov="Skupina B", popis="B"), admin=self.admin)["skupina_id"]
        api.pridat_sa_do_skupiny(g1, current_user=member)

        today = datetime.date.today()
        api.vytvorit_ulohu(
            UlohaCreate(skupina_id=g1, nazov="Dokoncena", stav="DONE", termin=today - datetime.timedelta(days=2)),
            admin=self.admin,
        )
        api.vytvorit_ulohu(
            UlohaCreate(skupina_id=g1, nazov="Po termine", stav="OPEN", termin=today - datetime.timedelta(days=1)),
            admin=self.admin,
        )
        api.vytvorit_ulohu(
            UlohaCreate(skupina_id=g1, nazov="Nadchadzajuca", stav="IN PROGRESS", termin=today + datetime.timedelta(days=5)),
            admin=self.admin,
        )
        api.vytvorit_ulohu(
            UlohaCreate(skupina_id=g2, nazov="Bez terminu", stav="OPEN", termin=None),
            admin=self.admin,
        )

        usp_admin = api.analytika_uspesnost_skupin(current_user=self.admin)
        usp_member = api.analytika_uspesnost_skupin(current_user=member)
        self.assertEqual(len(usp_admin), 2)
        self.assertEqual(len(usp_member), 1)
        self.assertEqual(usp_member[0]["celkom"], 3)
        self.assertEqual(usp_member[0]["done"], 1)
        self.assertAlmostEqual(usp_member[0]["uspesnost_percent"], 33.3)

        term_admin = api.analytika_terminy(current_user=self.admin)
        term_member = api.analytika_terminy(current_user=member)
        self.assertEqual(
            term_admin["suhrn"],
            {"po_termine": 1, "nadchadzajuce": 1, "bez_terminu": 1, "dokoncene": 1},
        )
        self.assertEqual(
            term_member["suhrn"],
            {"po_termine": 1, "nadchadzajuce": 1, "bez_terminu": 0, "dokoncene": 1},
        )
        self.assertEqual(len(term_member["podla_datumu"]), 3)

        akt_admin = api.analytika_aktivita_skupin(current_user=self.admin)
        akt_member = api.analytika_aktivita_skupin(current_user=member)
        self.assertEqual(len(akt_admin), 2)
        self.assertEqual(len(akt_member), 1)
        self.assertEqual(akt_member[0]["pocet_clenov"], 2)
        self.assertEqual(akt_member[0]["pocet_uloh"], 3)
        self.assertAlmostEqual(akt_member[0]["priemer_uloh_na_clena"], 1.5)


if __name__ == "__main__":
    unittest.main()
