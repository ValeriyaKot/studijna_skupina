
import streamlit as st
import requests
import pandas as pd
import datetime


API_URL = "http://127.0.0.1:8000"


st.set_page_config(
    page_title="Studijna skupina",
    page_icon="📚",
    layout="wide"
)


if "token" not in st.session_state:
    st.session_state.token = None

if "pouzivatel" not in st.session_state:
    st.session_state.pouzivatel = None



def api_request(method, endpoint, data=None):
    headers = {}

    if st.session_state.token:
        headers["Authorization"] = (
            f"Bearer {st.session_state.token}"
        )

    try:
        response = requests.request(
            method,
            f"{API_URL}{endpoint}",
            json=data,
            headers=headers
        )

        return response

    except requests.exceptions.ConnectionError:
        st.error("Server nie je dostupny.")
        return None


st.title("📚 Študijná skupina")
st.write("Aplikácia na správu študijných skupín a úloh.")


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
            heslo = st.text_input(
                "Heslo",
                type="password"
            )

            odoslat = st.form_submit_button("Prihlásiť sa")

        if odoslat:
            response = api_request(
                "POST",
                "/login",
                {
                    "email": email,
                    "heslo": heslo
                }
            )

            if response is not None:

                if response.status_code == 200:
                    vysledok = response.json()

                    st.session_state.token = (
                        vysledok["access_token"]
                    )


                    user_response = api_request(
                        "GET",
                        "/me"
                    )

                    if user_response is not None:
                        st.session_state.pouzivatel = (
                            user_response.json()
                        )

                    st.success("Prihlásenie bolo úspešné.")
                    st.rerun()

                else:
                    st.error("Nesprávny e-mail alebo heslo.")


    else:

        st.subheader("Registrácia používateľa")

        with st.form("register_form"):
            meno = st.text_input("Meno")
            email = st.text_input("E-mail")
            heslo = st.text_input(
                "Heslo",
                type="password"
            )

            odoslat = st.form_submit_button("Registrovať sa")

        if odoslat:
            response = api_request(
                "POST",
                "/register",
                {
                    "meno": meno,
                    "email": email,
                    "heslo": heslo
                }
            )

            if response is not None:

                if response.status_code == 200:
                    st.success(
                        "Registrácia bola úspešná. "
                        "Teraz sa môžete prihlásiť."
                    )

                else:
                    try:
                        chyba = response.json()["detail"]
                    except Exception:
                        chyba = "Registracia sa nepodarila."

                    st.error(chyba)


