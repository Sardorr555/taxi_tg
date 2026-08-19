// Initialize Telegram WebApp SDK
const tg = window.Telegram?.WebApp;
if (tg) {
  tg.ready();
  tg.expand();
  // Enable closing confirmation
  tg.enableClosingConfirmation();
}

// Global App State
const state = {
  pickup: {
    lat: 55.7558,
    lon: 37.6173,
    address: "Красная площадь, Москва",
  },
  dropoff: {
    lat: 55.7512,
    lon: 37.6534,
    address: "Курский вокзал, Москва",
  },
  currentTariff: "economy",
  selectedOptions: [],
  promoCode: null,
  promoDiscount: 0,
  paymentMethod: "cash",
  comment: "",
  distanceKm: 4.2,
  durationMin: 12,
};

// Tariffs definition
const TARIFFS = [
  { code: "economy", name: "Эконом", icon: "🚗", base: 120, perKm: 25, perMin: 5, min: 150, time: "3 мин" },
  { code: "comfort", name: "Комфорт", icon: "🚘", base: 180, perKm: 35, perMin: 7, min: 220, time: "4 мин" },
  { code: "business", name: "Бизнес", icon: "💼", base: 350, perKm: 55, perMin: 12, min: 450, time: "6 мин" },
  { code: "minivan", name: "Минивэн", icon: "🚐", base: 300, perKm: 45, perMin: 10, min: 380, time: "5 мин" },
  { code: "delivery", name: "Доставка", icon: "📦", base: 140, perKm: 28, perMin: 5, min: 180, time: "7 мин" },
];

let map, markerA, markerB, routePolyline;
let activeTaxiMarkers = [];

// DOM Elements
const inputPickup = document.getElementById("input-pickup");
const inputDropoff = document.getElementById("input-dropoff");
const clearPickup = document.getElementById("clear-pickup");
const clearDropoff = document.getElementById("clear-dropoff");
const suggestionsBox = document.getElementById("suggestions-box");
const tariffsList = document.getElementById("tariffs-list");
const routeStats = document.getElementById("route-stats");
const statDistance = document.getElementById("stat-distance");
const statDuration = document.getElementById("stat-duration");
const btnSubmitOrder = document.getElementById("btn-submit-order");
const btnFinalPrice = document.getElementById("btn-final-price");
const btnOldPrice = document.getElementById("btn-old-price");
const btnSubtext = document.getElementById("btn-subtext");
const btnGps = document.getElementById("btn-gps");

// Modals
const optionsModal = document.getElementById("options-modal");
const promoModal = document.getElementById("promo-modal");
const paymentModal = document.getElementById("payment-modal");

// --- INITIALIZATION ---
document.addEventListener("DOMContentLoaded", () => {
  initMap();
  renderTariffs();
  setupEventListeners();
  updateCalculation();
});

