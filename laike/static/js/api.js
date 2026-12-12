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

  // The database stores times in UTC ("2026-11-02 10:00:00").
  // Adding "Z" tells JavaScript it is UTC, so it shows the user's local time.
  parseDate(sqliteDate) {
    return new Date(String(sqliteDate).replace(" ", "T") + "Z");
  },

  // "2026-11-02 10:00:00" -> "2 Nov 2026"
  formatDate(sqliteDate) {
    return ui.parseDate(sqliteDate)
      .toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
  },

  // "2026-11-13 10:00:00" -> "Fri 13 Nov"
  formatDay(sqliteDate) {
    return ui.parseDate(sqliteDate)
      .toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" });
  },

  // Prices are stored in cents: 220 -> "€2.20"
  money(cents) {
    return `€${(cents / 100).toFixed(2)}`;
  },

  // How a unit is written after a number: "2 kg", "1 L", "3 jars"
  unitLabel(unit, quantity) {
    const names = {
      kg: ["kg", "kg"], litre: ["L", "L"], piece: ["piece", "pieces"],
      bunch: ["bunch", "bunches"], jar: ["jar", "jars"], dozen: ["dozen", "dozen"],
    };
    const [one, many] = names[unit] || [unit, unit];
    return quantity === 1 ? one : many;
  },

  // Order status badge, e.g. PICKED_UP -> "PICKED UP" on lemon
  orderBadge(status) {
    return `<span class="badge badge--${status.toLowerCase()}">${escapeHtml(status.replace("_", " "))}</span>`;
  },

  // "Tomatoes 2 kg · Courgettes 1 kg"
  itemsLine(items) {
    return items
      .map((i) => `${escapeHtml(i.product_name)} ${i.quantity} ${ui.unitLabel(i.unit, i.quantity)}`)
      .join(" · ");
  },

  // The product or farm photo; without one, a circle coloured by category.
  // alt="" because the name is always written right next to the picture.
  photo(category, size, url) {
    const sizeClass = size ? `photo-dot--${size}` : "";
    if (url) {
      return `<img class="photo-dot ${sizeClass}" src="${escapeHtml(url)}" alt="" loading="lazy">`;
    }
    const css = String(category || "").toLowerCase().replace(/\s+/g, "-");
    return `<span class="photo-dot photo-dot--${escapeHtml(css)} ${sizeClass}" aria-hidden="true"></span>`;
  },

  // Shows a message in a notice element, or hides it when the message is empty
  notice(element, message) {
    element.textContent = message || "";
    element.hidden = !message;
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

  // Reads a chosen photo file as text ("data URL") so it can be sent as JSON.
  // Quick checks here; the server checks everything again.
  readPhoto(file) {
    return new Promise((resolve, reject) => {
      if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
        reject(new Error("Please choose a JPG, PNG or WebP photo."));
        return;
      }
      if (file.size > 5 * 1024 * 1024) {
        reject(new Error("The photo is too large. Please choose one under 5 MB."));
        return;
      }
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = () => reject(new Error("This file could not be read."));
      reader.readAsDataURL(file);
    });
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
