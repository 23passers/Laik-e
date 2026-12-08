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
