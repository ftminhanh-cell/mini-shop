// Nút sao chép nội dung chuyển khoản
document.querySelectorAll("[data-copy]").forEach((btn) => {
    btn.addEventListener("click", () => {
        navigator.clipboard?.writeText(btn.dataset.copy).then(() => { btn.textContent = "Đã chép"; });
    });
});

// Admin: cứ 15 giây kiểm tra xem có người mua vừa báo chuyển tiền không
(() => {
    const link = document.getElementById("claimLink");
    if (!link) return;
    let known = new Set(link.dataset.keys.split("|").filter(Boolean));

    function popup(claim) {
        const box = document.createElement("a");
        box.href = link.getAttribute("href");
        box.className = "alert alert-warning shadow position-fixed end-0 bottom-0 m-3 text-decoration-none";
        box.style.zIndex = 2000;
        box.textContent = `${claim.name} báo đã chuyển ${claim.due} (${claim.code}). Bấm để kiểm tra.`;
        box.addEventListener("click", () => setTimeout(() => location.reload(), 50));
        document.body.appendChild(box);
    }

    setInterval(async () => {
        try {
            const res = await fetch(link.dataset.url);
            if (!res.ok) return;
            const { claims } = await res.json();
            document.getElementById("claimCount").textContent = claims.length;
            link.classList.toggle("d-none", claims.length === 0);
            claims.filter((c) => !known.has(c.key)).forEach(popup);
            known = new Set(claims.map((c) => c.key));
        } catch (e) { /* mất mạng tạm thời: thử lại lần sau */ }
    }, 15000);
})();
