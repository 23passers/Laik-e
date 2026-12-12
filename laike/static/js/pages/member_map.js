/*
 * Producers map (M-04, FR-10), drawn with Leaflet + OpenStreetMap.
 * - one pin per producer; tapping a pin highlights that producer in the list
 * - the search box filters the pins and the list by town, village or name
 * - "Show my location" asks the browser for the member's position (only when
 *   pressed, never automatically) and shows the distance to each producer
 */
let producers = [];
let leafletMap = null;
const markers = {};          // producer id -> Leaflet marker
let myPosition = null;

const pinIcon = () => L.divIcon({
  className: "map-pin",
  html: `<svg viewBox="0 0 24 24" width="36" height="36" aria-hidden="true">
           <path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0" fill="#FFFFFF" stroke="#3E1F47" stroke-width="2"/>
           <circle cx="12" cy="10" r="3" fill="none" stroke="#3E1F47" stroke-width="2"/></svg>`,
  iconSize: [36, 36],
  iconAnchor: [18, 34],
});

// Distance between two points on Earth in km (the "haversine" formula)
function distanceKm(a, b) {
  const rad = (x) => (x * Math.PI) / 180;
  const dLat = rad(b.lat - a.lat), dLon = rad(b.lon - a.lon);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLon / 2) ** 2;
  return Math.round(6371 * 2 * Math.asin(Math.sqrt(h)));
}

function matches(p, words) {
  const text = `${p.name} ${p.farm_name} ${p.location || ""} ${p.categories || ""}`.toLowerCase();
  return text.includes(words.toLowerCase());
}

function drawList() {
  const words = document.getElementById("place").value.trim();
  const visible = producers.filter((p) => !words || matches(p, words));
  if (myPosition) visible.sort((a, b) => a.distance_km - b.distance_km);

  const view = (p) => `<a class="btn btn--primary btn--small" href="/producers/${p.id}">View<span class="visually-hidden"> ${escapeHtml(p.name)}</span></a>`;
  document.getElementById("map-list").innerHTML = visible.length
    ? visible.map((p) => member.producerCard(p, view(p))).join("")
    : `<li class="text-body text-muted">No producers match “${escapeHtml(words)}”.</li>`;

  // Show only the matching pins, and zoom the map to them
  if (leafletMap) {
    for (const p of producers) {
      const shown = visible.includes(p);
      if (shown && !leafletMap.hasLayer(markers[p.id])) markers[p.id].addTo(leafletMap);
      if (!shown && leafletMap.hasLayer(markers[p.id])) markers[p.id].remove();
    }
    if (visible.length) {
      leafletMap.fitBounds(visible.map((p) => [p.latitude, p.longitude]), { padding: [40, 40], maxZoom: 12 });
    }
  }
}

function highlight(id) {
  document.querySelectorAll(".producer-card").forEach((card) => {
    card.classList.toggle("is-selected", card.dataset.producerId === String(id));
  });
  const card = document.querySelector(`.producer-card[data-producer-id="${id}"]`);
  if (card) card.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function buildMap() {
  if (typeof L === "undefined") {          // Leaflet did not load (no internet)
    document.getElementById("map").hidden = true;
    document.getElementById("map-offline").hidden = false;
    return;
  }
  leafletMap = L.map("map", { scrollWheelZoom: false });
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 18,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(leafletMap);

  for (const p of producers) {
    markers[p.id] = L.marker([p.latitude, p.longitude], { icon: pinIcon(), title: p.name })
      .on("click", () => highlight(p.id));
  }
}

document.getElementById("place").addEventListener("input", drawList);

document.getElementById("locate-button").addEventListener("click", () => {
  const status = document.getElementById("locate-status");
  if (!navigator.geolocation) {
    status.textContent = "Your browser cannot share your location.";
    return;
  }
  status.textContent = "Finding your location…";
  navigator.geolocation.getCurrentPosition((pos) => {
    myPosition = { lat: pos.coords.latitude, lon: pos.coords.longitude };
    producers.forEach((p) => { p.distance_km = distanceKm(myPosition, { lat: p.latitude, lon: p.longitude }); });
    if (leafletMap) {
      L.circleMarker([myPosition.lat, myPosition.lon], { radius: 8, color: "#FFFFFF", weight: 3, fillColor: "#1F5FA8", fillOpacity: 1 })
        .addTo(leafletMap);
    }
    status.textContent = "Producers are now sorted by distance from you.";
    drawList();
  }, () => {
    status.textContent = "Location not shared. You can still search by town or village.";
  });
});

async function loadMap() {
  try {
    const data = await api.get("/api/member/map");
    producers = data.producers;
    buildMap();
    drawList();
  } catch (error) {
    ui.notice(document.getElementById("load-error"), error.message);
  }
}

loadMap();
