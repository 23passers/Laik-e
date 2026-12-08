"""
The side menu (the drawer that opens from the menu icon).

Each role gets ONLY its own menu items (FR-2, story U-1), as in the
Figma menus (HF MENU Member / Producer / Transporter / Admin).
Each item is: (label, url, icon name from static/img/icons.svg)
"Log out" is added by the template for every logged-in user.
"""
MENUS = {
    "public": [
        ("Home", "/", "house"),
        ("Log in", "/login", "log-in"),
        ("Create an account", "/register", "user-plus"),
    ],
    "member": [
        ("Home", "/member", "house"),
        ("Search", "/search", "search"),
        ("Producers map", "/map", "pin"),
        ("Basket", "/basket", "basket"),
        ("My orders", "/orders", "list"),
        ("Favourites", "/favourites", "heart"),
        ("Profile", "/profile", "user"),
    ],
    "producer": [
        ("Dashboard", "/producer", "house"),
        ("My products", "/producer/products", "list"),
        ("Add product", "/producer/products/new", "plus"),
        ("Pending orders", "/producer/orders", "clock"),
        ("Order history", "/producer/history", "check"),
        ("Profile", "/profile", "user"),
    ],
    "transporter": [
        ("Friday route", "/transporter", "truck"),
        ("Ready orders", "/transporter/ready", "list"),
        ("In transit", "/transporter/transit", "pin"),
        ("Profile", "/profile", "user"),
    ],
    "admin": [
        ("Overview", "/admin", "house"),
        ("All users", "/admin/users", "user"),
        ("Profile", "/profile", "user"),
    ],
}


def menu_for(role=None):
    return MENUS.get(role or "public", MENUS["public"])
