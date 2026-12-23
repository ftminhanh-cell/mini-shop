// Đồng hồ đếm ngược Flash Sale + gợi ý tìm kiếm (kèm lịch sử tìm kiếm lưu trên trình duyệt).
// ảnh lỗi (file không tồn tại) -> hiện ô thay thế thay vì icon ảnh vỡ
function imgFallback(img) {
    if (!img || img.dataset.fb) return;
    img.dataset.fb = "1";
    const box = document.createElement("span");
    box.className = "img-fallback";
    box.innerHTML = '<i class="bi bi-image"></i>';
    img.replaceWith(box);
}
document.addEventListener("error", (e) => { if (e.target && e.target.tagName === "IMG") imgFallback(e.target); }, true);

document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("img").forEach((i) => { if (i.complete && i.naturalWidth === 0 && i.src) imgFallback(i); });
    const vb = document.getElementById("verifyBanner"), vbClose = document.getElementById("verifyBannerClose");
    if (vb) {
        if (sessionStorage.getItem("ms_hide_verify")) vb.remove();
        else if (vbClose) vbClose.addEventListener("click", () => { sessionStorage.setItem("ms_hide_verify", "1"); vb.remove(); });
    }
    // ---------------- đếm ngược
    const timers = Array.from(document.querySelectorAll("[data-countdown]")).map((box) => ({
        end: new Date(box.dataset.countdown).getTime(), el: box.querySelector(".js-countdown"),
    })).filter((t) => t.el && !isNaN(t.end));
    const pad = (n) => String(n).padStart(2, "0");
    const tick = () => {
        const now = Date.now();
        timers.forEach((t) => {
            const left = Math.max(0, Math.floor((t.end - now) / 1000));
            if (left === 0) { t.el.textContent = "Đã kết thúc"; return; }
            const d = Math.floor(left / 86400), h = Math.floor((left % 86400) / 3600);
            t.el.textContent = (d ? d + " ngày " : "") + `${pad(h)}:${pad(Math.floor((left % 3600) / 60))}:${pad(left % 60)}`;
        });
    };
    if (timers.length) { tick(); setInterval(tick, 1000); }

    // ---------------- gợi ý tìm kiếm
    const wrap = document.getElementById("searchWrap"), input = document.getElementById("searchInput");
    const box = document.getElementById("searchSuggest"), form = document.getElementById("searchForm");
    if (!wrap || !input || !box) return;
    const KEY = "ms_search_history";
    const readHist = () => { try { return JSON.parse(localStorage.getItem(KEY) || "[]"); } catch (_) { return []; } };
    const writeHist = (arr) => { try { localStorage.setItem(KEY, JSON.stringify(arr.slice(0, 6))); } catch (_) {} };
    const ICON = { product: "bi-box", category: "bi-grid", shop: "bi-shop", hot: "bi-fire", history: "bi-clock-history" };
    let items = [], active = -1, timer = null, seq = 0;

    function close() { box.classList.add("d-none"); active = -1; }
    function row(item) {
        const a = document.createElement("a");
        a.className = "suggest-item";
        a.href = item.url;
        const i = document.createElement("i");
        i.className = "bi " + (ICON[item.type] || "bi-search");
        const t = document.createElement("span");
        t.textContent = item.label;
        a.append(i, t);
        return a;
    }
    function render(list, heading) {
        items = list;
        box.innerHTML = "";
        if (!list.length) { close(); return; }
        if (heading) {
            const h = document.createElement("div");
            h.className = "suggest-head";
            h.textContent = heading;
            if (heading === "Tìm kiếm gần đây") {
                const clear = document.createElement("button");
                clear.type = "button";
                clear.textContent = "Xóa";
                clear.addEventListener("mousedown", (e) => { e.preventDefault(); writeHist([]); close(); });
                h.appendChild(clear);
            }
            box.appendChild(h);
        }
        list.forEach((it) => box.appendChild(row(it)));
        box.classList.remove("d-none");
        active = -1;
    }
    async function show() {
        const q = input.value.trim();
        const my = ++seq;
        if (!q) {
            const hist = readHist().map((k) => ({ type: "history", label: k, url: "/?kw=" + encodeURIComponent(k) }));
            if (hist.length) { render(hist, "Tìm kiếm gần đây"); return; }
        }
        try {
            const res = await fetch(wrap.dataset.suggestUrl + "?q=" + encodeURIComponent(q));
            const data = await res.json();
            if (my !== seq) return;
            render(data.items || [], q ? null : "Đang được tìm nhiều");
        } catch (_) { close(); }
    }
    input.addEventListener("focus", show);
    input.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(show, 200); });
    input.addEventListener("keydown", (e) => {
        const links = box.querySelectorAll(".suggest-item");
        if (e.key === "Escape") { close(); return; }
        if (box.classList.contains("d-none") || !links.length) return;
        if (e.key === "ArrowDown" || e.key === "ArrowUp") {
            e.preventDefault();
            active = (active + (e.key === "ArrowDown" ? 1 : -1) + links.length) % links.length;
            links.forEach((l, idx) => l.classList.toggle("active", idx === active));
        } else if (e.key === "Enter" && active >= 0) {
            e.preventDefault();
            links[active].click();
        }
    });
    document.addEventListener("click", (e) => { if (!wrap.contains(e.target)) close(); });
    form.addEventListener("submit", () => {
        const q = input.value.trim();
        if (q) writeHist([q].concat(readHist().filter((k) => k !== q)));
    });

    // ---------------- xu: nút nổi, thẻ thử thách trên trang chủ, cửa sổ chào mỗi ngày
    const auth = document.body.dataset.auth;
    const fmtN = (n) => new Intl.NumberFormat("vi-VN").format(Math.round(n || 0));
    const today = new Date().toISOString().slice(0, 10);
    async function coinSummary() {
        try {
            const cached = JSON.parse(sessionStorage.getItem("ms_coin_sum") || "null");
            if (cached && Date.now() - cached.t < 60000) return cached.d;
        } catch (_) {}
        try {
            const res = await fetch("/api/coins/summary", { headers: { Accept: "application/json" } });
            if (!res.ok) return null;
            const d = await res.json();
            try { sessionStorage.setItem("ms_coin_sum", JSON.stringify({ t: Date.now(), d })); } catch (_) {}
            return d;
        } catch (_) { return null; }
    }
    function el(tag, cls, text) {
        const e = document.createElement(tag);
        if (cls) e.className = cls;
        if (text !== undefined) e.textContent = text;
        return e;
    }
    const isHome = location.pathname === "/" && !location.search;

    if (auth === "user") {
        coinSummary().then((d) => {
            if (!d) return;
            const fab = document.getElementById("coinFab");
            if (fab) {
                document.getElementById("coinFabBalance").textContent = fmtN(d.balance);
                const dot = document.getElementById("coinFabDot");
                dot.textContent = d.claimable;
                fab.classList.toggle("has-claim", d.claimable > 0);
            }
            const dots = document.querySelectorAll("#gameDots .dot");
            if (dots.length && d.streak) {
                d.streak.cells.forEach((state, i) => {
                    if (!dots[i]) return;
                    dots[i].className = "dot is-" + state;
                    if (state === "confirmed") dots[i].innerHTML = '<i class="bi bi-check-lg"></i>';
                    else if (state === "pending") dots[i].innerHTML = '<i class="bi bi-hourglass-split"></i>';
                });
            }
            const cta = document.getElementById("gameCta");
            if (cta) {
                if (d.claimable > 0) { cta.textContent = `Nhận ${d.claimable} quà xu`; cta.href = "/account/coins#missions"; }
                else if (d.streak && d.streak.open) { cta.textContent = "Mua tiếp hôm nay để giữ nhịp"; }
                else { cta.textContent = "Mua từ " + fmtN(d.min_order) + " đ để bắt đầu"; }
            }
            // cửa sổ chào: 1 lần/ngày trên trang chủ
            const modalEl = document.getElementById("coinPromo");
            if (modalEl && isHome && window.bootstrap && localStorage.getItem("ms_coin_popup") !== today) {
                document.getElementById("cpTitle").textContent = d.claimable > 0 ? `Bạn có ${d.claimable} quà xu chờ nhận!` : "Thử thách 7 ngày";
                const body = document.getElementById("cpBody");
                body.innerHTML = "";
                body.appendChild(el("div", "text-center small mb-2", `Số dư: ${fmtN(d.balance)} xu`));
                if (d.streak) {
                    const row = el("div", "game-dots");
                    d.streak.cells.forEach((state, i) => row.appendChild(el("span", "dot is-" + state, String(i + 1))));
                    body.appendChild(row);
                    body.appendChild(el("div", "text-center small text-muted mb-3", `Đã có ${d.streak.confirmed} ngày đạt mức`));
                } else {
                    body.appendChild(el("div", "text-center small text-muted mb-3", `Mua đơn từ ${fmtN(d.min_order)} đ để bắt đầu chu kỳ 7 ngày.`));
                }
                const a = el("a", "btn-game", d.claimable > 0 ? "Nhận quà ngay" : "Xem nhiệm vụ");
                a.href = d.claimable > 0 ? "/account/coins#missions" : "/account/coins";
                body.appendChild(a);
                new bootstrap.Modal(modalEl).show();
                localStorage.setItem("ms_coin_popup", today);
            }
        });
    } else if (auth === "anon") {
        const modalEl = document.getElementById("coinPromo");
        if (modalEl && isHome && window.bootstrap && localStorage.getItem("ms_coin_popup") !== today) {
            document.getElementById("cpTitle").textContent = "Mua sắm tích xu mỗi ngày";
            const body = document.getElementById("cpBody");
            body.innerHTML = "";
            body.appendChild(el("p", "small text-center text-muted", "Mua từ 100.000 đ mỗi ngày (đơn giao thành công) để mở khóa xu thưởng 3 / 5 / 7 ngày. Đăng nhập để bắt đầu."));
            const a = el("a", "btn-game", "Đăng nhập / Đăng ký");
            a.href = "/login";
            body.appendChild(a);
            setTimeout(() => { new bootstrap.Modal(modalEl).show(); localStorage.setItem("ms_coin_popup", today); }, 1200);
        }
    }
});
