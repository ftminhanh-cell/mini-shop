// Biểu đồ doanh thu (Chart.js) dùng chung cho Seller và Admin.
// Mỗi khối [data-revenue-chart] cần: data-url, data-secondary-label.
document.addEventListener("DOMContentLoaded", () => {
    if (!window.Chart) return;

    const fmtVnd = (v) => new Intl.NumberFormat("vi-VN").format(Math.round(v || 0)) + " đ";
    const fmtShort = (v) => {
        if (v >= 1e9) return (v / 1e9).toFixed(1).replace(/\.0$/, "") + " tỷ";
        if (v >= 1e6) return (v / 1e6).toFixed(1).replace(/\.0$/, "") + " tr";
        if (v >= 1e3) return Math.round(v / 1e3) + "k";
        return String(v);
    };
    const STATUS = {
        "Cho xac nhan": ["Chờ xác nhận", "#f59e0b"],
        "Da xac nhan": ["Đã xác nhận", "#0ea5e9"],
        "Dang giao": ["Đang giao", "#2563eb"],
        "Da giao": ["Đã giao", "#16a34a"],
        "Da huy": ["Đã hủy", "#9ca3af"],
    };

    document.querySelectorAll("[data-revenue-chart]").forEach((root) => {
        const url = root.dataset.url;
        const secLabel = root.dataset.secondaryLabel || "Thực nhận";
        const canvas = root.querySelector(".js-revenue-canvas");
        const statusCanvas = root.querySelector(".js-status-canvas");
        const shopsCanvas = root.querySelector(".js-shops-canvas");
        const errEl = root.querySelector(".js-chart-error");
        const sum = (k) => root.querySelector(`[data-sum="${k}"]`);
        let revenueChart = null, statusChart = null, shopsChart = null, currentRange = "30";

        function destroy(c) { if (c) c.destroy(); return null; }

        function draw(data) {
            if (errEl) errEl.classList.add("d-none");
            if (sum("revenue")) sum("revenue").textContent = fmtVnd(data.totals.revenue);
            if (sum("secondary")) sum("secondary").textContent = fmtVnd(data.totals.secondary);
            if (sum("orders")) sum("orders").textContent = data.totals.orders;

            revenueChart = destroy(revenueChart);
            revenueChart = new Chart(canvas, {
                data: {
                    labels: data.labels,
                    datasets: [
                        { type: "bar", label: "Doanh thu", data: data.revenue, backgroundColor: "rgba(37,99,235,.75)", borderRadius: 4, order: 2 },
                        { type: "line", label: secLabel, data: data.secondary, borderColor: "#16a34a", backgroundColor: "#16a34a",
                          tension: .3, pointRadius: data.labels.length > 40 ? 0 : 3, order: 1 },
                    ],
                },
                options: {
                    responsive: true, maintainAspectRatio: false,
                    interaction: { mode: "index", intersect: false },
                    scales: {
                        y: { beginAtZero: true, ticks: { callback: (v) => fmtShort(v) } },
                        x: { ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 12 }, grid: { display: false } },
                    },
                    plugins: {
                        legend: { position: "bottom" },
                        tooltip: {
                            callbacks: {
                                label: (ctx) => `${ctx.dataset.label}: ${fmtVnd(ctx.parsed.y)}`,
                                afterBody: (items) => `Số đơn: ${data.orders[items[0].dataIndex]}`,
                            },
                        },
                    },
                },
            });

            if (statusCanvas) {
                statusChart = destroy(statusChart);
                const keys = Object.keys(data.status || {});
                const wrap = statusCanvas.closest(".chart-box");
                const empty = root.querySelector(".js-status-empty");
                if (!keys.length) {
                    wrap.classList.add("d-none");
                    if (empty) empty.classList.remove("d-none");
                } else {
                    wrap.classList.remove("d-none");
                    if (empty) empty.classList.add("d-none");
                    statusChart = new Chart(statusCanvas, {
                        type: "doughnut",
                        data: {
                            labels: keys.map((k) => (STATUS[k] || [k])[0]),
                            datasets: [{ data: keys.map((k) => data.status[k]), backgroundColor: keys.map((k) => (STATUS[k] || [k, "#64748b"])[1]) }],
                        },
                        options: { responsive: true, maintainAspectRatio: false, cutout: "62%", plugins: { legend: { position: "bottom" } } },
                    });
                }
            }

            if (shopsCanvas) {
                shopsChart = destroy(shopsChart);
                const shops = data.top_shops || [];
                const wrap = shopsCanvas.closest(".chart-box");
                const empty = root.querySelector(".js-shops-empty");
                wrap.classList.toggle("d-none", !shops.length);
                if (empty) empty.classList.toggle("d-none", !!shops.length);
                if (shops.length) {
                    shopsChart = new Chart(shopsCanvas, {
                        type: "bar",
                        data: { labels: shops.map((s) => s.name), datasets: [{ label: "Doanh thu", data: shops.map((s) => s.revenue), backgroundColor: "rgba(245,158,11,.85)", borderRadius: 4 }] },
                        options: {
                            indexAxis: "y", responsive: true, maintainAspectRatio: false,
                            scales: { x: { beginAtZero: true, ticks: { callback: (v) => fmtShort(v) } } },
                            plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => fmtVnd(c.parsed.x) } } },
                        },
                    });
                }
            }
        }

        async function load(range) {
            currentRange = range;
            root.querySelectorAll("[data-range]").forEach((b) => b.classList.toggle("active", b.dataset.range === range));
            try {
                const res = await fetch(`${url}?range=${encodeURIComponent(range)}`, { headers: { Accept: "application/json" } });
                const data = await res.json();
                if (!res.ok || !data.ok) throw new Error();
                draw(data);
            } catch (_) {
                if (errEl) errEl.classList.remove("d-none");
            }
        }

        root.querySelectorAll("[data-range]").forEach((b) => b.addEventListener("click", () => load(b.dataset.range)));
        load(currentRange);
    });
});
