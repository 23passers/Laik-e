"""
Database helpers (SQLite).

- get_db() opens ONE connection per request and reuses it.
- close_db() closes it automatically when the request ends.
- Two terminal commands:
      flask --app laike init-db   -> creates empty tables (deletes old data!)
      flask --app laike seed-db   -> fills them with demo data

SECURITY NOTE (SQL injection):
Every query in this project uses "?" placeholders, e.g.
    db.execute("SELECT * FROM users WHERE email = ?", (email,))
and NEVER string formatting like f"... WHERE email = '{email}'".
With placeholders, SQLite treats the user's input strictly as a value,
so input such as  ' OR 1=1 --  cannot change the query.
"""
import sqlite3

import click
from flask import current_app, g, jsonify, render_template, request
from flask.cli import with_appcontext

# The version of the database structure that this code expects.
# schema.sql stores the same number in the database ("PRAGMA user_version").
# Whenever schema.sql changes, both numbers go up together, so the app can
# tell when someone runs new code on an old database.
SCHEMA_VERSION = 7

OUTDATED_MESSAGE = ("The database is out of date or missing. Stop the app (Ctrl+C), "
                    "run:  flask --app laike seed-db  and start the app again.")


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        # Rows behave like dictionaries: row["email"] instead of row[2]
        g.db.row_factory = sqlite3.Row
        # SQLite does not check foreign keys unless we ask it to.
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    with current_app.open_resource("schema.sql") as f:
        db.executescript(f.read().decode("utf8"))


@click.command("init-db")
@with_appcontext
def init_db_command():
    """Delete all data and create empty tables."""
    init_db()
    click.echo("Database created (empty).")


@click.command("seed-db")
@with_appcontext
def seed_db_command():
    """Create the tables and fill them with demo data."""
    from .images import delete_all_photos
    from .seed import seed
    init_db()
    seed(get_db())
    delete_all_photos()          # the new database no longer points to old photos
    click.echo("Database created and filled with demo data.")


def database_is_current():
    version = get_db().execute("PRAGMA user_version").fetchone()[0]
    return version == SCHEMA_VERSION


def check_database():
    """
    Runs before every request until the database is found to be current.
    Without it, an old database makes the app fail with a vague
    "error 500" (for example "no such column: hours"). With it, both the
    Terminal and the browser say exactly what to do.
    """
    if current_app.config.get("DATABASE_OK"):
        return None
    if database_is_current():
        current_app.config["DATABASE_OK"] = True
        return None

    current_app.logger.warning(OUTDATED_MESSAGE)
    if request.path.startswith("/static/"):
        return None
    if request.path.startswith("/api/"):
        return jsonify(error=OUTDATED_MESSAGE), 503
    return render_template("errors/database.html", message=OUTDATED_MESSAGE), 503


def init_app(app):
    app.before_request(check_database)
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
    app.cli.add_command(seed_db_command)
