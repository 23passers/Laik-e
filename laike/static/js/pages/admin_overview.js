/*
 * Admin overview: the numbers of users per role, blocked users,
 * and the newest accounts.
 */
function userCard(user) {
  return `
    <li>
      <a class="card card--link" href="/admin/users/${user.id}">
        <span class="card__row">
          <span class="text-label">${escapeHtml(user.name)}</span>
          <span class="text-caption text-muted">${ui.formatDate(user.created_at)}</span>
        </span>
        <span class="badge-row">${ui.roleBadge(user.role)} ${ui.statusBadge(user.status)}</span>
      </a>
    </li>`;
}

async function loadOverview() {
  try {
    const stats = await api.get("/api/admin/stats");
    document.getElementById("stat-members").textContent = stats.members;
    document.getElementById("stat-producers").textContent = stats.producers;
    document.getElementById("stat-transporters").textContent = stats.transporters;
    document.getElementById("stat-blocked").textContent = stats.blocked;
    document.getElementById("newest-list").innerHTML = stats.newest.map(userCard).join("");
  } catch (error) {
    const box = document.getElementById("load-error");
    box.textContent = error.message;
    box.hidden = false;
  }
}

loadOverview();
