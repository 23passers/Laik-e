"""
The side menu (the drawer that opens from the menu icon).

Each role gets ONLY its own menu items (FR-2, story U-1).
The role menus are added in the next step, together with login.
Each item is: (label, url, icon name from static/img/icons.svg)
"""
MENUS = {
    "public": [
        ("Home", "/", "house"),
        ("Log in", "/login", "log-in"),
        ("Create an account", "/register", "user-plus"),
    ],
}


def menu_for(role=None):
    return MENUS.get(role or "public", MENUS["public"])
