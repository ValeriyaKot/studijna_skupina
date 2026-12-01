import datetime
import pandas as pd
import requests
import streamlit as st


API_URL = "http://127.0.0.1:8000"


st.set_page_config(
    page_title="Študijná skupina",
    page_icon="📚",
    layout="wide"
)


if "token" not in st.session_state:
    st.session_state.token = None

if "pouzivatel" not in st.session_state:
    st.session_state.pouzivatel = None

if "import_vysledok" not in st.session_state:
    st.session_state.import_vysledok = None

if "uspech_sprava" not in st.session_state:
    st.session_state.uspech_sprava = None

if "upozornenie_sprava" not in st.session_state:
    st.session_state.upozornenie_sprava = None


def set_success(sekcia, sprava):
    st.session_state.uspech_sprava = (sekcia, sprava)


def is_success_section(sekcia):
    zaznam = st.session_state.uspech_sprava
    return bool(zaznam and zaznam[0] == sekcia)


def show_success(sekcia):
    zaznam = st.session_state.uspech_sprava
    if zaznam and zaznam[0] == sekcia:
        st.success(zaznam[1])
        st.session_state.uspech_sprava = None


def extract_error_detail(response, default="Chyba pri spracovaní požiadavky."):
    try:
        payload = response.json()
        detail = payload.get("detail", default)
        if isinstance(detail, list):
            parts = []
            for item in detail:
                loc = ".".join(str(x) for x in item.get("loc", []) if x != "body")
                msg = item.get("msg", "")
                parts.append(f"{loc}: {msg}" if loc else msg)
            return "; ".join(parts) or default
        return str(detail)
    except ValueError:
        return response.text or default


def api_request(method, endpoint, data=None, files=None, handle_auth=True):
    headers = {}

    if st.session_state.token:
        headers["Authorization"] = f"Bearer {st.session_state.token}"

    try:
        response = requests.request(
            method,
            f"{API_URL}{endpoint}",
            json=data if files is None else None,
            files=files,
            headers=headers,
            timeout=15
        )
    except requests.exceptions.ConnectionError:
        st.error("Server nie je dostupný.")
        return None
    except requests.exceptions.Timeout:
        st.error("Server neodpovedal včas.")
        return None

    if handle_auth and st.session_state.token and response.status_code == 401:
        st.session_state.token = None
        st.session_state.pouzivatel = None
        st.session_state.upozornenie_sprava = "Relácia vypršala, prihláste sa znova."
        st.rerun()

    return response


st.title("📚 Študijná skupina")
st.write("Aplikácia na správu študijných skupín, úloh a ich analytiku.")

show_success("auth")

if st.session_state.upozornenie_sprava:
    st.warning(st.session_state.upozornenie_sprava)
    st.session_state.upozornenie_sprava = None


if st.session_state.token is None:
    moznost = st.radio(
        "Vyberte akciu:",
        ["Prihlásenie", "Registrácia"],
        horizontal=True
    )

    if moznost == "Prihlásenie":
        st.subheader("Prihlásenie používateľa")

        with st.form("login_form"):
            email = st.text_input("E-mail")
            heslo = st.text_input("Heslo", type="password")
            odoslat = st.form_submit_button("Prihlásiť sa")

        if odoslat:
            response = api_request(
                "POST",
                "/login",
                {"email": email, "heslo": heslo},
                handle_auth=False
            )

            if response is not None:
                if response.status_code == 200:
                    vysledok = response.json()
                    st.session_state.token = vysledok["access_token"]

                    user_response = api_request("GET", "/me")
                    if user_response is not None and user_response.status_code == 200:
                        st.session_state.pouzivatel = user_response.json()

                    set_success("auth", "Prihlásenie bolo úspešné.")
                    st.rerun()
                else:
                    st.error(extract_error_detail(response, "Nesprávny e-mail alebo heslo."))

    else:
        st.subheader("Registrácia používateľa")

        with st.form("register_form"):
            meno = st.text_input("Meno")
            email = st.text_input("E-mail")
            heslo = st.text_input("Heslo", type="password")
            odoslat = st.form_submit_button("Registrovať sa")

        if odoslat:
            response = api_request(
                "POST",
                "/register",
                {"meno": meno, "email": email, "heslo": heslo},
                handle_auth=False
            )

            if response is not None:
                if response.status_code == 200:
                    st.success("Registrácia bola úspešná. Teraz sa môžete prihlásiť.")
                else:
                    st.error(extract_error_detail(response, "Registrácia sa nepodarila."))

