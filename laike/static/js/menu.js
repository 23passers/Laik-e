/*
 * menu.js – opens and closes the side menu (drawer), and handles every
 * "Log out" button (in the menu and on the profile page).
 * Works with the mouse, touch and keyboard:
 *   - menu icon opens it, X / dark area / Esc closes it
 *   - focus moves into the menu when it opens and back when it closes
 */
document.querySelectorAll(".js-logout").forEach((button) => {
  button.addEventListener("click", async () => {
    try {
      const result = await api.send("POST", "/api/auth/logout", {});
      window.location.href = result.redirect;
    } catch (error) {
      alert(error.message);
    }
  });
});

// Members: show the real number of items in the basket in the top bar
const basketCount = document.getElementById("basket-count");
if (basketCount) {
  api.get("/api/member/basket/count")
    .then((data) => { basketCount.textContent = data.count; })
    .catch(() => { /* keep the 0; the basket page will show any problem */ });
}

(function () {
  const drawer = document.getElementById("side-menu");
  const openBtn = document.getElementById("menu-open");
  const closeBtn = document.getElementById("menu-close");
  const backdrop = document.getElementById("menu-backdrop");
  if (!drawer || !openBtn) return;

  function open() {
    drawer.hidden = false;
    openBtn.setAttribute("aria-expanded", "true");
    document.body.classList.add("no-scroll");
    const first = drawer.querySelector(".drawer__item");
    (first || closeBtn).focus();
  }

  function close() {
    drawer.hidden = true;
    openBtn.setAttribute("aria-expanded", "false");
    document.body.classList.remove("no-scroll");
    openBtn.focus();
  }

  openBtn.addEventListener("click", open);
  closeBtn.addEventListener("click", close);
  backdrop.addEventListener("click", close);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !drawer.hidden) close();
  });
})();
