/*
 * All users (FR-21): search by name or email, filter by role and status.
 * The list reloads from the API every time the search or a filter changes.
 */
const filtersForm = document.getElementById("filters");
const userList = document.getElementById("user-list");
const resultCount = document.getElementById("result-count");
const loadError = document.getElementById("load-error");

function userRow(user) {
  return `
    <li class="card">
      <span class="card__row">
        <span class="text-label">${escapeHtml(user.name)}</span>
        <a class="text-label link" href="/admin/users/${user.id}">
          View<span class="visually-hidden"> ${escapeHtml(user.name)}</span>
        </a>
      </span>
      <span class="badge-row">${ui.roleBadge(user.role)} ${ui.statusBadge(user.status)}</span>
    </li>`;
}

async function loadUsers() {
  // URLSearchParams turns the form into  ?q=...&role=...&status=...
  // and encodes special characters safely.
  const query = new URLSearchParams(forms.values(filtersForm)).toString();
  try {
    const result = await api.get(`/api/admin/users?${query}`);
    loadError.hidden = true;
    userList.innerHTML = result.users.map(userRow).join("");
    const n = result.users.length;
    resultCount.textContent = n === 0 ? "No users match your search." : `${n} user${n === 1 ? "" : "s"}`;
  } catch (error) {
    loadError.textContent = error.message;
    loadError.hidden = false;
  }
}

// Wait until the admin stops typing for 250 ms before searching, instead of
// sending a request for every single letter (NFR-2: slow connections).
let typingTimer;
document.getElementById("q").addEventListener("input", () => {
  clearTimeout(typingTimer);
  typingTimer = setTimeout(loadUsers, 250);
});
// A filter in use is filled in aubergine, like the selected chip in the design
filtersForm.querySelectorAll("select").forEach((select) => {
  select.addEventListener("change", () => {
    select.classList.toggle("is-active", select.value !== "");
    loadUsers();
  });
});

loadUsers();