// Setup Leaflet Map
function initMap() {
  const initialLat = state.pickup.lat;
  const initialLon = state.pickup.lon;

  // Dark/Light modern tile layer (CartoDB Positron / DarkMatter)
  const isDark = true;
  const tileUrl = isDark
    ? "https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png"
    : "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png";

  map = L.map("map", {
    zoomControl: false,
    attributionControl: false,
  }).setView([initialLat, initialLon], 14);

  L.tileLayer(tileUrl, { maxZoom: 19 }).addTo(map);

  // Custom Icon for Point A
  const iconA = L.divIcon({
    className: "custom-pin-container",
    html: '<div class="custom-pin pin-a">A</div>',
    iconSize: [32, 32],
    iconAnchor: [16, 16],
  });

  // Custom Icon for Point B
  const iconB = L.divIcon({
    className: "custom-pin-container",
    html: '<div class="custom-pin pin-b">B</div>',
    iconSize: [32, 32],
    iconAnchor: [16, 16],
  });

  markerA = L.marker([state.pickup.lat, state.pickup.lon], { icon: iconA, draggable: true }).addTo(map);
  markerB = L.marker([state.dropoff.lat, state.dropoff.lon], { icon: iconB, draggable: true }).addTo(map);

  // Draggable marker listeners
  markerA.on("dragend", async (e) => {
    const pos = e.target.getLatLng();
    state.pickup.lat = pos.lat;
    state.pickup.lon = pos.lng;
    triggerHaptic("selection");
    const addr = await reverseGeocode(pos.lat, pos.lng);
    state.pickup.address = addr;
    inputPickup.value = addr;
    updateCalculation();
  });

  markerB.on("dragend", async (e) => {
    const pos = e.target.getLatLng();
    state.dropoff.lat = pos.lat;
    state.dropoff.lon = pos.lng;
    triggerHaptic("selection");
    const addr = await reverseGeocode(pos.lat, pos.lng);
    state.dropoff.address = addr;
    inputDropoff.value = addr;
    updateCalculation();
  });

  // Click on map to set Destination
  map.on("click", async (e) => {
    state.dropoff.lat = e.latlng.lat;
    state.dropoff.lon = e.latlng.lng;
    markerB.setLatLng(e.latlng);
    triggerHaptic("selection");
    const addr = await reverseGeocode(e.latlng.lat, e.latlng.lng);
    state.dropoff.address = addr;
    inputDropoff.value = addr;
    clearDropoff.style.display = "block";
    updateCalculation();
  });

  // Render initial inputs
  inputPickup.value = state.pickup.address;
  inputDropoff.value = state.dropoff.address;
  clearPickup.style.display = "block";
  clearDropoff.style.display = "block";

  spawnLiveTaxis(initialLat, initialLon);
}

// Spawns simulated live taxis moving around
function spawnLiveTaxis(centerLat, centerLon) {
  const taxiIcon = L.divIcon({
    html: '<div class="taxi-marker-icon">🚖</div>',
    iconSize: [28, 28],
    iconAnchor: [14, 14],
  });

  for (let i = 0; i < 4; i++) {
    const lat = centerLat + (Math.random() - 0.5) * 0.015;
    const lon = centerLon + (Math.random() - 0.5) * 0.015;
    const marker = L.marker([lat, lon], { icon: taxiIcon }).addTo(map);
    activeTaxiMarkers.push(marker);
  }
}

// Render Tariff cards
function renderTariffs() {
  tariffsList.innerHTML = "";
  TARIFFS.forEach((t) => {
    const card = document.createElement("div");
    card.className = `tariff-card ${t.code === state.currentTariff ? "active" : ""}`;
    card.dataset.code = t.code;

    const price = calculateTariffPrice(t);

    card.innerHTML = `
      <div class="tariff-icon">${t.icon}</div>
      <div class="tariff-name">${t.name}</div>
      <div class="tariff-price" id="tariff-price-${t.code}">${price} ₽</div>
      <div class="tariff-time">${t.time}</div>
    `;

    card.addEventListener("click", () => {
      state.currentTariff = t.code;
      document.querySelectorAll(".tariff-card").forEach((c) => c.classList.remove("active"));
      card.classList.add("active");
      triggerHaptic("impact", "light");
      updateCalculation();
    });

    tariffsList.appendChild(card);
  });
}

// Calculate individual tariff price
function calculateTariffPrice(t) {
  const baseCost = t.base + state.distanceKm * t.perKm + state.durationMin * t.perMin;
  return Math.max(t.min, Math.round(baseCost));
}

