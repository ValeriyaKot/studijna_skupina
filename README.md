# Študijná skupina

Webová dátová aplikácia na správu študijných skupín, úloh so stavmi (`OPEN`, `IN PROGRESS`, `DONE`) a analytiku splnenia úloh.

**GitHub repozitár:** [https://github.com/ValeriyaKot/studijna_skupina](https://github.com/ValeriyaKot/studijna_skupina)

## Čo aplikácia robí a pre koho je

Aplikácia je určená pre vysokoškolských študentov a vedúcich študijných skupín, ktorí potrebujú prehľadne organizovať spoločné učenie a sledovať priebeh úloh:

- **Člen (`clen`)** sa môže zaregistrovať, prihlásiť, pridať do študijnej skupiny z výberu dostupných skupín, prezerať úlohy vo svojich skupinách (vrátane filtrovania podľa stavu), vziať si voľnú úlohu, upravovať stav svojich vzatých úloh a sledovať analytické prehľady len za skupiny, ktorých je členom.
- **Administrátor (`admin`)** môže vytvárať, upravovať a mazať študijné skupiny aj úlohy, priraďovať úlohy používateľom, hromadne importovať úlohy z CSV alebo JSON súborov s validáciou jednotlivých záznamov, prezerať globálnu analytiku a meniť roly ostatných používateľov (`clen` / `admin`).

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
├── docs/               # Snímky obrazovky aplikácie a Swagger dokumentácie
├── tests/
│   └── test_api.py     # Unit testy (CRUD, validácia e-mailu a hesla, analytika)
├── requirements.txt    # Zoznam Python závislostí
└── README.md           # Dokumentácia projektu
```

---

## Ako aplikáciu spustiť

### 1. Príprava prostredia a inštalácia závislostí

```bash
git clone https://github.com/ValeriyaKot/studijna_skupina.git
cd studijna_skupina
python3 -m venv .venv
source .venv/bin/activate        # na Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Spustenie servera (1. terminál)

```bash
uvicorn server.api:app --reload
```

Pri prvom spustení server automaticky vytvorí databázu `studijna_skupina.duckdb`, všetky tabuľky a predvolený účet administrátora (ak v databáze ešte žiadny administrátor neexistuje).

**Testovacie prihlasovacie údaje (v priloženej databáze):**
- **Administrátor (`admin`):** `admin@studijna.sk` / `admin123`
- **Bežný používateľ (`clen`):** `valeriya@studijna.sk` / `heslo123`
- **Ďalší vzoroví členovia (`clen`):** `petra@studijna.sk`, `martin@studijna.sk`, `lucia@studijna.sk`, `tomas@studijna.sk`, `marek@studijna.sk`, `zuzana@studijna.sk`, `jakub@studijna.sk`, `nina@studijna.sk` (všetci majú heslo `heslo123`)

Nový používateľ sa dá kedykoľvek vytvoriť aj priamo cez formulár **Registrácia** (automaticky získa rolu `clen`).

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

```text
+-----------------------+   HTTP / JSON + JWT   +----------------------------------+   SQL (?)   +---------------------------+
|       Streamlit       | <-------------------> |        FastAPI + Pydantic        | <---------> |          DuckDB           |
|    (klient/app.py)    |                       | (api.py, auth.py, modely.py, db) |             | (studijna_skupina.duckdb) |
+-----------------------+                       +----------------------------------+             +---------------------------+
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
        INTEGER priradeny_id FK
    }

    pouzivatelia ||--o{ skupiny : "vytvára"
    pouzivatelia ||--o{ clenovia_skupin : "je členom"
    pouzivatelia ||--o{ ulohy : "má priradené"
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
| `GET` | `/skupiny` | Prihlásený | Zoznam skupín (admin vidí všetky, člen iba svoje; s `?vsetky=true` zoznam na výber pri pridaní sa) |
| `GET` | `/skupiny/{skupina_id}` | Prihlásený | Detail jednej skupiny (s kontrolou členstva) |
| `POST` | `/skupiny` | Admin | Vytvorenie novej študijnej skupiny |
| `PUT` | `/skupiny/{skupina_id}` | Admin | Úprava názvu a popisu skupiny |
| `DELETE` | `/skupiny/{skupina_id}` | Admin | Zmazanie skupiny (vrátane jej úloh a členstiev) |
| `POST` | `/skupiny/{skupina_id}/pridat-sa` | Prihlásený | Pridanie prihláseného používateľa do skupiny |
| `GET` | `/skupiny/{skupina_id}/ulohy` | Prihlásený | Zoznam úloh vybranej skupiny |
| `GET` | `/ulohy` | Prihlásený | Zoznam dostupných úloh s voliteľným filtrom `skupina_id` a `stav` |
| `GET` | `/ulohy/{uloha_id}` | Prihlásený | Detail jednej úlohy (s kontrolou prístupu) |
| `POST` | `/ulohy` | Admin | Vytvorenie novej úlohy (vrátane voliteľného priradenia používateľa) |
| `PUT` | `/ulohy/{uloha_id}` | Admin / Člen | Admin upravuje všetky polia; člen si môže vziať voľnú úlohu a meniť stav na svojich úlohách |
| `DELETE` | `/ulohy/{uloha_id}` | Admin | Zmazanie úlohy |
| `POST` | `/ulohy/import` | Admin | Hromadný import úloh z CSV alebo JSON s validáciou každého záznamu |
| `GET` | `/analytika/uspesnost-skupin` | Prihlásený | SQL agregácia úspešnosti a počtov úloh podľa stavu v skupinách |
| `GET` | `/analytika/terminy` | Prihlásený | SQL prehľad omeškaných a nadchádzajúcich úloh a rozloženie termínov |
| `GET` | `/analytika/aktivita-skupin` | Prihlásený | SQL agregácia počtu členov, počtu úloh a priemeru úloh na člena |

**Chybové kódy API:** `401` (neprihlásený / neplatný token), `403` (nedostatočné oprávnenie alebo chýbajúci prístup ku skupine), `404` (skupina, úloha alebo používateľ neexistuje), `422` (neplatné vstupné dáta podľa Pydantic schémy).

---

## Popis práce s aplikáciou a snímky obrazovky

### 1. Prihlásenie, registrácia a Swagger dokumentácia
Neprihlásený používateľ sa môže zaregistrovať (automaticky dostane rolu `clen`) alebo prihlásiť. Všetky endpointy sú zdokumentované na `/docs`.

![Prihlásenie používateľa](docs/login.png)
![Registrácia používateľa](docs/registracia.png)
![Swagger dokumentácia API](docs/swagger.png)

### 2. Práca v role člena (`clen`)
Po prihlásení vidí člen iba záložky **Skupiny a úlohy** a **Analytika**. Pred pridaním sa do skupiny nevidí úlohy cudzích skupín. Po pridaní sa do vybranej skupiny vidí jej úlohy, môže ich filtrovať podľa stavu, vziať si voľnú úlohu a meniť stav na svojich vzatých úlohách.

![Prihlásenie člena bez skupín](docs/clen_prihlasenie.png)
![Pridanie sa do skupiny](docs/clen_pridat_sa.png)
![Vzatie úlohy a zmena jej stavu](docs/clen_vziat_ulohu.png)

### 3. Správa skupín, úloh a import v role administrátora (`admin`)
Administrátor má prístup k vytváraniu, úprave a mazaniu skupín aj úloh, filtrovaniu tabuľky úloh, hromadnému importu CSV/JSON s validáciou (chybné záznamy sa neuložia a zobrazia sa aj s dôvodom) a k záložke **Používatelia** na zmenu rolí.

![Prehľad administrátora](docs/admin_prehlad.png)
![Vytvorenie novej skupiny](docs/skupina_vytvorit.png)
![Úprava skupiny](docs/skupina_upravit.png)
![Vymazanie skupiny](docs/skupina_vymazat.png)
![Tabuľka úloh a filtrovanie podľa stavu](docs/ulohy_filter.png)
![Import úloh z CSV s validáciou chýb](docs/import_csv.png)
![Vytvorenie novej úlohy](docs/uloha_vytvorit.png)
![Úprava úlohy](docs/uloha_upravit.png)
![Vymazanie úlohy](docs/uloha_vymazat.png)
![Správa používateľov a rolí](docs/pouzivatelia.png)

### 4. Analytické prehľady a grafy
Záložka **Analytika** zobrazuje výsledky 3 SQL dotazov v tabuľkách, metrikách a grafoch.

![Analytika 1 - Úspešnosť a rozloženie stavov](docs/analytika_uspesnost.png)
![Analytika 2 - Termíny a úlohy po termíne](docs/analytika_terminy.png)
![Analytika 3 - Počet členov a úloh v skupinách](docs/analytika_aktivita.png)

---

## Analytické otázky a odpovede

Všetky tri analytické otázky sú vyhodnocované priamo SQL agregačnými dotazmi v DuckDB na serveri a rešpektujú oprávnenia prihláseného používateľa.

### 1. Aké je percento splnených úloh a rozloženie stavov v jednotlivých študijných skupinách?
- **Endpoint:** `GET /analytika/uspesnost-skupin`
- **Spôsob výpočtu:** SQL `LEFT JOIN` tabuliek `skupiny` a `ulohy` s `GROUP BY` podľa skupiny, podmienečným sčítaním `SUM(CASE WHEN stav = ...)` pre stavy `OPEN`, `IN PROGRESS`, `DONE` a výpočtom percentuálnej úspešnosti.
- **Odpoveď na testovacích dátach:** Najvyššiu úspešnosť dosiahla skupina `Pocitacove siete` (**71,4 %**, 5 zo 7 úloh dokončených), nasledovala skupina `Algoritmy a programovanie` (**30,8 %**, 4 z 13 úloh `DONE`, 4 `IN PROGRESS`, 5 `OPEN`) a `Databazove systemy` (**27,3 %**, 3 z 11 úloh `DONE`, 4 `IN PROGRESS`, 4 `OPEN`). Výsledky sú zobrazené v tabuľke a dvoch stĺpcových grafoch.

### 2. Koľko úloh je po termíne (nesplnených po deadlajne) a ako sú rozložené termíny úloh v čase?
- **Endpoint:** `GET /analytika/terminy`
- **Spôsob výpočtu:** SQL porovnanie stĺpca `termin` s `CURRENT_DATE` a stavom `stav != 'DONE'` pre rozdelenie úloh na omeškané, nadchádzajúce, bez termínu a dokončené, doplnené o zoskupenie `GROUP BY termin` na časové rozloženie.
- **Odpoveď na testovacích dátach:** V databáze boli **4 úlohy po termíne**, **12 nadchádzajúcich nedokončených úloh**, **3 úlohy bez termínu** a **12 dokončených úloh**. Časový graf podľa dátumu termínu prehľadne odhaľuje najvyťaženejšie dni aj omeškané termíny.

### 3. Koľko členov a úloh pripadá na jednotlivé študijné skupiny (priemerný počet úloh na člena)?
- **Endpoint:** `GET /analytika/aktivita-skupin`
- **Spôsob výpočtu:** SQL dotaz nad väzbou M:N (`skupiny` + `clenovia_skupin` + `ulohy`) využívajúci `COUNT(DISTINCT pouzivatel_id)`, `COUNT(DISTINCT ulohy.id)` a podiel úloh na jedného člena.
- **Odpoveď na testovacích dátach:** Najvyššie priemerné zaťaženie na člena mala skupina `Databazove systemy` (5 členov, 11 úloh → **2,20 úlohy na člena**), tesne za ňou `Algoritmy a programovanie` (6 členov, 13 úloh → **2,17 úlohy na člena**) a najmenej zaťažená bola skupina `Pocitacove siete` (4 členovia, 7 úloh → **1,75 úlohy na člena**).



