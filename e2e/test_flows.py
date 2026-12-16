"""
The four flows of the A1 prototype (report Table 4.1), now run against the
real application, plus the other main tasks of each role.
"""
import re

from playwright.sync_api import expect


# --------------------------------------------------------- Flow 1: member

def test_flow1_member_orders_from_two_producers(phone):
    """U-1, M-1, M-2 · FR-9, FR-11, FR-12, FR-13"""
    elena = phone()
    page = elena.go("/")                                   # landing page
    page.click("a[href='/login']")
    page.fill("#email", "member@laik-e.test")
    page.fill("#password", "Demo1234!")
    page.click("button[type=submit]")
    page.wait_for_url("**/member")

    # Search finds a producer's products by name (FR-9)
    page.fill("#q", "tomatoes")
    page.press("#q", "Enter")
    page.wait_for_url("**/search?q=tomatoes")
    expect(page.locator("#results")).to_contain_text("Tomatoes")

    # Add one product from each of two producers (FR-11)
    elena.go("/producers/2")
    page.click(".product-tile:has-text('Tomatoes') .js-add")
    expect(page.locator("#basket-count")).to_contain_text("1")
    elena.go("/producers/3")
    page.locator(".product-tile .js-add").first.click()
    expect(page.locator("#basket-count")).to_contain_text("2")

    # The basket shows one group per producer
    elena.go("/basket")
    expect(page.locator("#split-text")).to_contain_text("two orders")

    # Checkout: choose a pick-up point (FR-12), pay on delivery (FR-13)
    page.click("#checkout-link")
    page.wait_for_url("**/checkout")
    expect(page.locator("main")).to_contain_text(re.compile("on delivery", re.I))
    page.click("label.choice-card:has-text('North')")
    page.click("#confirm-button")
    page.wait_for_url("**/placed")

    # One PENDING sub-order per producer
    sub_orders = page.locator("#sub-orders .card")
    expect(sub_orders).to_have_count(2)
    for i in range(2):
        expect(sub_orders.nth(i)).to_contain_text(re.compile("pending", re.I))
    expect(page.locator("#placed")).to_contain_text(re.compile("deliver|pick", re.I))


# --------------------------------------------------------- Flow 2: producer

def test_flow2_producer_marks_order_ready_and_member_sees_it(phone):
    """P-3 · FR-6, FR-7, FR-20, NFR-5"""
    mpampis = phone()
    page = mpampis.login("producer@laik-e.test", "/producer")
    mpampis.go("/producer/orders")
    card = page.locator("#order-list .card", has_text="#1042")
    expect(card).to_contain_text(re.compile("pending", re.I))
    card.locator(".js-ready").click()
    expect(page.locator("#order-list .card", has_text="#1042")).to_contain_text(re.compile("ready", re.I))

    # The member who placed the order sees the same status (NFR-5)
    elena = phone()
    member = elena.login("member@laik-e.test", "/member")
    elena.go("/orders")
    expect(member.locator("#order-list")).to_contain_text("#1042")
    expect(member.locator("#order-list .card", has_text="#1042")).to_contain_text(re.compile("ready", re.I))


# --------------------------------------------------------- Flow 3: transporter

def test_flow3_transporter_picks_up_and_delivers(phone):
    """T-1, T-2, T-3 · FR-17, FR-18, FR-19, FR-20"""
    stamatis = phone()
    page = stamatis.login("transporter@laik-e.test", "/transporter")
    stamatis.go("/transporter/ready")
    farms = page.locator("#farm-list")
    expect(farms).to_contain_text("#1044")                 # READY order
    expect(farms).not_to_contain_text("#1042")             # PENDING: not shown (FR-17)

    page.click("a[href='/transporter/orders/1044']")
    page.wait_for_url("**/transporter/orders/1044")
    expect(page.locator("#deliver-to")).to_contain_text("North")
    page.click("#action-button")                           # Mark as picked up
    expect(page.locator("#order-badge")).to_contain_text(re.compile("picked up", re.I))
    page.click("#action-button")                           # Mark as delivered
    expect(page.locator("#order-badge")).to_contain_text(re.compile("delivered", re.I))

    # The producer's history shows the delivered order (FR-8, FR-20)
    mpampis = phone()
    producer = mpampis.login("producer@laik-e.test", "/producer")
    mpampis.go("/producer/history")
    expect(producer.locator("#history-list .card", has_text="#1044")).to_contain_text(re.compile("delivered", re.I))


# --------------------------------------------------------- Flow 4: administrator

def test_flow4_admin_blocks_and_unblocks_a_user(phone):
    """A-1, A-2, A-3 · FR-21, FR-22, FR-23"""
    eric = phone()
    page = eric.login("admin@laik-e.test", "/admin")
    eric.go("/admin/users")
    page.select_option("#role", "producer")
    page.fill("#q", "fake")
    expect(page.locator("#user-list")).to_contain_text("Fake Farm")
    expect(page.locator("#user-list li")).to_have_count(1)

    eric.go("/admin/users/4")                               # Kostas, active producer
    page.click("#block-button")
    dialog = page.locator("#confirm-block")
    expect(dialog).to_be_visible()
    expect(page.locator("#confirm-name")).to_contain_text("Kostas")
    expect(page.locator("#confirm-role")).to_contain_text(re.compile("producer", re.I))
    page.click("#confirm-ok")
    expect(page.locator("#user-badges")).to_contain_text(re.compile("blocked", re.I))

    # The blocked user cannot log in
    kostas = phone()
    login = kostas.go("/login")
    login.fill("#email", "kostas@laik-e.test")
    login.fill("#password", "Demo1234!")
    login.click("button[type=submit]")
    expect(login.locator("#form-error")).to_be_visible()
    assert "/login" in login.url

    # Unblock: the user can log in again
    page.click("#unblock-button")
    expect(page.locator("#user-badges")).to_contain_text(re.compile("active", re.I))
    kostas.login("kostas@laik-e.test", "/producer")


