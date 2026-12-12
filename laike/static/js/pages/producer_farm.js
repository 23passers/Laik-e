/*
 * "My farm" on the producer's profile page: farm name, village,
 * description, photo, and the farm's position for the members' map (FR-10).
 * The position is set by tapping the map, or with "Use my current location".
 */
const farmForm = document.getElementById("farm-form");
const farmError = document.getElementById("farm-error");
const farmSuccess = document.getElementById("farm-success");
const positionText = document.getElementById("position-text");
let farmMap = null;
let farmMarker = null;

// The same pin as on the members' map
const farmPin = () => L.divIcon({
  className: "map-pin",
  html: `<svg viewBox="0 0 24 24" width="36" height="36" aria-hidden="true">
           <path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0" fill="#F2DC5D" stroke="#3E1F47" stroke-width="2"/>
           <circle cx="12" cy="10" r="3" fill="none" stroke="#3E1F47" stroke-width="2"/></svg>`,
  iconSize: [36, 36],
  iconAnchor: [18, 34],
});

function setPosition(lat, lon, moveMap, saved) {
  farmForm.latitude.value = lat.toFixed(6);
  farmForm.longitude.value = lon.toFixed(6);
  positionText.textContent = saved
    ? `Your farm is pinned at ${lat.toFixed(4)}, ${lon.toFixed(4)}.`
    : `Pin moved to ${lat.toFixed(4)}, ${lon.toFixed(4)}. Press "Save farm details" to keep it.`;
  if (farmMap) {
    if (farmMarker) farmMarker.setLatLng([lat, lon]);
    else farmMarker = L.marker([lat, lon], { icon: farmPin() }).addTo(farmMap);
    if (moveMap) farmMap.setView([lat, lon], 13);
  }
}

function buildFarmMap(lat, lon) {
  if (typeof L === "undefined") {                 // no internet: map not loaded
    document.getElementById("farm-map").hidden = true;
    document.getElementById("farm-map-offline").hidden = false;
    return;
  }
  // Start at the farm, or over Greece when no position is set yet
  farmMap = L.map("farm-map", { scrollWheelZoom: false })
    .setView(lat != null ? [lat, lon] : [38.3, 23.5], lat != null ? 13 : 7);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 18,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(farmMap);
  farmMap.on("click", (event) => setPosition(event.latlng.lat, event.latlng.lng, false));
  if (lat != null) setPosition(lat, lon, false, true);
}

document.getElementById("use-location").addEventListener("click", () => {
  if (!navigator.geolocation) {
    positionText.textContent = "Your browser cannot share your location. Please tap the map.";
    return;
  }
  positionText.textContent = "Finding your location…";
  navigator.geolocation.getCurrentPosition(
    (pos) => setPosition(pos.coords.latitude, pos.coords.longitude, true),
    () => { positionText.textContent = "Location not shared. Please tap the map instead."; });
});

// --- Farm photo: uploaded as soon as it is chosen
const farmPhotoInput = document.getElementById("farm-photo");
const farmPhotoPreview = document.getElementById("farm-photo-preview");
const farmPhotoRemove = document.getElementById("farm-photo-remove");

function showFarmPhoto(url) {
  farmPhotoPreview.src = url || "";
  farmPhotoPreview.hidden = !url;
  farmPhotoRemove.hidden = !url;
  document.getElementById("farm-photo-label").textContent =
    url ? "Change the photo" : "Add a photo of your farm";
}

farmPhotoInput.addEventListener("change", async () => {
  const file = farmPhotoInput.files[0];
  if (!file) return;
  ui.notice(farmError, "");
  try {
    const image = await forms.readPhoto(file);
    const result = await api.send("PUT", "/api/producer/farm/photo", { image });
    showFarmPhoto(result.photo_url);
    ui.notice(farmSuccess, "Your farm photo has been saved.");
  } catch (error) {
    ui.notice(farmError, error.message);
  }
  farmPhotoInput.value = "";
});

farmPhotoRemove.addEventListener("click", async () => {
  try {
    await api.send("DELETE", "/api/producer/farm/photo", {});
    showFarmPhoto(null);
    ui.notice(farmSuccess, "The photo has been removed.");
  } catch (error) {
    ui.notice(farmError, error.message);
  }
});

// --- Save the details
farmForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  ui.notice(farmError, "");
  ui.notice(farmSuccess, "");
  const data = forms.values(farmForm);
  if (data.farm_name.trim().length < 2) {
    ui.notice(farmError, "Please enter the name of your farm.");
    return;
  }
  const button = document.getElementById("farm-save");
  forms.setBusy(button, true, "Saving…");
  try {
    const result = await api.send("PUT", "/api/producer/farm", data);
    ui.notice(farmSuccess, result.message);
  } catch (error) {
    ui.notice(farmError, error.message);
  }
  forms.setBusy(button, false);
});

(async () => {
  try {
    const farm = await api.get("/api/producer/farm");
    farmForm.farm_name.value = farm.farm_name || "";
    farmForm.location.value = farm.location || "";
    farmForm.description.value = farm.description || "";
    showFarmPhoto(farm.photo_url);
    buildFarmMap(farm.latitude, farm.longitude);
    if (farm.latitude != null && !farmMap) {     // map offline: still keep the saved pin
      setPosition(farm.latitude, farm.longitude, false, true);
    }
    if (farm.latitude == null) positionText.textContent = "No position set yet. Members will not see you on the map.";
  } catch (error) {
    ui.notice(farmError, error.message);
  }
})();
