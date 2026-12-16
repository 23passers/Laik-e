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
| Map       | Leaflet 1.9.4 + OpenStreetMap tiles (needs internet)   |
| Photos    | Pillow (checks, resizes and cleans uploaded photos)    |

## Project structure

```
laik-e/
├── laike/                  the application
│   ├── __init__.py         create_app(): builds and configures Flask
│   ├── auth.py             login sessions, @role_required, password rules
│   ├── db.py               database connection + init-db / seed-db commands
│   ├── schema.sql          all the tables
│   ├── seed.py             demo data (users, products, orders)
│   ├── schedule.py         the weekly rules (publish Mon–Tue, order until Wed)
│   ├── menus.py            side menu items per role
│   ├── pages.py            routes that return HTML pages
│   ├── api.py              JSON API: general + accounts (login, register, profile)
│   ├── api_admin.py        JSON API: administrator (users, block, unblock)
│   ├── api_producer.py     JSON API: producer (products, pending orders, history)
│   ├── api_member.py       JSON API: member (search, map, basket, checkout, orders, reviews, favourites)
│   ├── api_transporter.py  JSON API: transporter (ready orders by farm, picked up, delivered)
│   ├── helpers.py          small shared helpers for the API
│   ├── images.py           photo uploads: check, resize, remove location data, save
│   ├── templates/          HTML templates (base layout + one per page)
│   └── static/
│       ├── css/style.css   all styles (design tokens from Figma)
│       ├── js/api.js       fetch helpers used by every page
│       ├── js/menu.js      opens/closes the side menu, basket counter
│       ├── js/member.js    cards, favourite hearts and Add buttons shared by member pages
│       ├── js/pages/       one script per page
│       └── img/icons.svg   icon sprite
├── instance/               made when the app runs, not in Git:
│   ├── laike.sqlite        the database
│   └── uploads/            product and farm photos
├── tests/                  automated backend tests (pytest)
├── e2e/                    optional browser tests (pytest + Playwright)
├── requirements.txt
└── README.md
```

## Setup

You need **Python 3.9 or newer** (https://www.python.org/downloads/).
Open a terminal in the `laik-e` folder, then:

### macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
flask --app laike seed-db
flask --app laike run --debug --port 5001
```

### Windows (PowerShell)

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
flask --app laike seed-db
flask --app laike run --debug --port 5001
```

If PowerShell refuses to run `Activate.ps1`, run this once and try again:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

Then open **http://127.0.0.1:5001** in a browser.
(Port 5001 is used because on macOS port 5000 is taken by AirPlay Receiver.)
Next time you only need to activate the environment (`source .venv/bin/activate`
or `.venv\Scripts\Activate.ps1`) and run `flask --app laike run --debug --port 5001`.

`flask --app laike seed-db` deletes all data and recreates the demo data.
If the app says **"The database is out of date"**, the code has a newer
database structure than your database file: stop the app, run
`flask --app laike seed-db` and start it again.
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

Producers can only add or change products on Monday and Tuesday. On other
days the Add product form explains this and its button is disabled.

laik-e follows a weekly cycle: producers publish on Monday–Tuesday (FR-5) and
members order until Wednesday 23:59 (FR-13). To test every feature on any day,
start the app with demo mode on, which switches these rules off:

- macOS: `LAIKE_DEMO_MODE=1 flask --app laike run --debug --port 5001`
- Windows (PowerShell): `$env:LAIKE_DEMO_MODE="1"; flask --app laike run --debug --port 5001`

## Running the tests

With the environment activated:

```bash
pytest
```

This runs the 298 backend tests in `tests/` (about two minutes). Each test
uses its own temporary database, so your demo data is not touched.

### Browser tests (optional)

The `e2e/` folder has 27 tests that open the app in a real Chromium browser
and click through it like a user: the four flows of the A1 prototype, adding
a product, favourites and reviews, role menus, an XSS check, keyboard-only
login, and a layout check of every page at 320, 375, 768 and 1280 px.
They need Playwright (about 150 MB for the browser):

```bash
pip install playwright
playwright install chromium
pytest e2e
```

They start their own laik-e server with a temporary database.

## Security

- **SQL injection:** every query uses `?` placeholders; user input is never
  pasted into SQL text.
- **Passwords:** stored only as salted hashes (Werkzeug `generate_password_hash`).
- **Cross-site scripting:** the JavaScript escapes database text before
  showing it (`escapeHtml` in `static/js/api.js`); Jinja templates escape
  automatically.
- **Session cookie:** signed with `SECRET_KEY`, `HttpOnly` and `SameSite=Lax`.
  Without `LAIKE_SECRET_KEY`, a new random key is made at every start, so
  restarting the app logs everyone out and it opens on the landing page;
  the session is cleared and recreated at login (session fixation).
- **Authorisation:** every page and API route declares which roles may use it
  (`@role_required`); other roles get 403, visitors are sent to the login page.
- **Blocked users** cannot log in, and are logged out on their next request.
- **Login errors** do not reveal whether an email has an account.
- **CSRF:** the API only accepts changes sent as JSON, which other websites
  cannot send with the user's cookie.
- **Open redirects:** after login, only addresses on laik-e are followed.
- **Photo uploads:** at most 5 MB; Pillow opens every file to make sure it
  really is a JPG, PNG or WebP picture (the file name and type the browser
  sends are not trusted). Each photo is resized to at most 1000 px and saved
  again as a new JPEG, which removes hidden data such as the GPS position a
  phone adds. Files get random names, and `/uploads/` only serves names in
  exactly that form, so no other file on the computer can be reached.

## Use of generative AI

This project was developed with the help of Claude (Anthropic), as allowed by
the Category C rules of the assessment. Details are in the Tools and
Generative AI Declaration of the report.
