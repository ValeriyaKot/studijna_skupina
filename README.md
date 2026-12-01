# Študijná skupina

Webová dátová aplikácia na správu študijných skupín, úloh so stavmi (`OPEN`, `IN PROGRESS`, `DONE`) a analytiku splnenia úloh.

## Čo aplikácia robí a pre koho je

Aplikácia je určená pre vysokoškolských študentov a vedúcich študijných skupín, ktorí potrebujú prehľadne organizovať spoločné učenie a sledovať priebeh úloh:

- **Člen (`clen`)** sa môže zaregistrovať, prihlásiť, pridať do študijnej skupiny podľa jej ID, prezerať úlohy vo svojich skupinách (vrátane filtrovania podľa stavu) a sledovať analytické prehľady len za skupiny, ktorých je členom.
- **Administrátor (`admin`)** môže vytvárať, upravovať a mazať študijné skupiny aj úlohy, hromadne importovať úlohy z CSV alebo JSON súborov s validáciou jednotlivých záznamov, prezerať globálnu analytiku a meniť roly ostatných používateľov (`clen` / `admin`).

Všetku kontrolu prístupu, validáciu vstupov a SQL dotazy zabezpečuje výhradne server (FastAPI). Klient (Streamlit) pracuje s dátami iba cez REST API.

---

## Štruktúra repozitára

```text
studijna_skupina/
├── server/
│   ├── api.py          # FastAPI endpointy (auth, CRUD, import, analytika)
│   ├── auth.py         # Hashovanie hesiel (bcrypt) a JWT autentifikácia
│   ├── db.py           # Pripojenie k DuckDB, vytvorenie tabuliek a predvoleného admina
│   └── modely.py       # Pydantic modely a validácia vstupov
├── klient/
│   └── app.py          # Používateľské rozhranie v Streamlite
├── data/
│   ├── ulohy.csv       # Vzorový CSV súbor na import úloh (obsahuje aj 2 chybné záznamy)
│   └── ulohy.json      # Vzorový JSON súbor na import úloh (obsahuje aj 2 chybné záznamy)
├── tests/
│   └── test_api.py     # Unit testy (CRUD, validácia e-mailu a hesla, analytika)
├── requirements.txt    # Zoznam Python závislostí
└── README.md           # Dokumentácia projektu
```

---

## Ako aplikáciu spustiť

### 1. Príprava prostredia a inštalácia závislostí

```bash
git clone <URL_REPOZITARA>
cd studijna_skupina
python3 -m venv .venv
source .venv/bin/activate        # na Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Spustenie servera (1. terminál)

```bash
uvicorn server.api:app --reload
```

Pri prvom spustení server automaticky vytvorí databázu `studijna_skupina.duckdb`, všetky tabuľky a predvolený účet administrátora (ak v databáze ešte žiadny administrátor neexistuje):

- **E-mail:** `admin@studijna.sk`
- **Heslo:** `admin123`

Interaktívna Swagger dokumentácia API je dostupná na adrese: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

### 3. Spustenie klientskej aplikácie (2. terminál)

```bash
streamlit run klient/app.py
```

Aplikácia sa otvorí v prehliadači na adrese [http://localhost:8501](http://localhost:8501).

### 4. Spustenie unit testov

Unit testy využívajú štandardný modul `unittest` a bežia nad izolovanou dočasnou DuckDB databázou, takže nemenia hlavný databázový súbor. Overujú validáciu e-mailu a hesla (`bcrypt`), všetky CRUD operácie pre skupiny aj úlohy a všetky 3 analytické SQL dotazy.

```bash
python -m unittest discover -s tests -v
```

---

## Diagram architektúry

```mermaid
flowchart LR
    UI["Streamlit (klient/app.py)"]
    API["FastAPI + Pydantic (server/api.py, auth.py, modely.py)"]
    DB[("DuckDB (studijna_skupina.duckdb)")]

    UI -- "HTTP / JSON + Bearer JWT token" --> API
    API -- "JSON odpovede a chybové kódy" --> UI
    API -- "Parametrizované SQL dotazy (?)" --> DB
    DB -- "Výsledky dotazov a agregácií" --> API
