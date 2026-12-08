"""Tests for the weekly rules (FR-5 and FR-13)."""
from datetime import datetime

from laike import create_app, schedule

# 7–13 December 2026 runs Monday to Sunday
MON = datetime(2026, 12, 7, 10, 0)
TUE = datetime(2026, 12, 8, 10, 0)
WED_LATE = datetime(2026, 12, 9, 23, 59)
THU = datetime(2026, 12, 10, 10, 0)
FRI = datetime(2026, 12, 11, 10, 0)
SUN = datetime(2026, 12, 13, 10, 0)


def test_publishing_only_monday_and_tuesday(app):
    with app.app_context():
        assert schedule.publishing_open(MON)
        assert schedule.publishing_open(TUE)
        assert not schedule.publishing_open(WED_LATE)
        assert not schedule.publishing_open(FRI)


def test_ordering_until_wednesday_2359(app):
    with app.app_context():
        assert schedule.ordering_open(MON)
        assert schedule.ordering_open(WED_LATE)
        assert not schedule.ordering_open(THU)
        assert not schedule.ordering_open(SUN)


def test_phases(app):
    with app.app_context():
        assert schedule.current_phase(MON) == "publish"
        assert schedule.current_phase(WED_LATE) == "order"
        assert schedule.current_phase(THU) == "pack"
        assert schedule.current_phase(FRI) == "collect"
        assert schedule.current_phase(SUN) == "closed"


def test_demo_mode_switches_the_rules_off():
    demo_app = create_app({"TESTING": True, "DEMO_MODE": True})
    with demo_app.app_context():
        assert schedule.publishing_open(SUN)
        assert schedule.ordering_open(FRI)