else:
    pouzivatel = st.session_state.pouzivatel
    je_admin = bool(pouzivatel and pouzivatel.get("rola") == "admin")

    st.sidebar.subheader("Používateľ")
    if pouzivatel:
        st.sidebar.write(f"Meno: **{pouzivatel['meno']}**")
        st.sidebar.write(f"E-mail: {pouzivatel['email']}")
        st.sidebar.write(f"Rola: `{pouzivatel['rola']}`")

    if st.sidebar.button("Odhlásiť sa"):
        st.session_state.token = None
        st.session_state.pouzivatel = None
        st.session_state.import_vysledok = None
        set_success("auth", "Boli ste úspešne odhlásený.")
        st.rerun()

    if je_admin:
        tab_skupiny, tab_analytika, tab_pouzivatelia = st.tabs(
            ["Skupiny a úlohy", "Analytika", "Používatelia"]
        )
    else:
        tab_skupiny, tab_analytika = st.tabs(
            ["Skupiny a úlohy", "Analytika"]
        )
        tab_pouzivatelia = None

    with tab_skupiny:
        st.header("Prehľad študijných skupín")

        response = api_request("GET", "/skupiny")

        if response is not None and response.status_code == 200:
            skupiny = response.json()

            st.subheader("Pridať sa do skupiny")
            show_success("pridat_sa")
            res_vsetky = api_request("GET", "/skupiny?vsetky=true")
            vsetky_skupiny = (
                res_vsetky.json()
                if res_vsetky is not None and res_vsetky.status_code == 200
                else []
            )
            moje_skupiny_ids = {s["id"] for s in skupiny}
            skupiny_na_pridanie = (
                vsetky_skupiny
                if je_admin
                else [s for s in vsetky_skupiny if s["id"] not in moje_skupiny_ids]
            )

            if skupiny_na_pridanie:
                with st.form("pridat_sa_form"):
                    vybrana_skupina_pridat = st.selectbox(
                        "Vyberte skupinu:",
                        skupiny_na_pridanie,
                        format_func=lambda s: f"{s['nazov']} (ID: {s['id']})"
                    )
                    odoslat = st.form_submit_button("Pridať sa")

                    if odoslat:
                        vysledok = api_request(
                            "POST",
                            f"/skupiny/{vybrana_skupina_pridat['id']}/pridat-sa"
                        )
                        if vysledok is not None:
                            if vysledok.status_code == 200:
                                set_success(
                                    "pridat_sa",
                                    vysledok.json().get(
                                        "message",
                                        f"Boli ste úspešne pridaný do skupiny '{vybrana_skupina_pridat['nazov']}'."
                                    )
                                )
                                st.rerun()
                            else:
                                st.error(extract_error_detail(vysledok))
            else:
                st.info("Ste členom všetkých dostupných skupín.")

            if je_admin:
                st.subheader("Správa skupín")
                if not skupiny:
                    show_success("skupina_vymazat")

                with st.expander("Vytvoriť novú skupinu", expanded=is_success_section("skupina_vytvorit")):
                    show_success("skupina_vytvorit")
                    with st.form("vytvorit_skupinu_form"):
                        nazov_skupiny = st.text_input("Názov skupiny")
                        popis_skupiny = st.text_area("Popis skupiny")
                        odoslat = st.form_submit_button("Vytvoriť skupinu")

                        if odoslat:
                            vysledok = api_request(
                                "POST",
                                "/skupiny",
                                {"nazov": nazov_skupiny, "popis": popis_skupiny}
                            )
                            if vysledok is not None:
                                if vysledok.status_code == 200:
                                    set_success("skupina_vytvorit", f"Skupina '{nazov_skupiny}' bola úspešne vytvorená.")
                                    st.rerun()
                                else:
                                    st.error(extract_error_detail(vysledok))

                if skupiny:
                    with st.expander("Upraviť skupinu", expanded=is_success_section("skupina_upravit")):
                        show_success("skupina_upravit")
                        vybrana_skupina_uprava = st.selectbox(
                            "Vyberte skupinu na úpravu:",
                            skupiny,
                            format_func=lambda s: f"{s['nazov']} (ID: {s['id']})",
                            key="uprava_skupiny"
                        )

                        with st.form("upravit_skupinu_form"):
                            novy_nazov = st.text_input(
                                "Nový názov",
                                value=vybrana_skupina_uprava["nazov"]
                            )
                            novy_popis = st.text_area(
                                "Nový popis",
                                value=vybrana_skupina_uprava.get("popis") or ""
                            )
                            odoslat = st.form_submit_button("Uložiť zmeny")

                            if odoslat:
                                vysledok = api_request(
                                    "PUT",
                                    f"/skupiny/{vybrana_skupina_uprava['id']}",
                                    {"nazov": novy_nazov, "popis": novy_popis}
                                )
                                if vysledok is not None:
                                    if vysledok.status_code == 200:
                                        set_success("skupina_upravit", f"Skupina '{novy_nazov}' bola úspešne upravená.")
                                        st.rerun()
                                    else:
                                        st.error(extract_error_detail(vysledok))

                    with st.expander("Vymazať skupinu", expanded=is_success_section("skupina_vymazat")):
                        show_success("skupina_vymazat")
                        skupina_na_vymazanie = st.selectbox(
                            "Vyberte skupinu:",
                            skupiny,
                            format_func=lambda s: f"{s['nazov']} (ID: {s['id']})",
                            key="vymazanie_skupiny"
                        )

                        if st.button("Vymazať skupinu", key="btn_vymazat_skupinu"):
                            vysledok = api_request(
                                "DELETE",
                                f"/skupiny/{skupina_na_vymazanie['id']}"
                            )
                            if vysledok is not None:
                                if vysledok.status_code == 200:
                                    set_success("skupina_vymazat", f"Skupina '{skupina_na_vymazanie['nazov']}' bola úspešne vymazaná.")
                                    st.rerun()
                                else:
                                    st.error(extract_error_detail(vysledok))

            if len(skupiny) == 0:
                st.info("Zatiaľ nemáte žiadne skupiny.")
            else:
                vybrana_skupina = st.selectbox(
                    "Vyberte študijnú skupinu:",
                    skupiny,
                    format_func=lambda s: f"{s['nazov']} (ID: {s['id']})",
                    key="vyber_skupiny"
                )

                st.subheader(f"Skupina: {vybrana_skupina['nazov']}")
                st.write(vybrana_skupina.get("popis") or "Bez popisu")

                skupina_id = vybrana_skupina["id"]

                response_ulohy = api_request("GET", f"/skupiny/{skupina_id}/ulohy")

                if response_ulohy is not None and response_ulohy.status_code == 200:
                    ulohy = response_ulohy.json()

                    st.subheader("Úlohy skupiny")

                    if len(ulohy) == 0:
                        st.info("Táto skupina zatiaľ nemá žiadne úlohy.")
                    else:
                        stavy = ["Všetky", "OPEN", "IN PROGRESS", "DONE"]
                        vybrany_stav = st.selectbox("Filtrovať podľa stavu:", stavy)

                        if vybrany_stav == "Všetky":
                            filtrovane_ulohy = ulohy
                        else:
                            filtrovane_ulohy = [
                                uloha for uloha in ulohy
                                if uloha["stav"] == vybrany_stav
                            ]

                        if filtrovane_ulohy:
                            df = pd.DataFrame(filtrovane_ulohy)
                            df["priradeny_meno"] = df["priradeny_meno"].fillna("-")
                            st.dataframe(
                                df[["id", "nazov", "popis", "stav", "termin", "priradeny_meno"]].rename(
                                    columns={
                                        "id": "ID",
                                        "nazov": "Názov",
                                        "popis": "Popis",
                                        "stav": "Stav",
                                        "termin": "Termín",
                                        "priradeny_meno": "Priradený"
                                    }
                                ),
                                hide_index=True
                            )
                        else:
                            st.info("Pre vybraný filter neexistujú žiadne úlohy.")

                        st.write(f"Počet zobrazených úloh: {len(filtrovane_ulohy)}")

                        volne_ulohy = [
                            u for u in ulohy
                            if u.get("priradeny_id") is None
                        ]
                        moje_ulohy = [
                            u for u in ulohy
                            if pouzivatel and u.get("priradeny_id") == pouzivatel["id"]
                        ]

                        st.subheader("Vziať úlohu")
                        show_success("uloha_vziat")
                        if volne_ulohy:
                            vybrana_volna = st.selectbox(
                                "Vyberte voľnú úlohu:",
                                volne_ulohy,
                                format_func=lambda u: f"{u['nazov']} (ID: {u['id']}, {u['stav']})",
                                key="vyber_volnej_ulohy"
                            )
                            if st.button("Vziať úlohu", key="btn_vziat_ulohu"):
                                vysledok = api_request(
                                    "PUT",
                                    f"/ulohy/{vybrana_volna['id']}",
                                    {
                                        "priradeny_id": pouzivatel["id"],
                                        "stav": "IN PROGRESS" if vybrana_volna["stav"] == "OPEN" else vybrana_volna["stav"]
                                    }
                                )
                                if vysledok is not None:
                                    if vysledok.status_code == 200:
                                        set_success(
                                            "uloha_vziat",
                                            f"Úloha '{vybrana_volna['nazov']}' bola úspešne priradená vám."
                                        )
                                        st.rerun()
                                    else:
                                        st.error(extract_error_detail(vysledok))
                        else:
                            st.info("V tejto skupine nie sú žiadne voľné úlohy.")

                        st.subheader("Upraviť stav mojej úlohy")
                        show_success("uloha_stav")
                        if moje_ulohy:
                            vybrana_moja = st.selectbox(
                                "Vyberte vašu úlohu:",
                                moje_ulohy,
                                format_func=lambda u: f"{u['nazov']} (ID: {u['id']}, {u['stav']})",
                                key="vyber_mojej_ulohy"
                            )
                            novy_stav_mojej = st.selectbox(
                                "Nový stav:",
                                ["OPEN", "IN PROGRESS", "DONE"],
                                index=["OPEN", "IN PROGRESS", "DONE"].index(vybrana_moja["stav"]),
                                key="novy_stav_mojej_ulohy"
                            )
                            if st.button("Uložiť stav", key="btn_ulozit_stav"):
                                vysledok = api_request(
                                    "PUT",
                                    f"/ulohy/{vybrana_moja['id']}",
                                    {"stav": novy_stav_mojej}
                                )
                                if vysledok is not None:
                                    if vysledok.status_code == 200:
                                        set_success(
                                            "uloha_stav",
                                            f"Stav úlohy '{vybrana_moja['nazov']}' bol úspešne zmenený na '{novy_stav_mojej}'."
                                        )
                                        st.rerun()
                                    else:
                                        st.error(extract_error_detail(vysledok))
                        else:
                            st.info("Zatiaľ nemáte v tejto skupine žiadne vzaté úlohy.")

                        pocet_open = sum(1 for u in ulohy if u["stav"] == "OPEN")
                        pocet_in_progress = sum(1 for u in ulohy if u["stav"] == "IN PROGRESS")
                        pocet_done = sum(1 for u in ulohy if u["stav"] == "DONE")
                        celkovy_pocet = len(ulohy)
                        percento_dokoncenia = (pocet_done / celkovy_pocet * 100) if celkovy_pocet else 0.0

                        col1, col2, col3 = st.columns(3)
                        col1.metric("Všetky úlohy", celkovy_pocet)
                        col2.metric("Dokončené úlohy", pocet_done)
                        col3.metric("Úspešnosť skupiny", f"{percento_dokoncenia:.1f} %")

                        df_stavy = pd.DataFrame({
                            "Stav": ["OPEN", "IN PROGRESS", "DONE"],
                            "Počet úloh": [pocet_open, pocet_in_progress, pocet_done]
                        })
                        st.bar_chart(df_stavy.set_index("Stav"))

                    if je_admin:
                        st.subheader("Import úloh zo súboru")

                        nahrany_subor = st.file_uploader(
                            "Vyberte CSV alebo JSON súbor",
                            type=["csv", "json"]
                        )

                        if nahrany_subor is not None and st.button("Importovať úlohy"):
                            files = {
                                "subor": (
                                    nahrany_subor.name,
                                    nahrany_subor.getvalue(),
                                    nahrany_subor.type or "application/octet-stream"
                                )
                            }
                            vysledok = api_request("POST", "/ulohy/import", files=files)

                            if vysledok is not None:
                                if vysledok.status_code == 200:
                                    st.session_state.import_vysledok = vysledok.json()
                                    st.rerun()
                                else:
                                    st.error(f"Import sa nepodaril: {extract_error_detail(vysledok)}")

                        if st.session_state.import_vysledok is not None:
                            data_import = st.session_state.import_vysledok
                            pocet_uspesnych = data_import.get("pocet_uspesnych", 0)
                            pocet_chybnych = data_import.get("pocet_chybnych", 0)
                            chybne_zaznamy = data_import.get("chybne_zaznamy", [])

                            st.success("Import úloh bol úspešne dokončený.")
                            c_imp1, c_imp2 = st.columns(2)
                            c_imp1.metric("Importované úlohy", pocet_uspesnych)
                            c_imp2.metric("Chybné záznamy", pocet_chybnych)

                            if chybne_zaznamy:
                                st.warning("Chybné záznamy neboli uložené:")
                                st.dataframe(pd.DataFrame(chybne_zaznamy), hide_index=True)

                            if st.button("Skryť výsledok importu"):
                                st.session_state.import_vysledok = None
                                st.rerun()

                        st.subheader("Správa úloh")
                        if not ulohy:
                            show_success("uloha_vymazat")

                        res_zoznam_pouz = api_request("GET", "/pouzivatelia")
                        zoznam_pouz = (
                            res_zoznam_pouz.json()
                            if res_zoznam_pouz is not None and res_zoznam_pouz.status_code == 200
                            else []
                        )
                        moznosti_priradenia = [None] + zoznam_pouz

                        with st.expander("Vytvoriť novú úlohu", expanded=is_success_section("uloha_vytvorit")):
                            show_success("uloha_vytvorit")
                            with st.form("vytvorit_ulohu_form"):
                                nazov_ulohy = st.text_input("Názov úlohy")
                                popis_ulohy = st.text_area("Popis úlohy")
                                stav_ulohy = st.selectbox(
                                    "Stav úlohy",
                                    ["OPEN", "IN PROGRESS", "DONE"]
                                )
                                termin_ulohy = st.date_input(
                                    "Termín úlohy",
                                    value=datetime.date.today()
                                )
                                priradeny_novy = st.selectbox(
                                    "Priradiť používateľovi",
                                    moznosti_priradenia,
                                    format_func=lambda u: "Nikto" if u is None else f"{u['meno']} ({u['email']})"
                                )
                                odoslat = st.form_submit_button("Vytvoriť úlohu")

                                if odoslat:
                                    vysledok = api_request(
                                        "POST",
                                        "/ulohy",
                                        {
                                            "skupina_id": skupina_id,
                                            "nazov": nazov_ulohy,
                                            "popis": popis_ulohy,
                                            "stav": stav_ulohy,
                                            "termin": termin_ulohy.isoformat(),
                                            "priradeny_id": priradeny_novy["id"] if priradeny_novy else None
                                        }
                                    )
                                    if vysledok is not None:
                                        if vysledok.status_code == 200:
                                            set_success("uloha_vytvorit", f"Úloha '{nazov_ulohy}' bola úspešne vytvorená.")
                                            st.rerun()
                                        else:
                                            st.error(extract_error_detail(vysledok))

                        if ulohy:
                            with st.expander("Upraviť úlohu", expanded=is_success_section("uloha_upravit")):
                                show_success("uloha_upravit")
                                vybrana_uloha = st.selectbox(
                                    "Vyberte úlohu:",
                                    ulohy,
                                    format_func=lambda u: f"{u['nazov']} (ID: {u['id']})",
                                    key="uprava_ulohy"
                                )

                                povodny_termin = vybrana_uloha.get("termin")
                                if povodny_termin:
                                    povodny_termin = datetime.date.fromisoformat(povodny_termin)
                                else:
                                    povodny_termin = datetime.date.today()

                                povodny_priradeny_id = vybrana_uloha.get("priradeny_id")
                                index_priradenia = 0
                                for idx, u in enumerate(moznosti_priradenia):
                                    if u is not None and u["id"] == povodny_priradeny_id:
                                        index_priradenia = idx
                                        break

                                with st.form("upravit_ulohu_form"):
                                    novy_nazov_ulohy = st.text_input(
                                        "Názov úlohy",
                                        value=vybrana_uloha["nazov"]
                                    )
                                    novy_popis_ulohy = st.text_area(
                                        "Popis úlohy",
                                        value=vybrana_uloha.get("popis") or ""
                                    )
                                    novy_stav_ulohy = st.selectbox(
                                        "Stav",
                                        ["OPEN", "IN PROGRESS", "DONE"],
                                        index=["OPEN", "IN PROGRESS", "DONE"].index(
                                            vybrana_uloha["stav"]
                                        )
                                    )
                                    novy_termin_ulohy = st.date_input(
                                        "Termín",
                                        value=povodny_termin
                                    )
                                    novy_priradeny = st.selectbox(
                                        "Priradiť používateľovi",
                                        moznosti_priradenia,
                                        index=index_priradenia,
                                        format_func=lambda u: "Nikto" if u is None else f"{u['meno']} ({u['email']})"
                                    )
                                    odoslat = st.form_submit_button("Uložiť zmeny")

                                    if odoslat:
                                        vysledok = api_request(
                                            "PUT",
                                            f"/ulohy/{vybrana_uloha['id']}",
                                            {
                                                "nazov": novy_nazov_ulohy,
                                                "popis": novy_popis_ulohy,
                                                "stav": novy_stav_ulohy,
                                                "termin": novy_termin_ulohy.isoformat(),
                                                "priradeny_id": novy_priradeny["id"] if novy_priradeny else None
                                            }
                                        )
                                        if vysledok is not None:
                                            if vysledok.status_code == 200:
                                                set_success("uloha_upravit", f"Úloha '{novy_nazov_ulohy}' bola úspešne upravená.")
                                                st.rerun()
                                            else:
                                                st.error(extract_error_detail(vysledok))

                            with st.expander("Vymazať úlohu", expanded=is_success_section("uloha_vymazat")):
                                show_success("uloha_vymazat")
                                uloha_na_vymazanie = st.selectbox(
                                    "Vyberte úlohu:",
                                    ulohy,
                                    format_func=lambda u: f"{u['nazov']} (ID: {u['id']})",
                                    key="vymazanie_ulohy"
                                )

                                if st.button("Vymazať úlohu", key="btn_vymazat_ulohu"):
                                    vysledok = api_request(
                                        "DELETE",
                                        f"/ulohy/{uloha_na_vymazanie['id']}"
                                    )
                                    if vysledok is not None:
                                        if vysledok.status_code == 200:
                                            set_success("uloha_vymazat", f"Úloha '{uloha_na_vymazanie['nazov']}' bola úspešne vymazaná.")
                                            st.rerun()
                                        else:
                                            st.error(extract_error_detail(vysledok))

                elif response_ulohy is not None:
                    st.error(extract_error_detail(response_ulohy, "Nepodarilo sa načítať úlohy skupiny."))

        elif response is not None:
            st.error(extract_error_detail(response, "Nepodarilo sa načítať skupiny."))

    with tab_analytika:
        st.header("Analytika študijných skupín a úloh")

        st.subheader("1. Aké je percento splnených úloh a rozloženie stavov v jednotlivých skupinách?")
        res_uspesnost = api_request("GET", "/analytika/uspesnost-skupin")

        if res_uspesnost is not None and res_uspesnost.status_code == 200:
            uspesnost_data = res_uspesnost.json()
            if uspesnost_data:
                df_uspesnost = pd.DataFrame(uspesnost_data)
                st.dataframe(
                    df_uspesnost.rename(columns={
                        "skupina_id": "ID skupiny",
                        "nazov": "Skupina",
                        "celkom": "Celkom",
                        "open": "OPEN",
                        "in_progress": "IN PROGRESS",
                        "done": "DONE",
                        "uspesnost_percent": "Úspešnosť (%)"
                    }),
                    hide_index=True
                )

                g_col1, g_col2 = st.columns(2)
                with g_col1:
                    st.caption("Úspešnosť splnenia úloh podľa skupiny (%)")
                    st.bar_chart(
                        df_uspesnost.set_index("nazov")[["uspesnost_percent"]]
                        .rename(columns={"uspesnost_percent": "Úspešnosť (%)"})
                    )
                with g_col2:
                    st.caption("Počet úloh podľa stavu v skupinách")
                    st.bar_chart(
                        df_uspesnost.set_index("nazov")[["open", "in_progress", "done"]]
                        .rename(columns={
                            "open": "OPEN",
                            "in_progress": "IN PROGRESS",
                            "done": "DONE"
                        })
                    )
            else:
                st.info("Žiadne dostupné skupiny pre výpočet úspešnosti.")
        elif res_uspesnost is not None:
            st.error(extract_error_detail(res_uspesnost, "Nepodarilo sa načítať analytiku úspešnosti."))

        st.divider()
        st.subheader("2. Koľko úloh je po termíne a ako sú rozložené termíny úloh v čase?")
        res_terminy = api_request("GET", "/analytika/terminy")

        if res_terminy is not None and res_terminy.status_code == 200:
            terminy_data = res_terminy.json()
            suhrn = terminy_data.get("suhrn", {})
            podla_datumu = terminy_data.get("podla_datumu", [])

            t_col1, t_col2, t_col3, t_col4 = st.columns(4)
            t_col1.metric("Po termíne", suhrn.get("po_termine", 0))
            t_col2.metric("Nadchádzajúce", suhrn.get("nadchadzajuce", 0))
            t_col3.metric("Bez termínu", suhrn.get("bez_terminu", 0))
            t_col4.metric("Dokončené", suhrn.get("dokoncene", 0))

            if podla_datumu:
                df_terminy = pd.DataFrame(podla_datumu)
                st.caption("Rozloženie dokončených a nedokončených úloh podľa dátumu termínu")
                st.bar_chart(
                    df_terminy.set_index("termin")[["dokoncene", "nedokoncene"]]
                    .rename(columns={
                        "dokoncene": "Dokončené",
                        "nedokoncene": "Nedokončené"
                    })
                )
                st.dataframe(
                    df_terminy.rename(columns={
                        "termin": "Termín",
                        "celkom": "Celkom",
                        "dokoncene": "Dokončené",
                        "nedokoncene": "Nedokončené",
                        "po_termine": "Po termíne"
                    }),
                    hide_index=True
                )
            else:
                st.info("Žiadne úlohy s nastaveným termínom.")
        elif res_terminy is not None:
            st.error(extract_error_detail(res_terminy, "Nepodarilo sa načítať analytiku termínov."))

        st.divider()
        st.subheader("3. Koľko členov a úloh pripadá na jednotlivé skupiny (priemerný počet úloh na člena)?")
        res_aktivita = api_request("GET", "/analytika/aktivita-skupin")

        if res_aktivita is not None and res_aktivita.status_code == 200:
            aktivita_data = res_aktivita.json()
            if aktivita_data:
                df_aktivita = pd.DataFrame(aktivita_data)
                st.dataframe(
                    df_aktivita.rename(columns={
                        "skupina_id": "ID skupiny",
                        "nazov": "Skupina",
                        "pocet_clenov": "Počet členov",
                        "pocet_uloh": "Počet úloh",
                        "priemer_uloh_na_clena": "Priemer úloh na člena"
                    }),
                    hide_index=True
                )
                st.caption("Porovnanie počtu členov a úloh v jednotlivých skupinách")
                st.bar_chart(
                    df_aktivita.set_index("nazov")[["pocet_clenov", "pocet_uloh"]]
                    .rename(columns={
                        "pocet_clenov": "Počet členov",
                        "pocet_uloh": "Počet úloh"
                    })
                )
            else:
                st.info("Žiadne dáta o aktivite skupín.")
        elif res_aktivita is not None:
            st.error(extract_error_detail(res_aktivita, "Nepodarilo sa načítať analytiku aktivity."))

    if tab_pouzivatelia is not None:
        with tab_pouzivatelia:
            st.header("Správa používateľov a rolí")
            show_success("pouzivatelia")
            res_users = api_request("GET", "/pouzivatelia")

            if res_users is not None and res_users.status_code == 200:
                pouzivatelia = res_users.json()
                st.dataframe(pd.DataFrame(pouzivatelia), hide_index=True)

                if pouzivatelia:
                    vybrany_pouzivatel = st.selectbox(
                        "Vyberte používateľa:",
                        pouzivatelia,
                        format_func=lambda u: f"{u['meno']} ({u['email']}) - {u['rola']}",
                        key="vyber_pouzivatela_rola"
                    )

                    with st.form("zmena_roly_form"):
                        nova_rola = st.selectbox(
                            "Nová rola:",
                            ["clen", "admin"],
                            index=["clen", "admin"].index(vybrany_pouzivatel["rola"])
                        )
                        odoslat = st.form_submit_button("Uložiť rolu")

                        if odoslat:
                            vysledok = api_request(
                                "PUT",
                                f"/pouzivatelia/{vybrany_pouzivatel['id']}/rola",
                                {"rola": nova_rola}
                            )
                            if vysledok is not None:
                                if vysledok.status_code == 200:
                                    set_success(
                                        "pouzivatelia",
                                        f"Rola používateľa '{vybrany_pouzivatel['meno']}' "
                                        f"bola úspešne zmenená na '{nova_rola}'."
                                    )
                                    st.rerun()
                                else:
                                    st.error(extract_error_detail(vysledok))
            elif res_users is not None:
                st.error(extract_error_detail(res_users, "Nepodarilo sa načítať používateľov."))
