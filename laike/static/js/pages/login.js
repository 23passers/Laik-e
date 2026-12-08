/*
 * Login page (FR-1).
 * Sends the email and password to /api/auth/login. If they are correct the
 * server starts a session and tells us where to go (the role's home page).
 */
const loginForm = document.getElementById("login-form");

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();              // stop the normal page reload
  const data = forms.values(loginForm);

  if (!data.email || !data.password) {
    forms.showError("Please enter your email and password.");
    return;
  }

  // If the user was sent here from a protected page, go back there after login
  data.next = new URLSearchParams(window.location.search).get("next");

  const button = loginForm.querySelector("button[type=submit]");
  forms.setBusy(button, true, "Logging in…");
  forms.showError("");

  try {
    const result = await api.send("POST", "/api/auth/login", data);
    window.location.href = result.redirect;
  } catch (error) {
    forms.showError(error.message);
    forms.setBusy(button, false);
    document.getElementById("password").value = "";
  }
});
