// Chat khách hàng <-> shop: polling đơn giản (không cần WebSocket).
document.addEventListener("DOMContentLoaded", () => {
    const shell = document.getElementById("chatShell");
    if (!shell) return;

    const csrf = (document.querySelector('meta[name="csrf-token"]') || {}).content || "";
    const $ = (id) => document.getElementById(id);
    const listEl = $("chatList"), msgsEl = $("chatMessages"), titleEl = $("chatTitle");
    const linkEl = $("chatShopLink"), form = $("chatForm"), input = $("chatInput"), sendBtn = $("chatSend");
    const urlFor = (tpl, id) => tpl.replace("__ID__", id);

    let activeId = parseInt(shell.dataset.active, 10) || null;
    let prefill = shell.dataset.prefill || "";
    let lastId = 0, pollTimer = null, seen = new Set(), busy = false;

    const fileInput = $("chatFile"), attachBtn = $("chatAttach"), quickEl = $("chatQuick");
    let myRole = null, quickLoaded = false;

    function setComposer(enabled) {
        input.disabled = !enabled;
        sendBtn.disabled = !enabled;
        attachBtn.disabled = !enabled;
    }

    async function loadQuick() {
        if (quickLoaded || myRole !== "seller") return;
        quickLoaded = true;
        try {
            const data = await api("/api/chat/quick_replies");
            quickEl.innerHTML = "";
            data.replies.forEach((text) => {
                const b = document.createElement("button");
                b.type = "button";
                b.textContent = text.length > 40 ? text.slice(0, 40) + "…" : text;
                b.title = text;
                b.addEventListener("click", () => { input.value = text; autoGrow(); input.focus(); });
                quickEl.appendChild(b);
            });
            quickEl.classList.toggle("d-none", !data.replies.length);
        } catch (_) { /* không có tin nhắn nhanh */ }
    }

    function nearBottom() {
        return msgsEl.scrollHeight - msgsEl.scrollTop - msgsEl.clientHeight < 80;
    }

    function addMessages(items) {
        let added = false;
        const stick = nearBottom();
        for (const m of items) {
            if (seen.has(m.id)) continue;
            seen.add(m.id);
            lastId = Math.max(lastId, m.id);
            const row = document.createElement("div");
            row.className = "chat-row " + (m.mine ? "mine" : "theirs");
            const bubble = document.createElement("div");
            bubble.className = "chat-bubble";
            if (m.image) {
                const img = document.createElement("img");
                img.className = "chat-img";
                img.src = m.image;
                img.alt = "Ảnh";
                img.loading = "lazy";
                img.addEventListener("click", () => window.open(m.image, "_blank"));
                bubble.appendChild(img);
            }
            if (m.body) bubble.appendChild(document.createTextNode(m.body)); // textNode: chống XSS
            const time = document.createElement("div");
            time.className = "chat-time";
            time.textContent = m.time;
            bubble.appendChild(time);
            row.appendChild(bubble);
            msgsEl.appendChild(row);
            added = true;
        }
        if (added && (stick || items.some((m) => m.mine))) msgsEl.scrollTop = msgsEl.scrollHeight;
        return added;
    }

    function showEmptyHint() {
        if (!msgsEl.querySelector(".chat-row") && !msgsEl.querySelector(".chat-hint")) {
            const d = document.createElement("div");
            d.className = "chat-placeholder chat-hint text-muted small";
            d.textContent = "Chưa có tin nhắn nào. Hãy gửi lời chào đầu tiên!";
            msgsEl.appendChild(d);
        }
    }

    async function api(url, opts) {
        const res = await fetch(url, opts);
        let data = {};
        try { data = await res.json(); } catch (_) {}
        if (!res.ok || !data.ok) throw new Error(data.error || "Có lỗi xảy ra, vui lòng thử lại.");
        return data;
    }

    async function loadList() {
        try {
            const data = await api(shell.dataset.listUrl);
            renderList(data.conversations);
            const badge = $("chatBadge");
            if (badge) {
                badge.textContent = data.total_unread;
                badge.classList.toggle("d-none", !data.total_unread);
            }
            return data.conversations;
        } catch (e) {
            listEl.innerHTML = "";
            const d = document.createElement("div");
            d.className = "p-3 small text-danger";
            d.textContent = e.message;
            listEl.appendChild(d);
            return [];
        }
    }

    function renderList(items) {
        listEl.innerHTML = "";
        if (!items.length) {
            const d = document.createElement("div");
            d.className = "chat-empty small text-muted p-3";
            d.textContent = "Chưa có cuộc trò chuyện nào.";
            listEl.appendChild(d);
            return;
        }
        for (const c of items) {
            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = "chat-item" + (c.id === activeId ? " active" : "");
            const av = document.createElement("span");
            av.className = "chat-av";
            av.textContent = (c.title || "?").trim().charAt(0).toUpperCase();
            const body = document.createElement("span");
            body.className = "chat-item-body";
            const top = document.createElement("span");
            top.className = "chat-item-top";
            const t = document.createElement("strong");
            t.className = "text-truncate";
            t.textContent = c.title;
            const tm = document.createElement("small");
            tm.className = "text-muted flex-shrink-0";
            tm.textContent = c.time;
            top.append(t, tm);
            const pv = document.createElement("span");
            pv.className = "chat-item-preview text-truncate";
            pv.textContent = c.preview;
            const sub = document.createElement("small");
            sub.className = "text-muted";
            sub.textContent = c.subtitle;
            body.append(top, pv, sub);
            btn.append(av, body);
            if (c.unread > 0 && c.id !== activeId) {
                const u = document.createElement("span");
                u.className = "badge bg-danger rounded-pill align-self-center";
                u.textContent = c.unread;
                btn.appendChild(u);
            }
            btn.addEventListener("click", () => openConversation(c.id));
            listEl.appendChild(btn);
        }
    }

    async function poll() {
        if (!activeId || document.hidden || busy) return;
        busy = true;
        try {
            const data = await api(urlFor(shell.dataset.messagesUrl, activeId) + "?after=" + lastId);
            if (addMessages(data.messages)) loadList();
        } catch (_) { /* bỏ qua lỗi mạng tạm thời */ }
        busy = false;
    }

    async function openConversation(id) {
        activeId = id;
        lastId = 0;
        seen = new Set();
        clearInterval(pollTimer);
        msgsEl.innerHTML = "";
        shell.classList.add("has-thread");
        history.replaceState(null, "", "?c=" + id);
        try {
            const data = await api(urlFor(shell.dataset.messagesUrl, id) + "?after=0");
            titleEl.textContent = data.peer.title;
            myRole = data.role;
            quickEl.classList.toggle("d-none", data.role !== "seller" || !quickEl.children.length);
            loadQuick();
            if (data.peer.shop_url) { linkEl.href = data.peer.shop_url; linkEl.classList.remove("d-none"); }
            else linkEl.classList.add("d-none");
            addMessages(data.messages);
            msgsEl.scrollTop = msgsEl.scrollHeight;
            showEmptyHint();
            setComposer(true);
            if (prefill && !data.messages.length) { input.value = prefill; autoGrow(); }
            prefill = "";
            if (!isMobile()) input.focus();
            pollTimer = setInterval(poll, 3000);
        } catch (e) {
            setComposer(false);
            titleEl.textContent = "Không mở được cuộc trò chuyện";
            const d = document.createElement("div");
            d.className = "chat-placeholder text-danger small";
            d.textContent = e.message;
            msgsEl.appendChild(d);
        }
        loadList();
    }

    function isMobile() { return window.matchMedia("(max-width: 767.98px)").matches; }

    function autoGrow() {
        input.style.height = "auto";
        input.style.height = Math.min(input.scrollHeight, 120) + "px";
    }

    async function send(file) {
        const body = input.value.trim();
        if ((!body && !file) || !activeId) return;
        setComposer(false);
        try {
            const opts = { method: "POST", headers: { "X-CSRFToken": csrf } };
            if (file) {
                const fd = new FormData();
                fd.append("body", body);
                fd.append("image", file);
                opts.body = fd;
            } else {
                opts.headers["Content-Type"] = "application/json";
                opts.body = JSON.stringify({ body });
            }
            const data = await api(urlFor(shell.dataset.sendUrl, activeId), opts);
            const hint = msgsEl.querySelector(".chat-hint");
            if (hint) hint.remove();
            addMessages([data.message]);
            input.value = "";
            autoGrow();
            loadList();
        } catch (e) {
            alert(e.message);
        }
        setComposer(true);
        input.focus();
    }

    form.addEventListener("submit", (e) => { e.preventDefault(); send(); });
    attachBtn.addEventListener("click", () => fileInput.click());
    fileInput.addEventListener("change", () => {
        const f = fileInput.files[0];
        fileInput.value = "";
        if (f) send(f);
    });
    input.addEventListener("input", autoGrow);
    input.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(); }
    });
    $("chatBack").addEventListener("click", () => {
        shell.classList.remove("has-thread");
        clearInterval(pollTimer);
        activeId = null;
        history.replaceState(null, "", location.pathname);
        loadList();
    });

    setComposer(false);
    loadList().then((items) => {
        if (activeId) openConversation(activeId);
        else if (items.length && !isMobile()) openConversation(items[0].id);
    });
    setInterval(() => { if (!document.hidden) loadList(); }, 10000);
});
