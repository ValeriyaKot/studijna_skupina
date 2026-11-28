
import streamlit as st
import requests
import pandas as pd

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
        st.sidebar.write(
            f"Meno: {pouzivatel['meno']}"
        )
        st.sidebar.write(
            f"Rola: {pouzivatel['rola']}"
        )

    # Odhlasenie
    if st.sidebar.button("Odhlásiť sa"):
        st.session_state.token = None
        st.session_state.pouzivatel = None
        st.rerun()

    st.success("Ste prihlásený.")
    st.write("Vitajte v aplikácii!")
