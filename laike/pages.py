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


# --------------------------------------------------------- member pages

@bp.get("/member")
@role_required("member")
def member_home():
    return render_template("member/home.html")


@bp.get("/search")
@role_required("member")
def member_search():
    return render_template("member/search.html")


@bp.get("/producers/<int:producer_id>")
@role_required("member")
def member_producer_page(producer_id):
    return render_template("member/producer.html", producer_id=producer_id)


@bp.get("/map")
@role_required("member")
def member_map():
    return render_template("member/map.html")


@bp.get("/basket")
@role_required("member")
def member_basket():
    return render_template("member/basket.html")


@bp.get("/checkout")
@role_required("member")
def member_checkout():
    return render_template("member/checkout.html")


@bp.get("/orders/<int:order_id>/placed")
@role_required("member")
def member_order_placed(order_id):
    return render_template("member/order_placed.html", order_id=order_id)


@bp.get("/orders")
@role_required("member")
def member_orders():
    return render_template("member/orders.html")


@bp.get("/producers/<int:producer_id>/review")
@role_required("member")
def member_review(producer_id):
    return render_template("member/review.html", producer_id=producer_id)


@bp.get("/favourites")
@role_required("member")
def member_favourites():
    return render_template("member/favourites.html")


# ------------------------------------------------------- producer pages

@bp.get("/producer")
@role_required("producer")
def producer_dashboard():
    return render_template("producer/dashboard.html")


@bp.get("/producer/products")
@role_required("producer")
def producer_products():
    return render_template("producer/products.html")


@bp.get("/producer/products/new")
@role_required("producer")
def producer_add_product():
    return render_template("producer/product_form.html", product_id=None)


@bp.get("/producer/products/<int:product_id>/edit")
@role_required("producer")
def producer_edit_product(product_id):
    # The page's JavaScript loads the product; the API answers "not found"
    # if it belongs to another producer.
    return render_template("producer/product_form.html", product_id=product_id)


@bp.get("/producer/orders")
@role_required("producer")
def producer_orders():
    return render_template("producer/orders.html")


@bp.get("/producer/history")
@role_required("producer")
def producer_history():
    return render_template("producer/history.html")


# ------------------------------------------------- pages built in later steps
# Until a page is built it shows a "coming soon" placeholder, but it is
# already protected, so the role rules can be tested for every page now.
# Each entry: url -> (roles allowed, page title)
PLACEHOLDERS = {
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
