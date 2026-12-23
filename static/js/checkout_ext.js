// Giỏ hàng mở rộng: chọn địa chỉ đã lưu, voucher sàn/freeship, dùng xu, giảm giá combo (chỉ hiển thị ước tính;
// số tiền thực tế luôn do máy chủ tính lại khi đặt hàng).
(function () {
    const cfg = window.CART_EXTRAS || { coinBalance: 0, coinMaxPercent: 50, deals: [] };
    const fmt = (n) => new Intl.NumberFormat("vi-VN").format(Math.round(n)) + " đ";
    const csrf = (document.querySelector('meta[name="csrf-token"]') || {}).content || "";
    let voucher = null; // {code,type,percent,amount,max_discount,min_order}

    function triggerRecalc() {
        const ship = document.querySelector("[data-ship]");
        if (ship) ship.dispatchEvent(new Event("change"));
    }

    window.CartExtras = {
        bundleDiscount(checkboxes) {
            let total = 0;
            const bySeller = {};
            checkboxes.forEach((cb) => {
                if (!cb.checked) return;
                (bySeller[cb.dataset.seller] = bySeller[cb.dataset.seller] || []).push(cb);
            });
            Object.keys(bySeller).forEach((sid) => {
                const lines = bySeller[sid];
                const best = {};
                cfg.deals.filter((d) => String(d.seller_id) === sid).forEach((d) => {
                    const qty = lines.filter((cb) => d.product_ids.includes(parseInt(cb.dataset.product, 10)))
                        .reduce((a, cb) => a + parseInt(cb.dataset.qty || "1", 10), 0);
                    if (qty >= d.min_qty) d.product_ids.forEach((pid) => { best[pid] = Math.max(best[pid] || 0, d.percent); });
                });
                lines.forEach((cb) => {
                    const pct = best[parseInt(cb.dataset.product, 10)];
                    if (!pct) return;
                    const unit = parseFloat(cb.dataset.price || "0");
                    total += (unit - Math.round(unit * (100 - pct) / 100)) * parseInt(cb.dataset.qty || "1", 10);
                });
            });
            return total;
        },
        platform(goodsAfter, shipTotal) {
            let plat = 0, ship = 0, coin = 0;
            if (voucher && goodsAfter >= voucher.min_order) {
                if (voucher.type === "freeship") {
                    ship = Math.min(shipTotal, voucher.amount > 0 ? voucher.amount : shipTotal);
                } else {
                    let d = voucher.amount > 0 ? voucher.amount : goodsAfter * voucher.percent / 100;
                    if (voucher.max_discount != null) d = Math.min(d, voucher.max_discount);
                    plat = Math.min(Math.floor(d), goodsAfter);
                }
            }
            const useCoins = document.getElementById("useCoins");
            if (useCoins && useCoins.checked) {
                coin = Math.min(cfg.coinBalance, Math.floor((goodsAfter - plat) * cfg.coinMaxPercent / 100));
            }
            return { platform: plat, ship, coin };
        },
        render(bundle, ex) {
            const set = (row, key, val) => {
                const r = document.getElementById(row);
                const o = document.querySelector(`[data-x="${key}"]`);
                if (!r || !o) return;
                r.classList.toggle("d-none", !(val > 0));
                o.textContent = "- " + fmt(val);
            };
            set("rowBundle", "bundle", bundle);
            set("rowPlatform", "platform", ex.platform);
            set("rowShipDisc", "shipdisc", ex.ship);
            set("rowCoin", "coin", ex.coin);
        },
    };

    document.addEventListener("DOMContentLoaded", () => {
        // chọn địa chỉ đã lưu
        const picker = document.getElementById("addrPicker"), addr = document.getElementById("addressInput");
        if (picker && addr) {
            picker.addEventListener("change", () => {
                const opt = picker.options[picker.selectedIndex];
                addr.value = opt.dataset.full || "";
                if (!opt.dataset.full) addr.focus();
            });
        }
        const useCoins = document.getElementById("useCoins");
        if (useCoins) useCoins.addEventListener("change", triggerRecalc);

        // voucher sàn
        const input = document.getElementById("platformInput"), btn = document.getElementById("platformApplyBtn");
        const hidden = document.getElementById("platformCodeHidden"), fb = document.getElementById("platformFeedback");
        if (!input || !btn) return;
        const say = (msg, ok) => {
            fb.textContent = msg;
            fb.className = "small mt-1 " + (ok ? "text-success" : "text-danger");
        };
        async function apply(code) {
            code = (code || "").trim().toUpperCase();
            input.value = code;
            if (!code) { voucher = null; hidden.value = ""; fb.className = "d-none"; triggerRecalc(); return; }
            try {
                const res = await fetch("/api/platform-voucher/preview", {
                    method: "POST",
                    headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
                    body: JSON.stringify({ code }),
                });
                const data = await res.json();
                if (!data.ok) throw new Error(data.message || "Voucher không hợp lệ.");
                voucher = data;
                hidden.value = data.code;
                say(`Đã áp dụng: ${data.title}` + (data.min_order > 0 ? ` (đơn từ ${fmt(data.min_order)})` : ""), true);
            } catch (e) {
                voucher = null;
                hidden.value = "";
                say(e.message, false);
            }
            triggerRecalc();
        }
        btn.addEventListener("click", () => apply(input.value));
        input.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); apply(input.value); } });
        document.querySelectorAll(".platform-chip").forEach((c) => c.addEventListener("click", () => apply(c.dataset.code)));
    });
})();
