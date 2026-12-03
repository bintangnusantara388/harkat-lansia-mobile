(() => {
  let ordersData = [];
  let catalogData = [];
  let checksData = [];
  let logsData = [];
  let pendingConfirmFn = null;
  let toastTimer = null;

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function money(n) {
    return new Intl.NumberFormat("id-ID", {
      style: "currency",
      currency: "IDR",
      maximumFractionDigits: 0,
    }).format(n || 0);
  }

  function notify(msg) {
    const el = document.getElementById("toast");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 2600);
  }

  function statusClass(status) {
    if (status === "Diproses") return "statusPill proses";
    if (status === "Dalam perjalanan") return "statusPill jalan";
    if (status === "Selesai") return "statusPill selesai";
    if (status === "Dibatalkan") return "statusPill batal";
    return "statusPill";
  }

  function formatWaUrl(order) {
    let digits = String(order.phone || "").replace(/\D/g, "");
    if (digits.startsWith("0")) digits = "62" + digits.slice(1);
    const items = (order.items || []).map((i) => `- ${i.name} x${i.qty}`).join("\n");
    const msg = [
      `Halo ${order.name},`,
      `Terkait pesanan HARKAT LANSIA Anda (${order.code}):`,
      items,
      `Total: ${order.total ? money(order.total) : "Gratis"}`,
      `Status saat ini: ${order.status}.`,
      "Terima kasih.",
    ].join("\n");
    return `https://wa.me/${digits}?text=${encodeURIComponent(msg)}`;
  }

  /* Confirm Modal */
  function askConfirm(title, message, onConfirm) {
    pendingConfirmFn = onConfirm;
    document.getElementById("confirmTitle").textContent = title;
    document.getElementById("confirmMessage").textContent = message;
    document.getElementById("confirmModal").classList.add("open");
  }

  function closeConfirm() {
    pendingConfirmFn = null;
    document.getElementById("confirmModal").classList.remove("open");
  }

  async function executeConfirm() {
    const fn = pendingConfirmFn;
    closeConfirm();
    if (typeof fn === "function") await fn();
  }

  /* Login & Logout */
  async function handleLogin(event) {
    event.preventDefault();
    const pwd = document.getElementById("adminPwd").value;
    const errEl = document.getElementById("loginErr");
    errEl.textContent = "";

    try {
      const res = await fetch("/api/admin/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ password: pwd }),
      });
      const data = await res.json();
      if (!res.ok) {
        errEl.textContent = data.error || "Login gagal.";
        return;
      }
      window.location.reload();
    } catch {
      errEl.textContent = "Tidak dapat terhubung ke server.";
    }
  }

  async function logout() {
    await fetch("/api/admin/logout", { method: "POST" });
    window.location.reload();
  }

  function togglePwd() {
    const input = document.getElementById("adminPwd");
    const btn = document.getElementById("togglePwdBtn");
    const hidden = input.type === "password";
    input.type = hidden ? "text" : "password";
    btn.textContent = hidden ? "Sembunyikan" : "Lihat";
  }

  /* Tabs */
  function switchTab(tabName) {
    document.querySelectorAll(".tabBtn").forEach((b) => {
      b.classList.toggle("active", b.dataset.tab === tabName);
    });
    document.querySelectorAll(".panel").forEach((p) => {
      p.classList.toggle("active", p.id === `panel-${tabName}`);
    });
    if (tabName === "logs") loadLogs();
    if (tabName === "worry") loadWorryChecks();
  }

  function jumpStatusFilter(status) {
    switchTab("orders");
    document.getElementById("orderStatusFilter").value = status;
    loadOrders();
  }

  /* Summary */
  async function loadSummary() {
    const res = await fetch("/api/admin/summary");
    if (res.status === 401) {
      window.location.reload();
      return;
    }
    const s = await res.json();
    document.getElementById("kpiOrders").textContent = s.total_orders;
    document.getElementById("kpiOrdersSub").textContent = `${s.active_orders} aktif • ${s.completed_orders} selesai`;
    document.getElementById("kpiRevenue").textContent = money(s.total_revenue);
    document.getElementById("kpiCatalog").textContent = `${s.active_catalog} / ${s.total_catalog}`;
    const kpiWorry = document.getElementById("kpiWorry");
    if (kpiWorry) {
      kpiWorry.textContent = s.worry_count ?? 0;
      document.getElementById("kpiWorrySub").textContent = `${s.worry_alerts ?? 0} laporan perlu perhatian/tindakan`;
    }

    document.getElementById("tabOrdersCount").textContent = s.total_orders;
    const tabWorry = document.getElementById("tabWorryCount");
    if (tabWorry) tabWorry.textContent = s.worry_count ?? 0;
    document.getElementById("tabCatalogCount").textContent = s.total_catalog;
    document.getElementById("tabChecksCount").textContent = s.today_checks_total;
    document.getElementById("tabLogsCount").textContent = s.logs_count ?? 0;

    const strip = document.getElementById("statusStrip");
    if (strip && s.status_counts) {
      strip.innerHTML = Object.entries(s.status_counts)
        .map(
          ([st, cnt]) =>
            `<button type="button" class="statusChipBtn" onclick="AdminApp.jumpStatusFilter('${esc(st)}')"><span>${esc(st)}</span><strong>${cnt}</strong></button>`
        )
        .join("");
    }

    const vercelBar = document.getElementById("vercelNotice");
    if (vercelBar) {
      vercelBar.hidden = !s.is_vercel;
    }
  }

  /* Orders */
  async function loadOrders() {
    const status = document.getElementById("orderStatusFilter").value;
    const q = document.getElementById("orderSearch").value.trim();
    const params = new URLSearchParams();
    if (status) params.set("status", status);
    if (q) params.set("q", q);

    const res = await fetch(`/api/admin/orders?${params.toString()}`);
    if (!res.ok) return;
    ordersData = await res.json();
    renderOrders();
  }

  function renderOrders() {
    const list = document.getElementById("adminOrderList");
    if (!ordersData.length) {
      list.innerHTML = `
        <div class="emptyBox">
          <p style="margin:0 0 10px">Belum ada pesanan yang sesuai filter.</p>
          <button type="button" class="btnSecondary" onclick="AdminApp.seedDemoOrders()">✨ Muat 3 Contoh Pesanan Demo</button>
        </div>`;
      return;
    }

    const statuses = window.ADMIN_STATUSES || [];
    list.innerHTML = ordersData
      .map((o) => {
        const itemsHtml = (o.items || [])
          .map((i) => `<div>• ${esc(i.name)} × ${i.qty} (${i.subtotal ? money(i.subtotal) : "Gratis"})</div>`)
          .join("");
        const opts = statuses
          .map((st) => `<option value="${esc(st)}" ${st === o.status ? "selected" : ""}>${esc(st)}</option>`)
          .join("");

        return `
          <article class="orderCard">
            <div class="orderTop">
              <div>
                <strong>${esc(o.code)}</strong>
                <span style="color:var(--muted);font-size:0.84rem;margin-left:8px">${esc(o.created)} • Mode ${esc(o.role)}</span>
              </div>
              <span class="${statusClass(o.status)}">${esc(o.status)}</span>
            </div>
            <div class="orderGrid">
              <div>
                <div><strong>${esc(o.name)}</strong> (${esc(o.phone)})</div>
                <div>📍 ${esc(o.address)}${o.area ? ` • ${esc(o.area)}` : ""}</div>
                ${o.notes ? `<div>📝 Catatan: ${esc(o.notes)}</div>` : ""}
              </div>
              <div class="orderItemsBox">${itemsHtml}</div>
            </div>
            <div class="orderControls">
              <strong>${o.total ? money(o.total) : "Gratis"}</strong>
              <div class="controlGroup">
                <a class="waBtn" href="${formatWaUrl(o)}" target="_blank" rel="noopener noreferrer">💬 WhatsApp</a>
                <select class="filterSelect" aria-label="Ubah status ${esc(o.code)}" onchange="AdminApp.changeOrderStatus('${esc(o.code)}', this.value)">
                  ${opts}
                </select>
                <button type="button" class="btnDanger mini" onclick="AdminApp.deleteOrder('${esc(o.code)}')">Hapus</button>
              </div>
            </div>
          </article>`;
      })
      .join("");
  }

  async function seedDemoOrders() {
    const res = await fetch("/api/admin/seed-demo", { method: "POST" });
    if (!res.ok) {
      notify("Gagal memuat data demo.");
      return;
    }
    const data = await res.json();
    notify(data.inserted ? `${data.inserted} contoh pesanan demo ditambahkan` : "Data demo sudah tersedia");
    await Promise.all([loadOrders(), loadSummary(), loadLogs()]);
  }

  async function changeOrderStatus(code, status) {
    const res = await fetch(`/api/admin/orders/${encodeURIComponent(code)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    });
    if (!res.ok) {
      notify("Gagal mengubah status pesanan.");
      return;
    }
    notify(`Status ${code} diubah ke ${status}`);
    await Promise.all([loadOrders(), loadSummary(), loadLogs()]);
  }

  function deleteOrder(code) {
    askConfirm(
      "Hapus Pesanan?",
      `Pesanan ${code} akan dihapus permanen dari database.`,
      async () => {
        const res = await fetch(`/api/admin/orders/${encodeURIComponent(code)}`, {
          method: "DELETE",
        });
        if (!res.ok) {
          notify("Gagal menghapus pesanan.");
          return;
        }
        notify(`Pesanan ${code} dihapus`);
        await Promise.all([loadOrders(), loadSummary(), loadLogs()]);
      }
    );
  }

  /* Catalog CRUD */
  async function loadCatalog() {
    const res = await fetch("/api/admin/catalog");
    if (!res.ok) return;
    catalogData = await res.json();
    renderCatalog();
  }

  function renderCatalog() {
    const q = document.getElementById("catalogSearch").value.trim().toLowerCase();
    const list = catalogData.filter((item) => {
      if (!q) return true;
      return `${item.name} ${item.group} ${item.pillar} ${item.desc}`.toLowerCase().includes(q);
    });

    const grid = document.getElementById("adminCatalogGrid");
    if (!list.length) {
      grid.innerHTML = `<div class="emptyBox" style="grid-column:1/-1">Tidak ada layanan yang cocok.</div>`;
      return;
    }

    grid.innerHTML = list
      .map(
        (item) => `
          <article class="catCard ${item.active ? "" : "inactive"}">
            <div class="catHead">
              <div class="catIcon">${esc(item.icon)}</div>
              <div>
                <small>${esc(item.group)} • ${esc(item.pillar)} ${item.active ? "" : "• NONAKTIF"}</small>
                <b>${esc(item.name)}</b>
                <p>${esc(item.desc)}</p>
              </div>
            </div>
            <div class="catFoot">
              <div>
                <strong style="color:var(--teal)">${item.price ? money(item.price) : "Gratis"}</strong>
                <small style="color:var(--muted)">/ ${esc(item.unit)}</small>
              </div>
              <div class="catActions">
                <button type="button" class="btnSecondary mini" onclick="AdminApp.toggleCatalog(${item.id})">${item.active ? "Nonaktifkan" : "Aktifkan"}</button>
                <button type="button" class="btnSecondary mini" onclick="AdminApp.openCatalogModal(${item.id})">Edit</button>
                <button type="button" class="btnDanger mini" onclick="AdminApp.deleteCatalog(${item.id}, '${esc(item.name)}')">Hapus</button>
              </div>
            </div>
          </article>`
      )
      .join("");
  }

  async function toggleCatalog(id) {
    const res = await fetch(`/api/admin/catalog/${id}/toggle`, { method: "PATCH" });
    if (!res.ok) {
      notify("Gagal mengubah status layanan.");
      return;
    }
    const item = await res.json();
    notify(`${item.name}: ${item.active ? "Aktif" : "Nonaktif"}`);
    await Promise.all([loadCatalog(), loadSummary(), loadLogs()]);
  }

  function openCatalogModal(id) {
    const form = document.getElementById("catalogForm");
    form.reset();
    document.getElementById("catId").value = "";
    document.getElementById("catActive").checked = true;

    if (id) {
      const item = catalogData.find((x) => x.id === id);
      if (!item) return;
      document.getElementById("catalogModalTitle").textContent = "Edit Layanan Katalog";
      document.getElementById("catId").value = item.id;
      document.getElementById("catName").value = item.name;
      document.getElementById("catGroup").value = item.group;
      document.getElementById("catPillar").value = item.pillar;
      document.getElementById("catPrice").value = item.price;
      document.getElementById("catUnit").value = item.unit;
      document.getElementById("catIcon").value = item.icon;
      document.getElementById("catBadge").value = item.badge || "";
      document.getElementById("catEta").value = item.eta || "";
      document.getElementById("catDesc").value = item.desc || "";
      document.getElementById("catHighlights").value = (item.highlights || []).join("\n");
      document.getElementById("catActive").checked = Boolean(item.active);
    } else {
      document.getElementById("catalogModalTitle").textContent = "Tambah Layanan Baru";
      document.getElementById("catIcon").value = "🛍️";
      document.getElementById("catPrice").value = 0;
      document.getElementById("catUnit").value = "paket";
    }
    document.getElementById("catalogModal").classList.add("open");
  }

  function closeCatalogModal() {
    document.getElementById("catalogModal").classList.remove("open");
  }

  async function saveCatalog(event) {
    event.preventDefault();
    const id = document.getElementById("catId").value;
    const payload = {
      name: document.getElementById("catName").value.trim(),
      group: document.getElementById("catGroup").value,
      pillar: document.getElementById("catPillar").value,
      price: Number(document.getElementById("catPrice").value || 0),
      unit: document.getElementById("catUnit").value.trim(),
      icon: document.getElementById("catIcon").value.trim() || "🛍️",
      badge: document.getElementById("catBadge").value.trim(),
      eta: document.getElementById("catEta").value.trim(),
      desc: document.getElementById("catDesc").value.trim(),
      highlights: document.getElementById("catHighlights").value,
      active: document.getElementById("catActive").checked,
    };

    const url = id ? `/api/admin/catalog/${id}` : "/api/admin/catalog";
    const method = id ? "PUT" : "POST";

    const res = await fetch(url, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      notify(data.error || "Gagal menyimpan layanan.");
      return;
    }
    closeCatalogModal();
    notify(id ? "Layanan berhasil diperbarui" : "Layanan baru ditambahkan");
    await Promise.all([loadCatalog(), loadSummary(), loadLogs()]);
  }

  function deleteCatalog(id, name) {
    askConfirm(
      "Hapus Layanan?",
      `Layanan "${name}" akan dihapus permanen dari katalog.`,
      async () => {
        const res = await fetch(`/api/admin/catalog/${id}`, { method: "DELETE" });
        if (!res.ok) {
          notify("Gagal menghapus layanan.");
          return;
        }
        notify("Layanan dihapus dari katalog");
        await Promise.all([loadCatalog(), loadSummary(), loadLogs()]);
      }
    );
  }

  /* Checklist */
  async function loadChecklist() {
    const res = await fetch("/api/admin/checklist");
    if (!res.ok) return;
    checksData = await res.json();
    const wrap = document.getElementById("adminCheckList");
    if (!checksData.length) {
      wrap.innerHTML = `<div class="emptyBox">Belum ada checklist hari ini (akan terisi otomatis saat pengguna membuka aplikasi).</div>`;
      return;
    }
    wrap.innerHTML = checksData
      .map(
        (c) => `
          <div class="checkRow ${c.done ? "done" : ""}">
            <div>
              <strong>${c.done ? "✅" : "⬜"} ${esc(c.task)}</strong>
              <div style="font-size:0.8rem;color:var(--muted)">${esc(c.time_slot || "Harian")} • ${esc(c.user)}</div>
            </div>
            <div style="display:flex;gap:6px">
              <button type="button" class="btnSecondary mini" onclick="AdminApp.toggleCheck(${c.id}, ${!c.done})">${c.done ? "Batal selesai" : "Tandai selesai"}</button>
              <button type="button" class="btnDanger mini" onclick="AdminApp.deleteCheck(${c.id}, '${esc(c.task)}')">Hapus</button>
            </div>
          </div>`
      )
      .join("");
  }

  async function addCheck(event) {
    event.preventDefault();
    const input = document.getElementById("adminNewTask");
    const slot = document.getElementById("adminNewSlot").value;
    const task = input.value.trim();
    if (!task) return;

    const res = await fetch("/api/checklist", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ task, time_slot: slot, user: "Admin" }),
    });
    if (!res.ok) {
      notify("Gagal menambahkan rutinitas.");
      return;
    }
    input.value = "";
    notify("Rutinitas ditambahkan");
    await Promise.all([loadChecklist(), loadSummary()]);
  }

  async function toggleCheck(id, done) {
    await fetch(`/api/checklist/${id}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ done }),
    });
    await Promise.all([loadChecklist(), loadSummary()]);
  }

  function deleteCheck(id, task) {
    askConfirm(
      "Hapus Rutinitas?",
      `Aktivitas "${task}" akan dihapus dari daftar hari ini.`,
      async () => {
        await fetch(`/api/checklist/${id}`, { method: "DELETE" });
        notify("Rutinitas dihapus");
        await Promise.all([loadChecklist(), loadSummary()]);
      }
    );
  }

  /* Worry Check-ins */
  async function loadWorryChecks() {
    const level = document.getElementById("worryLevelFilter")?.value || "";
    const qs = level ? `?level=${encodeURIComponent(level)}` : "";
    const res = await fetch(`/api/admin/worry-checks${qs}`);
    if (!res.ok) return;
    const items = await res.json();
    const wrap = document.getElementById("adminWorryList");
    if (!wrap) return;
    if (!items.length) {
      wrap.innerHTML = `<div class="emptyBox">Belum ada laporan pengecekan kondisi ("Saya Khawatir Ayah/Ibu").</div>`;
      return;
    }
    wrap.innerHTML = items
      .map((w) => {
        const cls = w.level === "PERLU TINDAKAN" ? "level-tindakan" : w.level === "PERLU PERHATIAN" ? "level-perhatian" : "";
        const pillCls = w.level === "PERLU TINDAKAN" ? "statusPill batal" : w.level === "PERLU PERHATIAN" ? "statusPill proses" : "statusPill selesai";
        return `
          <div class="worryCardRow ${cls}">
            <div style="flex:1;min-width:240px">
              <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                <span class="${pillCls}">${esc(w.level)}</span>
                <span style="font-size:0.82rem;color:var(--muted)">${esc(w.created)} • Oleh ${esc(w.checked_by)}</span>
              </div>
              <p style="margin:7px 0 0;font-size:0.88rem;font-weight:600">${esc(w.recommendation)}</p>
              ${w.note ? `<div style="margin-top:4px;font-size:0.83rem;color:var(--ink-soft)">📝 ${esc(w.note)}</div>` : ""}
              <div class="worryIndicators">
                <span>${w.eaten ? "✔" : "✕"} Makan</span>
                <span>${w.medicine ? "✔" : "✕"} Obat</span>
                <span>${w.complaint ? "⚠ Ada keluhan" : "✔ Tanpa keluhan"}</span>
                <span>${w.left_room ? "✔" : "✕"} Keluar kamar</span>
                <span>${w.communicated ? "✔" : "✕"} Komunikasi</span>
                <span>${w.activity ? "✔" : "✕"} Aktivitas</span>
              </div>
            </div>
            <button type="button" class="btnDanger mini" onclick="AdminApp.deleteWorryCheck(${w.id})">Hapus</button>
          </div>`;
      })
      .join("");
  }

  function deleteWorryCheck(id) {
    askConfirm(
      "Hapus Laporan Kondisi?",
      "Laporan pengecekan kondisi orang tua ini akan dihapus permanen.",
      async () => {
        const res = await fetch(`/api/admin/worry-checks/${id}`, { method: "DELETE" });
        if (!res.ok) {
          notify("Gagal menghapus laporan.");
          return;
        }
        notify("Laporan kondisi dihapus");
        await Promise.all([loadWorryChecks(), loadSummary(), loadLogs()]);
      }
    );
  }

  /* Audit Logs */
  async function loadLogs() {
    const res = await fetch("/api/admin/logs");
    if (!res.ok) return;
    logsData = await res.json();
    const wrap = document.getElementById("adminLogsList");
    if (!wrap) return;
    if (!logsData.length) {
      wrap.innerHTML = `<div class="emptyBox">Belum ada log aktivitas tercatat.</div>`;
      return;
    }
    wrap.innerHTML = logsData
      .map(
        (l) => `
          <div class="logRow">
            <div>
              <strong>${esc(l.action)}</strong>
              ${l.detail ? `<span style="color:var(--ink-soft)"> — ${esc(l.detail)}</span>` : ""}
            </div>
            <span class="logTime">${esc(l.created)}</span>
          </div>`
      )
      .join("");
  }

  async function refreshAll() {
    await Promise.all([loadSummary(), loadOrders(), loadWorryChecks(), loadCatalog(), loadChecklist(), loadLogs()]);
    notify("Data dashboard diperbarui");
  }

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeCatalogModal();
      closeConfirm();
    }
  });

  window.AdminApp = {
    handleLogin,
    logout,
    togglePwd,
    switchTab,
    jumpStatusFilter,
    loadOrders,
    seedDemoOrders,
    changeOrderStatus,
    deleteOrder,
    renderCatalog,
    toggleCatalog,
    openCatalogModal,
    closeCatalogModal,
    saveCatalog,
    deleteCatalog,
    addCheck,
    toggleCheck,
    deleteCheck,
    loadWorryChecks,
    deleteWorryCheck,
    loadLogs,
    closeConfirm,
    executeConfirm,
    refreshAll,
  };

  if (window.IS_ADMIN) {
    loadSummary();
    loadOrders();
    loadWorryChecks();
    loadCatalog();
    loadChecklist();
    loadLogs();
  }
})();
