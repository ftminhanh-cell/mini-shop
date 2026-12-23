document.addEventListener("DOMContentLoaded", () => {
    const csrfMeta = document.querySelector('meta[name="csrf-token"]');
    const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : "";

    // Tự động gắn _csrf vào tất cả form POST
    document.querySelectorAll("form").forEach((form) => {
        if ((form.method || "").toUpperCase() === "POST" && csrfToken) {
            if (!form.querySelector('input[name="_csrf"]')) {
                const inp = document.createElement("input");
                inp.type = "hidden";
                inp.name = "_csrf";
                inp.value = csrfToken;
                form.appendChild(inp);
            }
        }
        const confirmMsg = form.getAttribute("data-confirm");
        if (confirmMsg) {
            form.addEventListener("submit", (e) => {
                if (!window.confirm(confirmMsg)) e.preventDefault();
            });
        }
    });

    // Auto dismiss alerts
    document.querySelectorAll("[data-autodismiss]").forEach((el) => {
        const ms = parseInt(el.getAttribute("data-autodismiss"), 10) || 3500;
        setTimeout(() => {
            if (window.bootstrap && bootstrap.Alert) {
                bootstrap.Alert.getOrCreateInstance(el).close();
            } else {
                el.remove();
            }
        }, ms);
    });

    // Auto submit selects & inputs
    document.querySelectorAll("[data-autosubmit]").forEach((el) => {
        el.addEventListener("change", () => el.form && el.form.submit());
    });
    document.querySelectorAll("[data-autosubmit-input]").forEach((el) => {
        el.addEventListener("change", () => el.form && el.form.submit());
    });

    // Quantity stepper buttons (- / +)
    document.querySelectorAll("[data-qty-step]").forEach((btn) => {
        btn.addEventListener("click", () => {
            const group = btn.closest(".input-group") || btn.parentElement;
            const inp = group ? group.querySelector('input[type="number"]') : null;
            if (!inp || inp.disabled) return;
            const step = parseInt(btn.dataset.qtyStep || "1", 10);
            const min = inp.min !== "" ? parseInt(inp.min, 10) : 1;
            const max = inp.max !== "" ? parseInt(inp.max, 10) : 999999;
            const cur = parseInt(inp.value || String(min), 10) || min;
            const next = Math.min(max, Math.max(min, cur + step));
            if (next !== cur) {
                inp.value = next;
                inp.dispatchEvent(new Event("input", { bubbles: true }));
                if (btn.hasAttribute("data-qty-autosubmit") && inp.form) {
                    inp.form.submit();
                }
            }
        });
    });

    // Toggle password visibility
    document.querySelectorAll("[data-toggle-password]").forEach((btn) => {
        btn.addEventListener("click", () => {
            const inp = btn.parentElement.querySelector("input");
            if (!inp) return;
            inp.type = inp.type === "password" ? "text" : "password";
        });
    });

    // Variant selector on product_detail
    const variantBtns = document.querySelectorAll(".variant-btn");
    const qtyInput = document.getElementById("pdQtyInput");
    if (variantBtns.length) {
        variantBtns.forEach((btn) => {
            btn.addEventListener("click", () => {
                variantBtns.forEach((b) => {
                    b.classList.remove("btn-primary");
                    b.classList.add("btn-outline-secondary");
                });
                btn.classList.remove("btn-outline-secondary");
                btn.classList.add("btn-primary");
                const vid = btn.dataset.variId;
                const stock = parseInt(btn.dataset.stock || "0", 10);
                document.querySelectorAll(".sync-vari-id").forEach((i) => (i.value = vid));
                const priceEl = document.getElementById("pdPrice");
                const origEl = document.getElementById("pdOrigPrice");
                const stockEl = document.getElementById("pdStock");
                const skuEl = document.getElementById("pdSku");
                if (priceEl) priceEl.textContent = btn.dataset.price;
                if (origEl) {
                    if (btn.dataset.orig) {
                        origEl.textContent = btn.dataset.orig;
                        origEl.classList.remove("d-none");
                    } else {
                        origEl.classList.add("d-none");
                    }
                }
                if (stockEl) stockEl.textContent = stock;
                if (skuEl) skuEl.textContent = btn.dataset.sku;
                if (qtyInput) {
                    qtyInput.max = Math.max(stock, 1);
                    if (parseInt(qtyInput.value, 10) > stock) qtyInput.value = Math.max(stock, 1);
                    document.querySelectorAll(".sync-qty").forEach((i) => (i.value = qtyInput.value));
                }
            });
        });
    }
    if (qtyInput) {
        qtyInput.addEventListener("input", () => {
            document.querySelectorAll(".sync-qty").forEach((i) => (i.value = qtyInput.value || 1));
        });
    }

    // Cart selection, voucher preview & calculator
    const cartWrap = document.querySelector("[data-cart-form]");
    if (cartWrap) {
        const rankRate = parseFloat(cartWrap.dataset.rankRate || "0");
        const shipSel = cartWrap.querySelector("[data-ship]");
        const selectAllCb = document.getElementById("selectAllCart");
        const shopCbs = Array.from(cartWrap.querySelectorAll("[data-shop-select]"));
        const itemCbs = Array.from(cartWrap.querySelectorAll("[data-cart-select]"));
        const enabledItemCbs = itemCbs.filter((cb) => !cb.disabled);
        const checkoutBtn = document.getElementById("checkoutBtn");
        const promoInput = document.getElementById("cartPromoInput");
        const applyVoucherBtn = document.getElementById("applyVoucherBtn");
        const voucherFeedback = document.getElementById("voucherFeedback");
        const promoRow = document.getElementById("cartPromoRow");
        const fmt = (n) => Math.round(n).toLocaleString("vi-VN") + " đ";

        let promoDiscount = 0;
        let appliedPromoCode = "";

        const setOut = (k, v) => {
            const el = cartWrap.querySelector(`[data-out="${k}"]`);
            if (el) el.textContent = v;
        };

        const syncCheckboxes = () => {
            shopCbs.forEach((scb) => {
                const sid = scb.dataset.shopSelect;
                const shopItems = enabledItemCbs.filter((cb) => cb.dataset.seller === sid);
                if (!shopItems.length) {
                    scb.checked = false;
                    scb.indeterminate = false;
                    scb.disabled = true;
                    return;
                }
                const checkedCnt = shopItems.filter((cb) => cb.checked).length;
                scb.checked = checkedCnt === shopItems.length;
                scb.indeterminate = checkedCnt > 0 && checkedCnt < shopItems.length;
            });

            if (selectAllCb) {
                if (!enabledItemCbs.length) {
                    selectAllCb.checked = false;
                    selectAllCb.indeterminate = false;
                    selectAllCb.disabled = true;
                } else {
                    const totalChecked = enabledItemCbs.filter((cb) => cb.checked).length;
                    selectAllCb.checked = totalChecked === enabledItemCbs.length;
                    selectAllCb.indeterminate = totalChecked > 0 && totalChecked < enabledItemCbs.length;
                }
            }
        };

        const recalc = () => {
            syncCheckboxes();
            let count = 0;
            let checkedLines = 0;
            let sub = 0;
            const sellers = new Set();
            enabledItemCbs.forEach((cb) => {
                if (cb.checked) {
                    const price = parseFloat(cb.dataset.price || "0");
                    const qty = parseInt(cb.dataset.qty || "1", 10);
                    count += qty;
                    checkedLines += 1;
                    sub += price * qty;
                    sellers.add(cb.dataset.seller);
                }
            });

            if (checkoutBtn) {
                checkoutBtn.disabled = checkedLines === 0;
            }

            const bundleDisc = window.CartExtras ? window.CartExtras.bundleDiscount(enabledItemCbs) : 0;
            const effectivePromo = Math.min(promoDiscount, Math.max(0, sub - bundleDisc));
            if (promoRow) {
                if (effectivePromo > 0) {
                    promoRow.classList.remove("d-none");
                } else {
                    promoRow.classList.add("d-none");
                }
            }

            const shipOpt = shipSel ? shipSel.options[shipSel.selectedIndex] : null;
            const shipPerShop = shipOpt ? parseFloat(shipOpt.dataset.cost || "0") : 0;
            const afterPromo = Math.max(0, sub - bundleDisc - effectivePromo);
            const rankDisc = Math.round((afterPromo * rankRate) / 100);
            const shipTotal = sellers.size * shipPerShop;
            const goodsAfter = Math.max(0, afterPromo - rankDisc);
            const ex = window.CartExtras ? window.CartExtras.platform(goodsAfter, shipTotal)
                                         : { platform: 0, ship: 0, coin: 0 };
            const total = Math.max(0, goodsAfter - ex.platform - ex.coin) + Math.max(0, shipTotal - ex.ship);
            if (window.CartExtras) window.CartExtras.render(bundleDisc, ex);

            setOut("cart-items-checked", checkedLines);
            setOut("cart-count", count);
            setOut("cart-sub", fmt(sub));
            setOut("cart-promo", "- " + fmt(effectivePromo));
            setOut("cart-rank", "- " + fmt(rankDisc));
            setOut("cart-shops", sellers.size);
            setOut("cart-ship", fmt(shipTotal));
            setOut("cart-total", fmt(total));
        };

        const previewVoucher = async () => {
            if (!promoInput) return;
            const code = promoInput.value.trim().toUpperCase();
            promoInput.value = code;
            if (!code) {
                promoDiscount = 0;
                appliedPromoCode = "";
                if (voucherFeedback) {
                    voucherFeedback.textContent = "";
                    voucherFeedback.classList.add("d-none");
                }
                recalc();
                return;
            }

            const selectedIds = enabledItemCbs.filter((cb) => cb.checked).map((cb) => parseInt(cb.value, 10));
            if (applyVoucherBtn) applyVoucherBtn.disabled = true;
            try {
                const res = await fetch("/api/voucher/preview", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        "X-CSRFToken": csrfToken,
                    },
                    body: JSON.stringify({ promo_code: code, selected: selectedIds }),
                });
                const data = await res.json();
                promoDiscount = data.ok ? parseFloat(data.discount || "0") : 0;
                appliedPromoCode = data.ok ? code : "";
                if (voucherFeedback) {
                    voucherFeedback.textContent = data.message || "";
                    voucherFeedback.classList.remove("d-none", "text-success", "text-danger");
                    voucherFeedback.classList.add(data.ok ? "text-success" : "text-danger");
                }
            } catch (_err) {
                promoDiscount = 0;
                appliedPromoCode = "";
                if (voucherFeedback) {
                    voucherFeedback.textContent = "Không thể kiểm tra mã giảm giá lúc này.";
                    voucherFeedback.classList.remove("d-none", "text-success");
                    voucherFeedback.classList.add("text-danger");
                }
            } finally {
                if (applyVoucherBtn) applyVoucherBtn.disabled = false;
                recalc();
            }
        };

        if (selectAllCb) {
            selectAllCb.addEventListener("change", () => {
                const checked = selectAllCb.checked;
                enabledItemCbs.forEach((cb) => (cb.checked = checked));
                if (appliedPromoCode) previewVoucher();
                else recalc();
            });
        }

        shopCbs.forEach((scb) => {
            scb.addEventListener("change", () => {
                const sid = scb.dataset.shopSelect;
                const checked = scb.checked;
                enabledItemCbs.forEach((cb) => {
                    if (cb.dataset.seller === sid) cb.checked = checked;
                });
                if (appliedPromoCode) previewVoucher();
                else recalc();
            });
        });

        enabledItemCbs.forEach((cb) => {
            cb.addEventListener("change", () => {
                if (appliedPromoCode) previewVoucher();
                else recalc();
            });
        });

        if (shipSel) shipSel.addEventListener("change", recalc);
        if (applyVoucherBtn) applyVoucherBtn.addEventListener("click", previewVoucher);
        if (promoInput) {
            promoInput.addEventListener("keydown", (e) => {
                if (e.key === "Enter") {
                    e.preventDefault();
                    previewVoucher();
                }
            });
            promoInput.addEventListener("input", () => {
                if (appliedPromoCode && promoInput.value.trim().toUpperCase() !== appliedPromoCode) {
                    promoDiscount = 0;
                    appliedPromoCode = "";
                    if (voucherFeedback) voucherFeedback.classList.add("d-none");
                    recalc();
                }
            });
        }

        recalc();
    }

    // Huy hiệu tin nhắn chưa đọc trên thanh điều hướng
    const chatBadge = document.getElementById("chatBadge");
    if (chatBadge) {
        const refreshChatBadge = async () => {
            if (document.hidden) return;
            try {
                const res = await fetch("/api/chat/unread", { headers: { Accept: "application/json" } });
                if (!res.ok) return;
                const data = await res.json();
                chatBadge.textContent = data.unread;
                chatBadge.classList.toggle("d-none", !data.unread);
            } catch (_) { /* bỏ qua */ }
        };
        setInterval(refreshChatBadge, 20000);
    }
});
