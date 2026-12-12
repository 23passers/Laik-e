/*
 * Producer dashboard (PR-01): greeting, whether publishing is open (FR-5),
 * the two numbers, and what to pack this week.
 */
async function loadDashboard() {
  try {
    const data = await api.get("/api/producer/dashboard");

    document.getElementById("greeting").textContent = `Hello, ${data.first_name}`;
    document.getElementById("stat-pending").textContent = data.pending_orders;
    document.getElementById("stat-products").textContent = data.products_listed;

    // Green notice when publishing is open, amber when it is closed
    const notice = document.getElementById("publishing-notice");
    const text = document.getElementById("publishing-text");
    if (data.demo_mode) {
      text.textContent = "Demo mode: publishing is open every day";
    } else if (data.publishing_open) {
      text.textContent = "Publishing is open until Tuesday 23:59";
    } else {
      text.textContent = "Publishing is closed. It opens again on Monday";
    }
    notice.className = `notice ${data.publishing_open ? "notice--success" : "notice--pending"}`;
    notice.hidden = false;

    // "This week": each product with how much has been ordered
    const list = document.getElementById("week-list");
    list.innerHTML = data.this_week.map((p) => `
      <li class="card card--row">
        ${ui.photo(p.category, "small")}
        <span class="stack stack--tight">
          <span class="text-label">${escapeHtml(p.name)}</span>
          <span class="text-caption text-muted">${p.quantity} ${ui.unitLabel(p.unit, p.quantity)} ordered</span>
        </span>
      </li>`).join("");
    document.getElementById("week-empty").hidden = data.this_week.length > 0;
  } catch (error) {
    ui.notice(document.getElementById("load-error"), error.message);
  }
}

loadDashboard();
