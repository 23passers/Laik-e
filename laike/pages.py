"""
HTML pages.

Flask only sends the page "shell" (layout, headings, empty lists).
The JavaScript in static/js/pages/ then calls the JSON API with fetch()
and fills the page with data. This keeps the frontend in JavaScript,
as the assessment asks.

Every page states which roles may open it with @role_required (FR-2).
"""
from flask import Blueprint, g, redirect, render_template

from .auth import home_url, role_required

bp = Blueprint("pages", __name__)


# ------------------------------------------------------------ public pages

@bp.get("/")
def landing():
    if g.user:                       # logged-in users go to their own home
        return redirect(home_url())
    return render_template("public/index.html")


@bp.get("/login")
def login():
    if g.user:
        return redirect(home_url())
    return render_template("public/login.html")


@bp.get("/register")
def register():
    if g.user:
        return redirect(home_url())
    return render_template("public/register.html")


# ---------------------------------------------------- pages for every role

@bp.get("/profile")
@role_required()
def profile():
    return render_template("shared/profile.html")


# --------------------------------------------------- administrator pages

@bp.get("/admin")
@role_required("admin")
def admin_overview():
    return render_template("admin/overview.html")


@bp.get("/admin/users")
@role_required("admin")
def admin_users():
    return render_template("admin/users.html")


@bp.get("/admin/users/<int:user_id>")
@role_required("admin")
def admin_user_details(user_id):
    # The page's JavaScript reads the id from data-user-id and loads the user
    return render_template("admin/user_details.html", user_id=user_id)


# ------------------------------------------------- pages built in later steps
# Until a page is built it shows a "coming soon" placeholder, but it is
# already protected, so the role rules can be tested for every page now.
# Each entry: url -> (roles allowed, page title)
PLACEHOLDERS = {
    "/member": ("member", "Home"),
    "/search": ("member", "Search"),
    "/map": ("member", "Producers map"),
    "/basket": ("member", "Basket"),
    "/orders": ("member", "My orders"),
    "/favourites": ("member", "Favourites"),
    "/producer": ("producer", "Dashboard"),
    "/producer/products": ("producer", "My products"),
    "/producer/products/new": ("producer", "Add product"),
    "/producer/orders": ("producer", "Pending orders"),
    "/producer/history": ("producer", "Order history"),
    "/transporter": ("transporter", "Friday route"),
    "/transporter/ready": ("transporter", "Ready orders"),
    "/transporter/transit": ("transporter", "In transit"),
}


def _make_placeholder(title):
    def view():
        return render_template("shared/coming_soon.html", title=title)
    return view


for _url, (_role, _title) in PLACEHOLDERS.items():
    bp.add_url_rule(
        _url,
        endpoint="placeholder_" + _url.strip("/").replace("/", "_"),
        view_func=role_required(_role)(_make_placeholder(_title)),
    )