// Update Calculations and Map Polyline
function updateCalculation() {
  // Distance using Haversine
  const R = 6371;
  const dLat = ((state.dropoff.lat - state.pickup.lat) * Math.PI) / 180;
  const dLon = ((state.dropoff.lon - state.pickup.lon) * Math.PI) / 180;
  const a =
    Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos((state.pickup.lat * Math.PI) / 180) *
      Math.cos((state.dropoff.lat * Math.PI) / 180) *
      Math.sin(dLon / 2) *
      Math.sin(dLon / 2);
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  const rawDist = R * c;

  state.distanceKm = Math.max(0.5, Math.round(rawDist * 1.3 * 10) / 10);
  state.durationMin = Math.max(5, Math.round(state.distanceKm * 2.5 + 3));

  // Update Route Stats
  routeStats.style.display = "flex";
  statDistance.textContent = `${state.distanceKm} км`;
  statDuration.textContent = `~${state.durationMin} мин`;

  // Draw Polyline Route
  if (routePolyline) {
    map.removeLayer(routePolyline);
  }
  const routePoints = [
    [state.pickup.lat, state.pickup.lon],
    [state.dropoff.lat, state.dropoff.lon],
  ];
  routePolyline = L.polyline(routePoints, {
    color: "#ffd000",
    weight: 5,
    opacity: 0.85,
    lineCap: "round",
    dashArray: "1, 8",
  }).addTo(map);

  // Fit bounds
  map.fitBounds(routePoints, { padding: [80, 80], maxZoom: 15 });

  // Update Tariffs Display
  TARIFFS.forEach((t) => {
    const el = document.getElementById(`tariff-price-${t.code}`);
    if (el) {
      el.textContent = `${calculateTariffPrice(t)} ₽`;
    }
  });

  // Calculate final selected price
  const currTariffObj = TARIFFS.find((t) => t.code === state.currentTariff) || TARIFFS[0];
  let subtotal = calculateTariffPrice(currTariffObj);

  // Add options
  state.selectedOptions.forEach((opt) => {
    if (opt === "child_seat") subtotal += 100;
    if (opt === "pet") subtotal += 150;
    if (opt === "ac") subtotal += 50;
    if (opt === "trunk") subtotal += 100;
  });

  // Discount
  let discount = 0;
  if (state.promoDiscount > 0) {
    discount = Math.round(subtotal * (state.promoDiscount / 100));
    btnOldPrice.textContent = `${subtotal} ₽`;
    btnOldPrice.style.display = "inline-block";
  } else {
    btnOldPrice.style.display = "none";
  }

  const finalPrice = Math.max(currTariffObj.min, subtotal - discount);
  btnFinalPrice.textContent = `${finalPrice} ₽`;
  btnSubtext.textContent = `${currTariffObj.name} • ${state.distanceKm} км • ~${state.durationMin} мин`;
}

// Geocoding helpers
async function reverseGeocode(lat, lon) {
  try {
    const res = await fetch(`https://nominatim.openstreetmap.org/reverse?lat=${lat}&lon=${lon}&format=json&accept-language=ru`);
    const data = await res.json();
    if (data && data.address) {
      const road = data.address.road || data.address.pedestrian || data.address.street;
      const house = data.address.house_number;
      if (road) {
        return house ? `${road}, д. ${house}` : road;
      }
      return data.display_name.split(",")[0] || `${lat.toFixed(4)}, ${lon.toFixed(4)}`;
    }
  } catch (err) {
    console.warn("Geocoding err:", err);
  }
  return `${lat.toFixed(4)}, ${lon.toFixed(4)}`;
}

// Autocomplete search
let debounceTimer;
function setupSearchAutocomplete(inputEl, isPickup) {
  inputEl.addEventListener("input", (e) => {
    const query = e.target.value.trim();
    if (isPickup) clearPickup.style.display = query ? "block" : "none";
    else clearDropoff.style.display = query ? "block" : "none";

    clearTimeout(debounceTimer);
    if (query.length < 3) {
      suggestionsBox.style.display = "none";
      return;
    }

    debounceTimer = setTimeout(async () => {
      try {
        const res = await fetch(`https://nominatim.openstreetmap.org/search?q=${encodeURIComponent(query)}&format=json&limit=4&accept-language=ru`);
        const list = await res.json();
        renderSuggestions(list, isPickup);
      } catch (err) {
        console.warn("Search err:", err);
      }
    }, 350);
  });
}

