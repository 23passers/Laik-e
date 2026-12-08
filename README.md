# laik-e – a Farmer/Producer marketplace

SWE5307 Web Design and Programming – Assessment 2 (implementation of the
Assessment 1 design).

laik-e lets local producers publish their weekly products, so members can
order from several producers in one basket and collect everything from one
pick-up point. Transporters move the orders from the farms to the pick-up
points, and administrators keep the platform safe.

## Technologies

| Part      | Technology                                             |
|-----------|--------------------------------------------------------|
| Backend   | Python 3, Flask                                        |
| Database  | SQLite (built into Python)                             |
| Frontend  | HTML, CSS, JavaScript (`fetch` calls to a JSON API)    |
| Testing   | pytest                                                 |
| Fonts     | Bricolage Grotesque, Atkinson Hyperlegible (Google Fonts) |
| Icons     | Lucide (ISC licence)                                   |

## Project structure

```
laik-e/
├── laike/                  the application
│   ├── __init__.py         create_app(): builds and configures Flask
│   ├── db.py               database connection + init-db / seed-db commands
│   ├── schema.sql          all the tables
│   ├── seed.py             demo data (users, products, orders)
│   ├── schedule.py         the weekly rules (publish Mon–Tue, order until Wed)
│   ├── menus.py            side menu items per role
│   ├── pages.py            routes that return HTML pages
│   ├── api.py              routes that return JSON (used by the JavaScript)
│   ├── templates/          HTML templates (base layout + one per page)
│   └── static/
│       ├── css/style.css   all styles (design tokens from Figma)
│       ├── js/api.js       fetch helpers used by every page
│       ├── js/menu.js      opens/closes the side menu
│       ├── js/pages/       one script per page
│       └── img/icons.svg   icon sprite
├── tests/                  automated tests (pytest)
├── requirements.txt
└── README.md
```

## Setup

You need **Python 3.10 or newer** (https://www.python.org/downloads/).
Open a terminal in the `laik-e` folder, then:

### macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
flask --app laike seed-db
flask --app laike run --debug
```

### Windows (PowerShell)

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
flask --app laike seed-db
flask --app laike run --debug
```

If PowerShell refuses to run `Activate.ps1`, run this once and try again:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

Then open **http://127.0.0.1:5000** in a browser.
Next time you only need to activate the environment (`source .venv/bin/activate`
or `.venv\Scripts\Activate.ps1`) and run `flask --app laike run --debug`.

`flask --app laike seed-db` deletes all data and recreates the demo data.
`flask --app laike init-db` creates empty tables instead.

## Demo accounts

All demo accounts use the password **`Demo1234!`**

| Role        | Email                     | Persona            |
|-------------|---------------------------|--------------------|
| Member      | member@laik-e.test        | Elena Papazekou    |
| Producer    | producer@laik-e.test      | Mpampis Tzokas     |
| Transporter | transporter@laik-e.test   | Stamatis Giozoglou |
| Admin       | admin@laik-e.test         | Eric Karampetian   |

`fake@laik-e.test` is a blocked producer, used to test blocking.

## Demo mode (testing on any day)

laik-e follows a weekly cycle: producers publish on Monday–Tuesday (FR-5) and
members order until Wednesday 23:59 (FR-13). To test every feature on any day,
start the app with demo mode on, which switches these rules off:

- macOS: `LAIKE_DEMO_MODE=1 flask --app laike run --debug`
- Windows (PowerShell): `$env:LAIKE_DEMO_MODE="1"; flask --app laike run --debug`

## Running the tests

With the environment activated:

```bash
pytest
```

## Security

- **SQL injection:** every query uses `?` placeholders; user input is never
  pasted into SQL text.
- **Passwords:** stored only as salted hashes (Werkzeug `generate_password_hash`).
- **Cross-site scripting:** the JavaScript escapes database text before
  showing it (`escapeHtml` in `static/js/api.js`); Jinja templates escape
  automatically.
- **Session cookie:** `HttpOnly` and `SameSite=Lax`.

## Use of generative AI

This project was developed with the help of Claude (Anthropic), as allowed by
the Category C rules of the assessment. Details are in the Tools and
Generative AI Declaration of the report.
