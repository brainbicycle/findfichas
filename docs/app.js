const BA_CENTER = [-34.6037, -58.3816];

const LANG_KEY = "lavaya_lang";
let currentLang =
  localStorage.getItem(LANG_KEY) ||
  (navigator.language && navigator.language.toLowerCase().startsWith("en") ? "en" : "es");

function t(key) {
  return STRINGS[currentLang][key];
}

const map = L.map("map", { zoomControl: false }).setView(BA_CENTER, 12);

document.getElementById("zoom-in").addEventListener("click", () => map.zoomIn());
document.getElementById("zoom-out").addEventListener("click", () => map.zoomOut());

L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", {
  attribution:
    '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>',
  maxZoom: 19,
}).addTo(map);

const kioscoIcon = L.divIcon({
  className: "kiosco-pin",
  html: '<div class="kiosco-pin-dot"></div>',
  iconSize: [16, 16],
  popupAnchor: [0, -8],
});

const clusterGroup = L.markerClusterGroup({ maxClusterRadius: 50 });

function directionsUrl(lat, lng) {
  return `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}`;
}

function popupHtml(entry) {
  const label = entry.needs_review ? ` ${t("approxLocation")}` : "";
  return `
    <div class="kiosco-popup">
      <h3>${entry.address}</h3>
      <p>${entry.barrio}${label}</p>
      <a href="${directionsUrl(entry.lat, entry.lng)}" target="_blank" rel="noopener">${t("directions")}</a>
    </div>
  `;
}

const markerEntries = []; // {marker, entry} - kept around to re-render popups on language switch

fetch("comercios.json")
  .then((r) => r.json())
  .then((entries) => {
    for (const entry of entries) {
      if (entry.lat == null || entry.lng == null) continue;
      const marker = L.marker([entry.lat, entry.lng], { icon: kioscoIcon });
      marker.bindPopup(popupHtml(entry));
      markerEntries.push({ marker, entry });
      clusterGroup.addLayer(marker);
    }
    map.addLayer(clusterGroup);
  })
  .catch((err) => {
    console.error("Failed to load comercios.json", err);
  });

// --- Search bar (Photon, free OSM-based geocoder, no API key) ---
const searchInput = document.getElementById("search-input");
const searchResults = document.getElementById("search-results");
let searchDebounce = null;

searchInput.addEventListener("input", () => {
  clearTimeout(searchDebounce);
  const query = searchInput.value.trim();
  if (query.length < 3) {
    searchResults.innerHTML = "";
    return;
  }
  searchDebounce = setTimeout(() => runSearch(query), 300);
});

function runSearch(query) {
  const url = new URL("https://photon.komoot.io/api/");
  url.searchParams.set("q", query);
  url.searchParams.set("lat", BA_CENTER[0]);
  url.searchParams.set("lon", BA_CENTER[1]);
  url.searchParams.set("limit", 5);

  fetch(url)
    .then((r) => r.json())
    .then((data) => renderSearchResults(data.features || []))
    .catch((err) => console.error("Search failed", err));
}

function renderSearchResults(features) {
  searchResults.innerHTML = "";
  for (const feature of features) {
    const [lng, lat] = feature.geometry.coordinates;
    const props = feature.properties;
    const label = [props.name, props.street, props.city, props.state]
      .filter(Boolean)
      .join(", ");

    const div = document.createElement("div");
    div.className = "search-result";
    div.textContent = label;
    div.addEventListener("click", () => {
      map.setView([lat, lng], 17);
      searchResults.innerHTML = "";
      searchInput.value = label;
    });
    searchResults.appendChild(div);
  }
}

// --- "My location" button ---
const locateBtn = document.getElementById("locate-btn");
let userMarker = null;

locateBtn.addEventListener("click", () => {
  if (!navigator.geolocation) {
    alert(t("geolocationUnsupported"));
    return;
  }
  locateBtn.classList.add("active");
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      locateBtn.classList.remove("active");
      const { latitude, longitude } = pos.coords;
      if (userMarker) map.removeLayer(userMarker);
      userMarker = L.marker([latitude, longitude], {
        icon: L.divIcon({
          className: "user-pin",
          html: '<div class="user-pin-dot"></div>',
          iconSize: [18, 18],
        }),
      }).addTo(map);
      map.setView([latitude, longitude], 15);
    },
    (err) => {
      locateBtn.classList.remove("active");
      alert(t("geolocationError") + err.message);
    },
    { enableHighAccuracy: true, timeout: 10000 }
  );
});

// --- Language switch (ES / EN segmented control) ---
const langSwitchBtns = document.querySelectorAll(".lang-switch-btn");

const infoBtn = document.getElementById("info-btn");
const infoPanel = document.getElementById("info-panel");
const infoBlurb = document.getElementById("info-blurb");
const infoLink = document.getElementById("info-link");

function applyStaticStrings() {
  document.title = t("pageTitle");
  searchInput.placeholder = t("searchPlaceholder");
  locateBtn.title = t("locateTitle");
  locateBtn.setAttribute("aria-label", t("locateTitle"));
  infoBtn.title = t("infoTitle");
  infoBtn.setAttribute("aria-label", t("infoTitle"));
  infoBlurb.textContent = t("infoBlurb");
  infoLink.textContent = t("infoLink");
  for (const btn of langSwitchBtns) {
    btn.classList.toggle("active", btn.dataset.lang === currentLang);
  }
}

infoBtn.addEventListener("click", () => {
  infoPanel.classList.toggle("hidden");
});

function setLanguage(lang) {
  currentLang = lang;
  localStorage.setItem(LANG_KEY, lang);
  applyStaticStrings();
  for (const { marker, entry } of markerEntries) {
    marker.setPopupContent(popupHtml(entry));
  }
}

for (const btn of langSwitchBtns) {
  btn.addEventListener("click", () => setLanguage(btn.dataset.lang));
}

applyStaticStrings();
