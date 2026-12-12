"""
HTML pages.

Flask only sends the page "shell" (layout, headings, empty lists).
The JavaScript in static/js/pages/ then calls the JSON API with fetch()
and fills the page with data. This keeps the frontend in JavaScript,
as the assessment asks.

Every page states which roles may open it with @role_required (FR-2).
"""
from flask import Blueprint, abort, g, redirect, render_template, send_from_directory

from .auth import home_url, role_required
from .images import SAFE_NAME, upload_folder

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


# --------------------------------------------------------- uploaded photos

@bp.get("/uploads/<name>")
def uploaded_photo(name):
    """
    Serves product and farm photos. Only names in the exact form the app
    creates (32 random hex characters + .jpg) are accepted, so a request
    like /uploads/../laike.sqlite can never reach another file.
    """
    if not SAFE_NAME.match(name):
        abort(404)
    return send_from_directory(upload_folder(), name, max_age=7 * 24 * 3600)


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


# ---------------------------------------------------- transporter pages

@bp.get("/transporter")
@role_required("transporter")
def transporter_route():
    return render_template("transporter/route.html")


@bp.get("/transporter/ready")
@role_required("transporter")
def transporter_ready():
    return render_template("transporter/ready.html")


@bp.get("/transporter/orders/<int:sub_order_id>")
@role_required("transporter")
def transporter_order(sub_order_id):
    return render_template("transporter/order.html", sub_order_id=sub_order_id)


@bp.get("/transporter/transit")
@role_required("transporter")
def transporter_transit():
    return render_template("transporter/transit.html")
