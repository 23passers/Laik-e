/*
 * Register page (stories P-1, M-1).
 * Members and producers can sign up; producers also give their farm name.
 * The same checks are done again on the server, because anything done in
 * the browser can be bypassed.
 */
const registerForm = document.getElementById("register-form");
const producerFields = document.getElementById("producer-fields");

// Show the farm fields only when "Producer" is selected
registerForm.querySelectorAll("input[name=role]").forEach((radio) => {
  radio.addEventListener("change", () => {
    producerFields.hidden = registerForm.role.value !== "producer";
  });
});

function checkRegisterForm(data) {
  if (data.name.trim().length < 2) return "Please enter your full name.";
  if (data.role === "producer" && data.farm_name.trim().length < 2) {
    return "Please enter the name of your farm.";
  }
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(data.email.trim())) {
    return "Please enter a valid email address.";
  }
  if (data.password.length < 8) return "The password must be at least 8 characters.";
  return "";
}

registerForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = forms.values(registerForm);

  const problem = checkRegisterForm(data);
  if (problem) {
    forms.showError(problem);
    return;
  }

  const button = registerForm.querySelector("button[type=submit]");
  forms.setBusy(button, true, "Creating your account…");
  forms.showError("");

  try {
    const result = await api.send("POST", "/api/auth/register", data);
    window.location.href = result.redirect;      // logged in straight away
  } catch (error) {
    forms.showError(error.message);
    forms.setBusy(button, false);
  }
});
