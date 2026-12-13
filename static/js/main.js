(() => {
  const root = document.documentElement;
  const themeToggle = document.getElementById("themeToggle");
  let savedTheme = null;
  try { savedTheme = localStorage.getItem("sos-theme"); } catch (_) { /* Storage may be disabled. */ }
  if (savedTheme === "light" || savedTheme === "dark") {
    root.setAttribute("data-bs-theme", savedTheme);
  }
  const updateThemeButton = () => {
    if (!themeToggle) return;
    const light = root.getAttribute("data-bs-theme") === "light";
    themeToggle.innerHTML = light
      ? '<i class="fa-regular fa-moon"></i>'
      : '<i class="fa-regular fa-sun"></i>';
    themeToggle.setAttribute("aria-label", `Switch to ${light ? "dark" : "light"} theme`);
  };
  updateThemeButton();
  themeToggle?.addEventListener("click", () => {
    const next = root.getAttribute("data-bs-theme") === "light" ? "dark" : "light";
    root.setAttribute("data-bs-theme", next);
    try { localStorage.setItem("sos-theme", next); } catch (_) { /* Keep the theme for this page only. */ }
    updateThemeButton();
  });

  const mapElement = document.getElementById("locationMap");
  if (mapElement && window.L) {
    const latitude = Number(mapElement.dataset.lat);
    const longitude = Number(mapElement.dataset.lng);
    if (Number.isFinite(latitude) && Number.isFinite(longitude)) {
      const map = L.map(mapElement, { scrollWheelZoom: false, zoomControl: true })
        .setView([latitude, longitude], 15);
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      }).addTo(map);
      L.marker([latitude, longitude]).addTo(map);
    }
  }

  const chartElement = document.getElementById("alertActivityChart");
  if (chartElement && window.Chart) {
    const labels = JSON.parse(chartElement.dataset.labels);
    const values = JSON.parse(chartElement.dataset.values);
    const light = root.getAttribute("data-bs-theme") === "light";
    new Chart(chartElement, {
      type: "bar",
      data: {
        labels: labels.map((date) => new Date(`${date}T00:00:00`).toLocaleDateString(undefined, { weekday: "short" })),
        datasets: [{
          data: values,
          backgroundColor: "rgba(113, 121, 247, .65)",
          hoverBackgroundColor: "#858bff",
          borderRadius: 7,
          maxBarThickness: 38,
        }],
      },
      options: {
        maintainAspectRatio: false,
        plugins: { legend: { display: false }, tooltip: { displayColors: false } },
        scales: {
          x: { grid: { display: false }, ticks: { color: light ? "#718096" : "#8998ad" }, border: { display: false } },
          y: { beginAtZero: true, ticks: { precision: 0, color: light ? "#718096" : "#8998ad" }, grid: { color: light ? "rgba(36,55,83,.08)" : "rgba(174,193,221,.08)" }, border: { display: false } },
        },
      },
    });
  }
})();
