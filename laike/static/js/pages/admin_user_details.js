/*
 * User details (stories A-2, A-3).
 * Block: first a confirmation dialog shows the user's name and role (FR-22),
 *        so the admin cannot block the wrong person by accident.
 * Unblock: one click (FR-23).
 */
const userId = document.getElementById("user-details").dataset.userId;
const blockButton = document.getElementById("block-button");
const unblockButton = document.getElementById("unblock-button");
const dialog = document.getElementById("confirm-block");
const actionMessage = document.getElementById("action-message");
const loadError = document.getElementById("load-error");
let currentUser = null;

function showError(message) {
  loadError.textContent = message;
  loadError.hidden = false;
}

function showUser(user) {
  currentUser = user;
  document.getElementById("details").hidden = false;
  document.getElementById("avatar").textContent = user.name.charAt(0).toUpperCase();
  document.getElementById("user-name").textContent = user.name;
  document.getElementById("user-badges").innerHTML =
    `${ui.roleBadge(user.role)} ${ui.statusBadge(user.status)}`;
  document.getElementById("user-email").textContent = user.email;
  document.getElementById("user-phone").textContent = user.phone || "Not given";
  document.getElementById("user-joined").textContent = ui.formatDate(user.created_at);
  document.getElementById("user-activity").textContent = user.activity;

  // Admins (including yourself) cannot be blocked, so no button for them
  const canChange = user.role !== "admin";
  blockButton.hidden = !canChange || user.status === "blocked";
  unblockButton.hidden = !canChange || user.status !== "blocked";

  const help = document.getElementById("status-help");
  if (!canChange) help.textContent = "Administrator accounts cannot be blocked.";
  else if (user.status === "blocked") help.textContent = "This user is blocked and cannot log in.";
  else help.textContent = "A blocked user cannot log in until they are unblocked.";
}

async function loadUser() {
  try {
    showUser(await api.get(`/api/admin/users/${userId}`));
  } catch (error) {
    showError(error.message);
  }
}

async function changeStatus(action) {
  actionMessage.hidden = true;
  try {
    await api.send("POST", `/api/admin/users/${userId}/${action}`, {});
    await loadUser();
    actionMessage.textContent = action === "block"
      ? `${currentUser.name} has been blocked.`
      : `${currentUser.name} has been unblocked.`;
    actionMessage.hidden = false;
  } catch (error) {
    showError(error.message);
  }
}

// --- Block: open the confirmation dialog first
blockButton.addEventListener("click", () => {
  document.getElementById("confirm-name").textContent = currentUser.name;
  document.getElementById("confirm-role").textContent =
    currentUser.role.charAt(0).toUpperCase() + currentUser.role.slice(1);
  dialog.showModal();
  document.getElementById("confirm-cancel").focus();  // safe choice first
});

document.getElementById("confirm-cancel").addEventListener("click", () => dialog.close());

document.getElementById("confirm-ok").addEventListener("click", async () => {
  dialog.close();
  await changeStatus("block");
  unblockButton.focus();
});

// --- Unblock: one click
unblockButton.addEventListener("click", async () => {
  await changeStatus("unblock");
  blockButton.focus();
});

loadUser();