function renderSuggestions(list, isPickup) {
  suggestionsBox.innerHTML = "";
  if (!list || list.length === 0) {
    suggestionsBox.style.display = "none";
    return;
  }

  list.forEach((item) => {
    const div = document.createElement("div");
    div.className = "suggestion-item";
    div.innerHTML = `<span class="sugg-icon">📍</span> <span>${item.display_name}</span>`;
    div.addEventListener("click", () => {
      const lat = parseFloat(item.lat);
      const lon = parseFloat(item.lon);
      const shortName = item.display_name.split(",").slice(0, 2).join(",");

      if (isPickup) {
        state.pickup.lat = lat;
        state.pickup.lon = lon;
        state.pickup.address = shortName;
        inputPickup.value = shortName;
        markerA.setLatLng([lat, lon]);
      } else {
        state.dropoff.lat = lat;
        state.dropoff.lon = lon;
        state.dropoff.address = shortName;
        inputDropoff.value = shortName;
        markerB.setLatLng([lat, lon]);
      }

      suggestionsBox.style.display = "none";
      triggerHaptic("selection");
      updateCalculation();
    });
    suggestionsBox.appendChild(div);
  });

  suggestionsBox.style.display = "block";
}

// Setup Event Listeners
function setupEventListeners() {
  setupSearchAutocomplete(inputPickup, true);
  setupSearchAutocomplete(inputDropoff, false);

  clearPickup.addEventListener("click", () => {
    inputPickup.value = "";
    clearPickup.style.display = "none";
    inputPickup.focus();
  });

  clearDropoff.addEventListener("click", () => {
    inputDropoff.value = "";
    clearDropoff.style.display = "none";
    inputDropoff.focus();
  });

  // Quick Chips
  document.querySelectorAll(".chip").forEach((chip) => {
    chip.addEventListener("click", async () => {
      const addr = chip.dataset.address;
      inputDropoff.value = addr;
      clearDropoff.style.display = "block";
      state.dropoff.address = addr;
      triggerHaptic("impact", "light");

      try {
        const res = await fetch(`https://nominatim.openstreetmap.org/search?q=${encodeURIComponent(addr)}&format=json&limit=1&accept-language=ru`);
        const list = await res.json();
        if (list && list.length > 0) {
          state.dropoff.lat = parseFloat(list[0].lat);
          state.dropoff.lon = parseFloat(list[0].lon);
          markerB.setLatLng([state.dropoff.lat, state.dropoff.lon]);
        }
      } catch (e) {}

      updateCalculation();
    });
  });

  // GPS Button
  btnGps.addEventListener("click", () => {
    triggerHaptic("impact", "medium");
    if (navigator.geolocation) {
      navigator.geolocation.getCurrentPosition(
        async (pos) => {
          const lat = pos.coords.latitude;
          const lon = pos.coords.longitude;
          state.pickup.lat = lat;
          state.pickup.lon = lon;
          markerA.setLatLng([lat, lon]);
          map.setView([lat, lon], 15);
          const addr = await reverseGeocode(lat, lon);
          state.pickup.address = addr;
          inputPickup.value = addr;
          updateCalculation();
        },
        (err) => {
          alert("Не удалось определить геолокацию. Разрешите доступ к GPS.");
        }
      );
    }
  });

  // Options Modal
  document.getElementById("btn-open-options").addEventListener("click", () => {
    optionsModal.style.display = "flex";
  });
  document.getElementById("close-options").addEventListener("click", () => {
    optionsModal.style.display = "none";
  });
  document.getElementById("apply-options").addEventListener("click", () => {
    const checks = document.querySelectorAll(".opt-check:checked");
    state.selectedOptions = Array.from(checks).map((c) => c.value);
    state.comment = document.getElementById("input-comment").value.trim();
    
    const count = state.selectedOptions.length;
    document.getElementById("options-label").textContent = count > 0 ? `Пожелания (${count})` : "Пожелания";
    document.getElementById("btn-open-options").classList.toggle("active-pill", count > 0);
    
    optionsModal.style.display = "none";
    triggerHaptic("notification", "success");
    updateCalculation();
  });

  // Promo Modal
  document.getElementById("btn-open-promo").addEventListener("click", () => {
    promoModal.style.display = "flex";
  });
  document.getElementById("close-promo").addEventListener("click", () => {
    promoModal.style.display = "none";
  });
  document.getElementById("btn-apply-promo").addEventListener("click", () => {
    const code = document.getElementById("input-promocode").value.trim().toUpperCase();
    const msgEl = document.getElementById("promo-message");
    
    const promos = {
      START10: 10,
      TAXI2026: 15,
      VIP50: 50,
      BONUS150: 15,
    };

    if (promos[code]) {
      state.promoCode = code;
      state.promoDiscount = promos[code];
      msgEl.className = "promo-msg success";
      msgEl.textContent = `Промокод «${code}» применен! Скидка ${promos[code]}%`;
      msgEl.style.display = "block";
      
      document.getElementById("promo-label").textContent = `-${promos[code]}% ✅`;
      document.getElementById("btn-open-promo").classList.add("active-pill");
      triggerHaptic("notification", "success");
      updateCalculation();
      
      setTimeout(() => {
        promoModal.style.display = "none";
      }, 1000);
    } else {
      msgEl.className = "promo-msg error";
      msgEl.textContent = "Неверный промокод или срок действия истек";
      msgEl.style.display = "block";
      triggerHaptic("notification", "error");
    }
  });

  // Payment Modal
  document.getElementById("btn-open-payment").addEventListener("click", () => {
    paymentModal.style.display = "flex";
  });
  document.getElementById("close-payment").addEventListener("click", () => {
    paymentModal.style.display = "none";
  });
  document.querySelectorAll(".payment-option").forEach((opt) => {
    opt.addEventListener("click", () => {
      document.querySelectorAll(".payment-option").forEach((o) => o.classList.remove("selected"));
      opt.classList.add("selected");
      state.paymentMethod = opt.dataset.method;
      document.getElementById("payment-icon").textContent = opt.dataset.icon;
      document.getElementById("payment-label").textContent = opt.dataset.name;
      triggerHaptic("selection");
      setTimeout(() => {
        paymentModal.style.display = "none";
      }, 200);
    });
  });

  // SUBMIT ORDER
  btnSubmitOrder.addEventListener("click", () => {
    triggerHaptic("impact", "heavy");

    const orderPayload = {
      pickup_address: state.pickup.address,
      pickup_lat: state.pickup.lat,
      pickup_lon: state.pickup.lon,
      dropoff_address: state.dropoff.address,
      dropoff_lat: state.dropoff.lat,
      dropoff_lon: state.dropoff.lon,
      tariff: state.currentTariff,
      options: state.selectedOptions,
      comment: state.comment,
      payment_method: state.paymentMethod,
      promo_code: state.promoCode,
      distance_km: state.distanceKm,
      duration_min: state.durationMin,
    };

    console.log("Submitting order payload:", orderPayload);

    if (tg && tg.sendData) {
      tg.sendData(JSON.stringify(orderPayload));
      tg.close();
    } else {
      // Browser fallback demo
      alert(
        `🚕 Заказ успешно отправлен в Telegram!\n\n` +
        `Откуда: ${state.pickup.address}\n` +
        `Куда: ${state.dropoff.address}\n` +
        `Тариф: ${state.currentTariff.toUpperCase()}\n` +
        `Оплата: ${state.paymentMethod}\n` +
        `Сумма: ${btnFinalPrice.textContent}`
      );
    }
  });
}

// Telegram Haptic Feedback wrapper
function triggerHaptic(type, style = "light") {
  if (!tg?.HapticFeedback) return;
  try {
    if (type === "impact") tg.HapticFeedback.impactOccurred(style);
    else if (type === "notification") tg.HapticFeedback.notificationOccurred(style);
    else if (type === "selection") tg.HapticFeedback.selectionChanged();
  } catch (e) {}
}