else:
    pouzivatel = st.session_state.pouzivatel


    st.sidebar.subheader("Používateľ")

    if pouzivatel:
        st.sidebar.write(f"Meno: {pouzivatel['meno']}")
        st.sidebar.write(f"Rola: {pouzivatel['rola']}")


    if st.sidebar.button("Odhlásiť sa"):
        st.session_state.token = None
        st.session_state.pouzivatel = None
        st.rerun()

    st.title("Prehľad študijných skupín")


    response = api_request("GET", "/skupiny")

    if response is not None and response.status_code == 200:
        skupiny = response.json()

        if pouzivatel and pouzivatel["rola"] != "admin":
            with st.expander("Pridať sa do skupiny"):
                with st.form("pridat_sa_form"):
                    skupina_id_nova = st.number_input(
                        "ID skupiny",
                        min_value=1,
                        step=1
                    )

                    odoslat = st.form_submit_button("Pridať sa")

                    if odoslat:
                        vysledok = api_request(
                            "POST",
                            f"/skupiny/{int(skupina_id_nova)}/pridat-sa"
                        )

                        if vysledok is not None:
                            if vysledok.status_code == 200:
                                st.success("Boli ste pridaný do skupiny.")
                                st.rerun()
                            else:
                                st.error(vysledok.json().get("detail", "Chyba"))


        if pouzivatel and pouzivatel["rola"] == "admin":
            st.header("Správa skupín")


            with st.expander("Vytvoriť novú skupinu"):
                with st.form("vytvorit_skupinu_form"):
                    nazov_skupiny = st.text_input("Názov skupiny")
                    popis_skupiny = st.text_area("Popis skupiny")

                    odoslat = st.form_submit_button("Vytvoriť skupinu")

                    if odoslat:
                        data = {
                            "nazov": nazov_skupiny,
                            "popis": popis_skupiny
                        }

                        vysledok = api_request(
                            "POST",
                            "/skupiny",
                            data
                        )

                        if vysledok is not None:
                            if vysledok.status_code == 200:
                                st.success("Skupina bola vytvorená.")
                                st.rerun()
                            else:
                                st.error(vysledok.json().get("detail", "Chyba"))


            if skupiny:
                with st.expander("Upraviť skupinu"):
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
                            data = {
                                "nazov": novy_nazov,
                                "popis": novy_popis
                            }

                            vysledok = api_request(
                                "PUT",
                                f"/skupiny/{vybrana_skupina_uprava['id']}",
                                data
                            )

                            if vysledok is not None:
                                if vysledok.status_code == 200:
                                    st.success("Skupina bola upravená.")
                                    st.rerun()
                                else:
                                    st.error(vysledok.json().get("detail", "Chyba"))

                with st.expander("Vymazať skupinu"):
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
                                st.success("Skupina bola vymazaná.")
                                st.rerun()
                            else:
                                st.error(vysledok.json().get("detail", "Chyba"))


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


            response_ulohy = api_request(
                "GET",
                f"/skupiny/{skupina_id}/ulohy"
            )

            if response_ulohy is not None and response_ulohy.status_code == 200:
                ulohy = response_ulohy.json()

                st.subheader("Úlohy skupiny")

                if len(ulohy) == 0:
                    st.info("Táto skupina zatiaľ nemá žiadne úlohy.")

                else:
                    stavy = ["Všetky", "OPEN", "IN PROGRESS", "DONE"]

                    vybrany_stav = st.selectbox(
                        "Filtrovať podľa stavu:",
                        stavy
                    )

                    if vybrany_stav == "Všetky":
                        filtrovane_ulohy = ulohy
                    else:
                        filtrovane_ulohy = [
                            uloha for uloha in ulohy
                            if uloha["stav"] == vybrany_stav
                        ]

                    df = pd.DataFrame(filtrovane_ulohy)

                    st.dataframe(
                        df,
                        use_container_width=True,
                        hide_index=True
                    )

                    st.write(
                        f"Počet zobrazených úloh: {len(filtrovane_ulohy)}"
                    )

                    st.header("Štatistiky úloh")
                    pocet_open = 0
                    pocet_in_progress = 0
                    pocet_done = 0

                    for uloha in ulohy:
                        if uloha["stav"] == "OPEN":
                            pocet_open += 1

                        elif uloha["stav"] == "IN PROGRESS":
                            pocet_in_progress += 1

                        elif uloha["stav"] == "DONE":
                            pocet_done += 1


                    df_stavy = pd.DataFrame({
                        "Stav": ["OPEN", "IN PROGRESS", "DONE"],
                        "Počet úloh": [
                            pocet_open,
                            pocet_in_progress,
                            pocet_done
                        ]
                    })

                    st.subheader("Počet úloh podľa stavu")

                    st.bar_chart(
                        df_stavy.set_index("Stav")
                    )

                    celkovy_pocet = len(ulohy)
                    dokoncene_ulohy = pocet_done
                    nedokoncene_ulohy = celkovy_pocet - dokoncene_ulohy

                    if celkovy_pocet > 0:
                        percento_dokoncenia = (
                                                      dokoncene_ulohy / celkovy_pocet
                                              ) * 100
                    else:
                        percento_dokoncenia = 0

                    col1, col2, col3 = st.columns(3)

                    col1.metric(
                        "Všetky úlohy",
                        celkovy_pocet
                    )

                    col2.metric(
                        "Dokončené úlohy",
                        dokoncene_ulohy
                    )

                    col3.metric(
                        "Úspešnosť",
                        f"{percento_dokoncenia:.1f} %"
                    )

                    df_dokoncenie = pd.DataFrame({
                        "Výsledok": ["Dokončené", "Nedokončené"],
                        "Počet úloh": [
                            dokoncene_ulohy,
                            nedokoncene_ulohy
                        ]
                    })

                    st.subheader("Dokončené a nedokončené úlohy")

                    st.bar_chart(
                        df_dokoncenie.set_index("Výsledok")
                    )


                if pouzivatel and pouzivatel["rola"] == "admin":

                    st.subheader("Import úloh zo súboru")

                    nahrany_subor = st.file_uploader(
                        "Vyberte CSV alebo JSON súbor",
                        type=["csv", "json"]
                    )

                    if nahrany_subor is not None:

                        if st.button("Importovať úlohy"):

                            headers = {
                                "Authorization": f"Bearer {st.session_state.token}"
                            }

                            files = {

                                "subor": (
                                    nahrany_subor.name,
                                    nahrany_subor.getvalue(),
                                    nahrany_subor.type
                                )

                            }

                            try:
                                vysledok = requests.post(
                                    f"{API_URL}/ulohy/import",
                                    headers=headers,
                                    files=files
                                )

                                if vysledok.status_code == 200:
                                    data = vysledok.json()

                                    st.success(
                                        data.get("sprava", data.get("message", "Import bol úspešný."))
                                    )

                                    importovane = data.get(
                                        "importovane",
                                        data.get("pocet_importovanych", data.get("imported", 0))
                                    )
                                    st.write(f"Importované úlohy: {importovane}")

                                    chyby = data.get("chyby", data.get("errors", []))
                                    st.write(f"Chybné záznamy: {len(chyby)}")

                                    if chyby:
                                        st.warning("Niektoré úlohy sa nepodarilo importovať:")
                                        for chyba in chyby:
                                            st.write(chyba)

                                else:
                                    try:
                                        chyba = vysledok.json().get("detail", vysledok.text)
                                    except ValueError:
                                        chyba = vysledok.text
                                    st.error(f"Import sa nepodaril: {chyba}")

                            except requests.exceptions.ConnectionError:
                                st.error("Server nie je dostupný.")

                    st.header("Správa úloh")


                    with st.expander("Vytvoriť novú úlohu"):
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

                            odoslat = st.form_submit_button("Vytvoriť úlohu")

                            if odoslat:
                                data = {
                                    "skupina_id": skupina_id,
                                    "nazov": nazov_ulohy,
                                    "popis": popis_ulohy,
                                    "stav": stav_ulohy,
                                    "termin": termin_ulohy.isoformat()
                                }

                                vysledok = api_request(
                                    "POST",
                                    "/ulohy",
                                    data
                                )

                                if vysledok is not None:
                                    if vysledok.status_code == 200:
                                        st.success("Úloha bola vytvorená.")
                                        st.rerun()
                                    else:
                                        st.error(vysledok.json().get("detail", "Chyba"))


                    if ulohy:
                        with st.expander("Upraviť úlohu"):
                            vybrana_uloha = st.selectbox(
                                "Vyberte úlohu:",
                                ulohy,
                                format_func=lambda u: f"{u['nazov']} (ID: {u['id']})",
                                key="uprava_ulohy"
                            )

                            povodny_termin = vybrana_uloha.get("termin")

                            if povodny_termin:
                                povodny_termin = datetime.date.fromisoformat(
                                    povodny_termin
                                )
                            else:
                                povodny_termin = datetime.date.today()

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

                                odoslat = st.form_submit_button("Uložiť zmeny")

                                if odoslat:
                                    data = {
                                        "nazov": novy_nazov_ulohy,
                                        "popis": novy_popis_ulohy,
                                        "stav": novy_stav_ulohy,
                                        "termin": novy_termin_ulohy.isoformat()
                                    }

                                    vysledok = api_request(
                                        "PUT",
                                        f"/ulohy/{vybrana_uloha['id']}",
                                        data
                                    )

                                    if vysledok is not None:
                                        if vysledok.status_code == 200:
                                            st.success("Úloha bola upravená.")
                                            st.rerun()
                                        else:
                                            st.error(vysledok.json().get("detail", "Chyba"))


                        with st.expander("Vymazať úlohu"):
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
                                        st.success("Úloha bola vymazaná.")
                                        st.rerun()
                                    else:
                                        st.error(vysledok.json().get("detail", "Chyba"))

            else:
                st.error("Nepodarilo sa načítať úlohy skupiny.")

    elif response is not None:
        st.error("Nepodarilo sa načítať skupiny.")

