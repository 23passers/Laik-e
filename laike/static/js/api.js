/*
 * api.js – small helpers used by every page.
 *
 * api.get("/api/week")             -> returns the JSON data
 * api.send("POST", "/api/x", data) -> sends JSON, returns the JSON reply
 *
 * If the server answers with an error (e.g. 400, 403), the helpers throw an
 * Error whose message is the server's "error" text, so a page can show it.
 */
const api = {
  async request(method, url, data) {
    const options = {
      method,
      headers: { "Accept": "application/json" },
      credentials: "same-origin",          // send the login cookie
    };
    if (data !== undefined) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(data);
    }

    let response;
    try {
      response = await fetch(url, options);
    } catch (networkError) {
      // NFR-2: poor rural connections -> always give a clear message
      throw new Error("No connection. Please check your internet and try again.");
    }

    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(body.error || `Something went wrong (error ${response.status}).`);
    }
    return body;
  },

  get(url) {
    return this.request("GET", url);
  },

  send(method, url, data) {
    return this.request(method, url, data);
  },
};

/*
 * escapeHtml – ALWAYS use this before putting text from the database into
 * innerHTML. It stops a user from saving e.g. a product name containing
 * <script> and running code in other people's browsers (XSS).
 */
function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text == null ? "" : String(text);
  return div.innerHTML;
}

/*
 * Small helpers for showing data.
 */
const ui = {
  // Role badge: white pill with a grey border (Figma "Badge/MEMBER")
  roleBadge(role) {
    return `<span class="badge badge--outline">${escapeHtml(role)}</span>`;
  },

  // Status badge: the colour AND the word, never colour alone (accessibility)
  statusBadge(status) {
    const css = status === "blocked" ? "badge--blocked" : "badge--delivered";
    return `<span class="badge ${css}">${escapeHtml(status)}</span>`;
  },

  // "2026-11-02 10:00:00" -> "2 Nov 2026"
  formatDate(sqliteDate) {
    const date = new Date(String(sqliteDate).replace(" ", "T"));
    return date.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
  },
};

/*
 * Small helpers for forms.
 */
const forms = {
  // All the form's fields as an object: { email: "...", password: "..." }
  values(form) {
    return Object.fromEntries(new FormData(form).entries());
  },

  // Shows a message in the form's error box (or hides it if message is empty)
  showError(message) {
    const box = document.getElementById("form-error");
    if (!box) return;
    document.getElementById("form-error-text").textContent = message || "";
    box.hidden = !message;
  },

  // Disables the button while a request is running, so it is not sent twice
  setBusy(button, busy, busyText) {
    if (busy) {
      button.dataset.label = button.textContent;
      button.textContent = busyText || "Please wait…";
      button.disabled = true;
    } else {
      button.textContent = button.dataset.label || button.textContent;
      button.disabled = false;
    }
  },
};
