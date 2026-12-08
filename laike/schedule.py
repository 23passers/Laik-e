"""
The weekly cycle of laik-e (A1 report, section 1.1.2):

    Mon–Tue  producers publish this week's products   (FR-5)
    Mon–Wed  members can order, until Wednesday 23:59  (FR-13)
    Thu      producers pack the orders
    Fri      couriers collect from farms and deliver to pick-up points
    Sat–Sun  the week is closed; a new week starts on Monday

All the rules live here, in one place, so the rest of the code just asks
"is publishing open?" instead of checking weekdays itself.
"""
from datetime import datetime

from flask import current_app

# Python's weekday(): Monday = 0 ... Sunday = 6
PUBLISH_DAYS = (0, 1)        # Mon, Tue
ORDER_DAYS = (0, 1, 2)       # Mon, Tue, Wed (until 23:59)

PHASES = {
    0: "publish", 1: "publish",
    2: "order",
    3: "pack",
    4: "collect",
    5: "closed", 6: "closed",
}


def _now(now=None):
    return now or datetime.now()


def demo_mode():
    return bool(current_app.config.get("DEMO_MODE"))


def publishing_open(now=None):
    """FR-5: products can only be published on Monday and Tuesday."""
    return demo_mode() or _now(now).weekday() in PUBLISH_DAYS


def ordering_open(now=None):
    """FR-13: orders are accepted until Wednesday 23:59."""
    return demo_mode() or _now(now).weekday() in ORDER_DAYS


def current_phase(now=None):
    return PHASES[_now(now).weekday()]


def week_status(now=None):
    """Everything the frontend needs to show the weekly cycle."""
    return {
        "phase": current_phase(now),
        "publishing_open": publishing_open(now),
        "ordering_open": ordering_open(now),
        "demo_mode": demo_mode(),
    }