```

---

## ER diagram databázy

Vzťah medzi používateľmi a študijnými skupinami je **M:N** (mnoho k mnohým) realizovaný cez spojovaciu tabuľku `clenovia_skupin`.

```mermaid
erDiagram
    pouzivatelia {
        INTEGER id PK
        VARCHAR meno
        VARCHAR email UK
        VARCHAR heslo_hash
        VARCHAR rola
    }

    skupiny {
        INTEGER id PK
        VARCHAR nazov
        VARCHAR popis
        INTEGER vytvoril_id FK
    }

    clenovia_skupin {
        INTEGER pouzivatel_id PK, FK
        INTEGER skupina_id PK, FK
    }

    ulohy {
        INTEGER id PK
        INTEGER skupina_id FK
        VARCHAR nazov
        VARCHAR popis
        VARCHAR stav
        DATE termin
    }

    pouzivatelia ||--o{ skupiny : "vytvára"
    pouzivatelia ||--o{ clenovia_skupin : "je členom"
    skupiny ||--o{ clenovia_skupin : "obsahuje"
    skupiny ||--o{ ulohy : "má úlohy"
```

---

## Zoznam REST API endpointov

Kompletná interaktívna dokumentácia je dostupná na [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

| Metóda | Endpoint | Prístup | Popis |
|---|---|---|---|
| `POST` | `/register` | Verejný | Registrácia nového používateľa (vždy s rolou `clen`, heslo uložené ako `bcrypt` hash) |
| `POST` | `/login` | Verejný | Prihlásenie a získanie JWT tokenu |
| `GET` | `/me` | Prihlásený | Informácie o aktuálne prihlásenom používateľovi |
| `GET` | `/pouzivatelia` | Admin | Zoznam všetkých používateľov |
| `PUT` | `/pouzivatelia/{user_id}/rola` | Admin | Zmena roly používateľa (`clen` / `admin`) |
| `GET` | `/skupiny` | Prihlásený | Zoznam skupín (admin vidí všetky, člen iba svoje) |
| `GET` | `/skupiny/{skupina_id}` | Prihlásený | Detail jednej skupiny (s kontrolou členstva) |
| `POST` | `/skupiny` | Admin | Vytvorenie novej študijnej skupiny |
| `PUT` | `/skupiny/{skupina_id}` | Admin | Úprava názvu a popisu skupiny |
| `DELETE` | `/skupiny/{skupina_id}` | Admin | Zmazanie skupiny (vrátane jej úloh a členstiev) |
| `POST` | `/skupiny/{skupina_id}/pridat-sa` | Prihlásený | Pridanie prihláseného používateľa do skupiny |
| `GET` | `/skupiny/{skupina_id}/ulohy` | Prihlásený | Zoznam úloh vybranej skupiny |
| `GET` | `/ulohy` | Prihlásený | Zoznam dostupných úloh s voliteľným filtrom `skupina_id` a `stav` |
| `GET` | `/ulohy/{uloha_id}` | Prihlásený | Detail jednej úlohy (s kontrolou prístupu) |
| `POST` | `/ulohy` | Admin | Vytvorenie novej úlohy |
| `PUT` | `/ulohy/{uloha_id}` | Admin | Úprava úlohy (názov, popis, stav, termín) |
| `DELETE` | `/ulohy/{uloha_id}` | Admin | Zmazanie úlohy |
| `POST` | `/ulohy/import` | Admin | Hromadný import úloh z CSV alebo JSON s validáciou každého záznamu |
| `GET` | `/analytika/uspesnost-skupin` | Prihlásený | SQL agregácia úspešnosti a počtov úloh podľa stavu v skupinách |
| `GET` | `/analytika/terminy` | Prihlásený | SQL prehľad omeškaných a nadchádzajúcich úloh a rozloženie termínov |
| `GET` | `/analytika/aktivita-skupin` | Prihlásený | SQL agregácia počtu členov, počtu úloh a priemeru úloh na člena |

**Chybové kódy API:** `401` (neprihlásený / neplatný token), `403` (nedostatočné oprávnenie alebo chýbajúci prístup ku skupine), `404` (skupina, úloha alebo používateľ neexistuje), `422` (neplatné vstupné dáta podľa Pydantic schémy).

---

## Popis práce s aplikáciou a snímky obrazovky

1. **Prihlásenie a registrácia:** Neprihlásený používateľ sa môže zaregistrovať (automaticky dostane rolu `clen`) alebo prihlásiť. Po prihlásení sa v ľavom bočnom paneli zobrazí meno, e-mail, rola a tlačidlo na odhlásenie.
2. **Skupiny a úlohy:** Používateľ si vyberie skupinu, prezrie si tabuľku úloh a môže ich filtrovať podľa stavu (`Všetky`, `OPEN`, `IN PROGRESS`, `DONE`). Člen sa môže pridať do skupiny podľa jej ID. Administrátor má navyše formuláre na pridávanie, úpravu a mazanie skupín aj úloh a nahrávanie súborov CSV/JSON (`data/ulohy.csv`, `data/ulohy.json`), pričom chybné záznamy sa neuložia a zobrazia sa v tabuľke aj s dôvodom chyby.
3. **Analytika:** Záložka zobrazuje výsledky 3 analytických SQL dotazov v prehľadných tabuľkách, metrikách a grafoch.
4. **Používatelia (len pre admina):** Záložka umožňuje prezerať registrovaných používateľov a meniť ich rolu medzi `clen` a `admin`.

> **Poznámka k snímkam obrazovky:** Po spustení aplikácie pridajte snímky obrazovky do priečinka `docs/` a doplňte odkazy nižšie (napr. prihlásenie, prehľad úloh a import, analytické grafy):
> - `![Prihlásenie](docs/login.png)`
> - `![Skupiny a úlohy](docs/ulohy.png)`
> - `![Analytika](docs/analytika.png)`

---

## Analytické otázky a odpovede

Všetky tri analytické otázky sú vyhodnocované priamo SQL agregačnými dotazmi v DuckDB na serveri a rešpektujú oprávnenia prihláseného používateľa.

### 1. Aké je percento splnených úloh a rozloženie stavov v jednotlivých študijných skupinách?
- **Endpoint:** `GET /analytika/uspesnost-skupin`
- **Spôsob výpočtu:** SQL `LEFT JOIN` tabuliek `skupiny` a `ulohy` s `GROUP BY` podľa skupiny, podmienečným sčítaním `SUM(CASE WHEN stav = ...)` pre stavy `OPEN`, `IN PROGRESS`, `DONE` a výpočtom percentuálnej úspešnosti.
- **Odpoveď na testovacích dátach:** Skupiny sa dajú priamo porovnať podľa miery dokončenia úloh. Na vzorových dátach mala skupina `Mat3` celkovo 12 úloh rozdelených rovnomerne medzi stavy (4 `OPEN`, 4 `IN PROGRESS`, 4 `DONE`), čo predstavuje úspešnosť **33,3 %**, zatiaľ čo novo založená skupina `Alpr` mala 0 úloh (0,0 %). V aplikácii sú výsledky zobrazené v tabuľke a v dvoch stĺpcových grafoch.

### 2. Koľko úloh je po termíne (nesplnených po deadlajne) a ako sú rozložené termíny úloh v čase?
- **Endpoint:** `GET /analytika/terminy`
- **Spôsob výpočtu:** SQL porovnanie stĺpca `termin` s `CURRENT_DATE` a stavom `stav != 'DONE'` pre rozdelenie úloh na omeškané, nadchádzajúce, bez termínu a dokončené, doplnené o zoskupenie `GROUP BY termin` na časové rozloženie.
- **Odpoveď na testovacích dátach:** V testovacej databáze bolo **0 úloh po termíne**, **8 nadchádzajúcich nedokončených úloh** a **4 dokončené úlohy**. Najväčšia koncentrácia termínov pripadala na 5. 12. a 6. 12. (po 3 úlohy denne), čo v grafe umožňuje včas identifikovať vyťažené dni.

### 3. Koľko členov a úloh pripadá na jednotlivé študijné skupiny (priemerný počet úloh na člena)?
- **Endpoint:** `GET /analytika/aktivita-skupin`
- **Spôsob výpočtu:** SQL dotaz nad väzbou M:N (`skupiny` + `clenovia_skupin` + `ulohy`) využívajúci `COUNT(DISTINCT pouzivatel_id)`, `COUNT(DISTINCT ulohy.id)` a podiel úloh na jedného člena.
- **Odpoveď na testovacích dátach:** Dotaz odhaľuje zaťaženie jednotlivých skupín — skupina `Mat3` mala pri 1 členovi priradených 12 úloh (priemer **12,0 úlohy na člena**), zatiaľ čo `Alpr` mala 1 člena a 0 úloh. Po pridaní ďalších študentov do skupiny sa priemerné zaťaženie automaticky prepočíta a porovná v stĺpcovom grafe.



