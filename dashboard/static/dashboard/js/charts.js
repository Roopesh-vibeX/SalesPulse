// ---------- Count-up numbers on the dashboard cards ----------
(function () {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  document.querySelectorAll(".count").forEach((el) => {
    const original = el.textContent.trim();
    const target = parseInt(original.replace(/[^\d]/g, ""), 10);
    if (isNaN(target)) return;

    const prefix = original.startsWith("₹") ? "₹" : "";
    const duration = 1400;
    const start = performance.now();

    function tick(now) {
      const t = Math.max(0, Math.min((now - start) / duration, 1));
      const eased = 1 - Math.pow(1 - t, 3);            // fast start, slow finish
      el.textContent = prefix + Math.round(target * eased).toLocaleString("en-US");
      if (t < 1) requestAnimationFrame(tick);
      else el.textContent = original;                  // end on the exact original text
    }
    requestAnimationFrame(tick);
  });
})();

// ---------- Charts ----------
(function () {
  const dataEl = document.getElementById("chart-data");
  if (!dataEl) return;                       // page has no charts
  const data = JSON.parse(dataEl.textContent);

  const NEON = "#39FF88";
  const MOSS = "#6DBF63";
  const TEXT = "#eef3ee";
  const MUTED = "#7d8a7d";
  const GRID = "#172017";
  const PANEL = "#0a0d0a";
  const SHADES = [NEON, MOSS, "#2f8f5b", "#4f7a4b", "#9ee0a0", "#1f4d34"];

  Chart.defaults.color = MUTED;
  Chart.defaults.font.family = "Inter, sans-serif";
  Chart.defaults.borderColor = GRID;

  const rupee = (v) => "₹" + Number(v).toLocaleString("en-IN");

  function draw(id, config) {
    const canvas = document.getElementById(id);
    if (canvas) new Chart(canvas, config);
  }

  const tooltipStyle = {
    backgroundColor: PANEL,
    borderColor: "#2a3a2a",
    borderWidth: 1,
    titleColor: "#fff",
    bodyColor: TEXT,
    padding: 12,
    displayColors: false,
  };

  const growIn = { duration: 1300, easing: "easeOutQuart" };

  // ---- Monthly revenue (line that draws itself) ----
  if (data.monthly) {
    const n = data.monthly.values.length;
    const perPoint = 1800 / n;

    const startY = (ctx) =>
      ctx.index === 0
        ? ctx.chart.scales.y.getPixelForValue(0)
        : ctx.chart.getDatasetMeta(ctx.datasetIndex).data[ctx.index - 1].getProps(["y"], true).y;

    draw("monthlyChart", {
      type: "line",
      data: {
        labels: data.monthly.labels,
        datasets: [{
          data: data.monthly.values,
          borderColor: NEON,
          backgroundColor: "rgba(57, 255, 136, 0.09)",
          fill: true,
          cubicInterpolationMode: "monotone",       // smooth, but never overshoots
          borderWidth: 2,
          pointRadius: 4,
          pointHoverRadius: 6,
          pointBackgroundColor: NEON,
          segment: { borderDash: (c) => (c.p1DataIndex === n - 1 ? [6, 6] : undefined) },
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: {
          x: {
            type: "number", easing: "linear", duration: perPoint, from: NaN,
            delay(ctx) {
              if (ctx.type !== "data" || ctx.xStarted) return 0;
              ctx.xStarted = true;
              return ctx.index * perPoint;
            },
          },
          y: {
            type: "number", easing: "linear", duration: perPoint, from: startY,
            delay(ctx) {
              if (ctx.type !== "data" || ctx.yStarted) return 0;
              ctx.yStarted = true;
              return ctx.index * perPoint;
            },
          },
        },
        plugins: {
          legend: { display: false },
          tooltip: {
            ...tooltipStyle,
            callbacks: {
              label: (c) => rupee(c.parsed.y),
              afterLabel: (c) => (c.dataIndex === n - 1 ? "Month in progress" : ""),
            },
          },
        },
        scales: {
          y: { beginAtZero: true, ticks: { callback: rupee }, grid: { color: GRID } },
          x: { grid: { display: false } },
        },
      },
    });
  }

  // ---- Top products (horizontal bar) ----
  if (data.products) {
    draw("productsChart", {
      type: "bar",
      data: {
        labels: data.products.labels,
        datasets: [{ data: data.products.values, backgroundColor: MOSS, hoverBackgroundColor: NEON, borderRadius: 6, barThickness: 22 }],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        animation: growIn,
        plugins: {
          legend: { display: false },
          tooltip: { ...tooltipStyle, callbacks: { label: (c) => rupee(c.parsed.x) } },
        },
        scales: {
          x: { ticks: { callback: rupee, maxRotation: 0, autoSkip: true, maxTicksLimit: 5 }, grid: { color: GRID } },
          y: { grid: { display: false }, ticks: { color: TEXT } },
        },
      },
    });
  }

  // ---- Category share (doughnut) ----
  if (data.categories) {
    draw("categoriesChart", {
      type: "doughnut",
      data: {
        labels: data.categories.labels,
        datasets: [{
          data: data.categories.values,
          backgroundColor: SHADES,
          borderColor: PANEL,
          borderWidth: 3,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "66%",
        animation: { duration: 1600, easing: "easeOutQuart", animateRotate: true, animateScale: true },
        plugins: {
          legend: { position: "bottom", labels: { color: TEXT, usePointStyle: true, padding: 18 } },
          tooltip: { ...tooltipStyle, callbacks: { label: (c) => `${c.label}: ${rupee(c.parsed)}` } },
        },
      },
    });
  }

  // ---- Sales by city (vertical bar) ----
  if (data.cities) {
    draw("citiesChart", {
      type: "bar",
      data: {
        labels: data.cities.labels,
        datasets: [{ data: data.cities.values, backgroundColor: MOSS, hoverBackgroundColor: NEON, borderRadius: 6, maxBarThickness: 46 }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: growIn,
        plugins: {
          legend: { display: false },
          tooltip: { ...tooltipStyle, callbacks: { label: (c) => rupee(c.parsed.y) } },
        },
        scales: {
          y: { beginAtZero: true, ticks: { callback: rupee }, grid: { color: GRID } },
          x: { grid: { display: false } },
        },
      },
    });
  }
})();