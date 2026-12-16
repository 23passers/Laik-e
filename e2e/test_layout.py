"""
Responsive design and accessibility checks on every page, for every role,
at four screen widths (NFR-1):
  320 px  the narrowest phone WCAG asks for (reflow, 1.4.10)
  375 px  the smartphone the design was made for
  768 px  tablet
  1280 px desktop
"""
import pytest

from laike.menus import MENUS

ROLES = {
    "member": ("member@laik-e.test", "/member"),
    "producer": ("producer@laik-e.test", "/producer"),
    "transporter": ("transporter@laik-e.test", "/transporter"),
    "admin": ("admin@laik-e.test", "/admin"),
}

CHECKS = """() => {
  const problems = [];
  if (document.documentElement.scrollWidth > window.innerWidth + 1)
    problems.push('page scrolls sideways');
  if (!document.documentElement.lang) problems.push('no page language');
  if (document.querySelectorAll('h1').length !== 1) problems.push('needs exactly one h1');
  if (!document.querySelector('main')) problems.push('no <main>');
  document.querySelectorAll('input, select, textarea').forEach(el => {
    if (el.type === 'hidden') return;
    const named = (el.id && document.querySelector(`label[for="${el.id}"]`))
      || el.closest('label') || el.getAttribute('aria-label') || el.getAttribute('aria-labelledby');
    if (!named) problems.push('field without a label: ' + (el.id || el.name));
  });
  document.querySelectorAll('img').forEach(img => {
    if (!img.hasAttribute('alt')) problems.push('image without alt');
  });
  document.querySelectorAll('button, a[href]').forEach(el => {
    if (!el.offsetParent) return;
    const name = (el.textContent || '').trim() || el.getAttribute('aria-label');
    if (!name) problems.push('button or link without a name');
  });
  return problems;
}"""


def pages_for(role):
    return [item["url"] if isinstance(item, dict) else item[1] for item in MENUS[role]]


@pytest.mark.parametrize("width", [320, 375, 768, 1280])
@pytest.mark.parametrize("role", list(ROLES))
def test_every_page_fits_and_is_labelled(phone, role, width):
    email, home = ROLES[role]
    user = phone()
    page = user.login(email, home)
    page.set_viewport_size({"width": width, "height": 900})
    found = {}
    for url in pages_for(role) + ["/profile"]:
        if url == "/map":
            continue          # the map needs the internet (OpenStreetMap)
        user.go(url)
        problems = page.evaluate(CHECKS)
        if problems:
            found[url] = sorted(set(problems))
    assert found == {}


@pytest.mark.parametrize("width", [320, 1280])
def test_public_pages(phone, width):
    user = phone()
    for url in ("/", "/login", "/register"):
        page = user.go(url)
        page.set_viewport_size({"width": width, "height": 900})
        assert page.evaluate(CHECKS) == [], url
