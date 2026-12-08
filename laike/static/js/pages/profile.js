/*
 * Profile page (all roles).
 * Loads the user's details from /api/me and saves changes with PUT /api/me.
 */
const profileForm = document.getElementById("profile-form");
const newPassword = document.getElementById("new_password");
const currentPasswordField = document.getElementById("current-password-field");
const success = document.getElementById("form-success");

function showProfile(user) {
  document.getElementById("profile-name").textContent = user.name;
  document.getElementById("profile-role").textContent = user.role;
  document.getElementById("avatar").textContent = user.name.charAt(0).toUpperCase();
  profileForm.name.value = user.name;
  profileForm.email.value = user.email;
  profileForm.phone.value = user.phone;
}

async function loadProfile() {
  try {
    showProfile(await api.get("/api/me"));
  } catch (error) {
    forms.showError(error.message);
  }
}

// Ask for the current password only when the user types a new one
newPassword.addEventListener("input", () => {
  currentPasswordField.hidden = newPassword.value === "";
});

profileForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = forms.values(profileForm);
  success.hidden = true;

  if (data.new_password && data.new_password.length < 8) {
    forms.showError("The new password must be at least 8 characters.");
    return;
  }
  if (data.new_password && !data.current_password) {
    forms.showError("Please enter your current password to change it.");
    return;
  }

  const button = profileForm.querySelector("button[type=submit]");
  forms.setBusy(button, true, "Saving…");
  forms.showError("");

  try {
    const result = await api.send("PUT", "/api/me", data);
    success.textContent = result.message;
    success.hidden = false;
    profileForm.new_password.value = "";
    profileForm.current_password.value = "";
    currentPasswordField.hidden = true;
    await loadProfile();
  } catch (error) {
    forms.showError(error.message);
  }
  forms.setBusy(button, false);
});

loadProfile();