# --------------------------------------------------------- other tasks

def test_producer_adds_edits_and_photographs_a_product(phone, tmp_path):
    """P-1, P-2 · FR-3, FR-4"""
    from PIL import Image
    photo = tmp_path / "spinach.jpg"
    Image.new("RGB", (800, 600), (60, 140, 60)).save(photo)

    mpampis = phone()
    page = mpampis.login("producer@laik-e.test", "/producer")
    mpampis.go("/producer/products/new")
    page.fill("#name", "Spinach")
    page.select_option("#category_id", label="Vegetables")
    page.fill("#price", "1,50")
    page.select_option("#unit", "bunch")
    page.fill("#stock", "20")
    page.set_input_files("#photo", str(photo))
    expect(page.locator("#photo-preview")).to_be_visible()
    page.click("#save-button")
    page.wait_for_url("**/producer/products")
    card = page.locator(".card", has_text="Spinach")
    expect(card).to_contain_text("1.50")
    expect(card.locator("img")).to_have_count(1)

    # Edit the price and stock (FR-4)
    card.locator("a[href$='/edit']").click()
    page.wait_for_url("**/edit")
    page.fill("#price", "1.80")
    page.fill("#stock", "15")
    page.click("#save-button")
    page.wait_for_url("**/producer/products")
    expect(page.locator(".card", has_text="Spinach")).to_contain_text("1.80")

    # Members can find it straight away
    elena = phone()
    member = elena.login("member@laik-e.test", "/member")
    elena.go("/search?q=spinach")
    expect(member.locator("#results")).to_contain_text("Spinach")


def test_member_favourites_and_reviews(phone):
    """M-3 · FR-14, FR-15, FR-16"""
    elena = phone()
    page = elena.login("member@laik-e.test", "/member")
    elena.go("/producers/4")                                # Kostas, not a favourite yet
    button = page.locator("#favourite-button")
    expect(button).to_have_attribute("aria-pressed", "false")
    button.click()
    expect(button).to_have_attribute("aria-pressed", "true")
    elena.go("/favourites")
    expect(page.locator("main")).to_contain_text("Kostas")

    # Past orders, and a review for a producer with a delivered order
    elena.go("/orders")
    page.locator("a:has-text('Write review')").first.click()
    page.wait_for_url("**/review")
    page.click("label[for=star-4]")
    page.fill("#comment", "Fresh and well packed.")
    page.click("#submit-button")
    expect(page.locator("#form-success")).to_be_visible()


def test_each_role_sees_only_its_own_menu(phone):
    """U-1 · FR-1, FR-2"""
    homes = {
        "member@laik-e.test": ("/member", "/basket", "/producer/products"),
        "producer@laik-e.test": ("/producer", "/producer/products", "/admin/users"),
        "transporter@laik-e.test": ("/transporter", "/transporter/ready", "/basket"),
        "admin@laik-e.test": ("/admin", "/admin/users", "/transporter/ready"),
    }
    for email, (home, own, other) in homes.items():
        user = phone()
        page = user.login(email, home)
        page.click("#menu-open")
        menu = page.locator("#side-menu")
        expect(menu).to_be_visible()
        expect(menu.locator(f"a[href='{own}']")).to_have_count(1)
        expect(menu.locator(f"a[href='{other}']")).to_have_count(0)
        # Typing another role's address is refused
        response = page.goto(user.base + other)
        assert response.status == 403


def test_text_from_users_is_never_run_as_code(phone):
    """Security: cross-site scripting (XSS). The phone fixture fails the
    test if any alert() opens."""
    attack = '<img src=x onerror="alert(1)">'
    mpampis = phone()
    page = mpampis.login("producer@laik-e.test", "/producer")
    mpampis.go("/producer/products/new")
    page.fill("#name", attack)
    page.select_option("#category_id", label="Vegetables")
    page.fill("#price", "2")
    page.select_option("#unit", "kg")
    page.fill("#stock", "5")
    page.click("#save-button")
    page.wait_for_url("**/producer/products")
    expect(page.locator("main")).to_contain_text(attack)   # shown as plain text

    elena = phone()
    member = elena.login("member@laik-e.test", "/member")
    elena.go("/producers/2")
    expect(member.locator("#product-grid")).to_contain_text(attack)
    member.wait_for_timeout(300)


def test_login_works_with_the_keyboard_only(phone):
    """Accessibility: everything can be done without a mouse (WCAG 2.1.1)."""
    user = phone()
    page = user.go("/login")
    page.focus("#email")
    page.keyboard.type("member@laik-e.test")
    page.keyboard.press("Tab")
    page.keyboard.type("Demo1234!")
    page.keyboard.press("Enter")
    page.wait_for_url("**/member")
