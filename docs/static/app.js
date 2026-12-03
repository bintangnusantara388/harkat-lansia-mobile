(() => {
  const CATALOG = window.HARKAT_CATALOG || [];
  const STATIC_MODE = Boolean(window.HARKAT_STATIC_MODE);

  const DEFAULT_STATIC_TASKS = [
    { task: "Minum air putih minimal 6 gelas", time_slot: "Pagi" },
    { task: "Minum obat sesuai resep dokter", time_slot: "Pagi" },
    { task: "Aktivitas ringan / peregangan 15 menit", time_slot: "Pagi" },
    { task: "Makan teratur dengan gizi seimbang", time_slot: "Siang" },
    { task: "Berkomunikasi dengan keluarga atau kerabat", time_slot: "Sore" },
  ];

  const ROLE_CONFIG = {
    Lansia: {
      icon: "👵",
      eyebrow: "MODE LANSIA • INTERFACE SEDERHANA",
      title: "Hari yang tenang,<br><em>7 tombol utama &amp; mudah.</em>",
      subtitle: "Gunakan 7 tombol utama: Kesehatan, Perawatan, Wellbeing, Keuangan, Harian, Keluarga, dan Emergency.",
      tip: "Mode Lansia aktif: Panel 7 tombol besar (6 pilar + Emergency) siap digunakan & tombol A+ memperbesar teks.",
    },
    Keluarga: {
      icon: "👨‍👩‍👧",
      eyebrow: "MODE KELUARGA • FAMILY COMMAND CENTER",
      title: "Platform Ekosistem Terpadu untuk<br><em>Kehidupan Orang Tua Usia Lanjut</em>",
      subtitle: "HARKAT LANSIA menghubungkan orang tua, keluarga, caregiver, tenaga kesehatan, komunitas, dan penyedia layanan dalam satu ekosistem agar tetap sehat, aman, aktif, dan bermartabat.",
      tip: "Pantau kondisi orang tua lewat fitur 'Saya Khawatir Ayah/Ibu', checklist harian, dan pesan kebutuhan.",
    },
    Caregiver: {
      icon: "🧑‍⚕️",
      eyebrow: "MODE CAREGIVER • PENDAMPINGAN HARIAN",
      title: "Dampingi dengan hati,<br><em>tercatat lebih rapi.</em>",
      subtitle: "Terima tugas pendampingan, isi laporan harian, dan perbarui progres kondisi orang tua untuk keluarga.",
      tip: "Di mode Caregiver, Anda dapat memperbarui checklist harian dan status pesanan pada Riwayat Pesanan.",
    },
    Provider: {
      icon: "🏥",
      eyebrow: "MODE MITRA / PROVIDER",
      title: "Layanan terpercaya,<br><em>keluarga lebih tenang.</em>",
      subtitle: "Dokter, perawat, rumah sakit, apotek, transportasi, dan katering terhubung melayani kebutuhan lansia.",
      tip: "Buka menu Pesanan untuk memproses, mengirim, atau menyelesaikan pesanan demo.",
    },
  };

  const STORAGE_KEYS = {
    cart: "harkat_cart_v2",
    role: "harkat_role_v2",
    area: "harkat_area_v2",
    largeText: "harkat_large_text_v2",
    sosContact: "harkat_sos_contact_v2",
    buyerProfile: "harkat_buyer_v2",
    staticOrders: "harkat_static_orders_v2",
    staticChecks: "harkat_static_checks_v2",
    staticWorry: "harkat_static_worry_v2",
  };

  function todayKey() {
    const d = new Date();
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  }

  function nowLabel() {
    const d = new Date();
    const pad = (n) => String(n).padStart(2, "0");
    return `${pad(d.getDate())}-${pad(d.getMonth() + 1)}-${d.getFullYear()} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
  }

  function loadStaticChecks() {
    const day = todayKey();
    const store = loadJSON(STORAGE_KEYS.staticChecks, {});
    if (!Array.isArray(store[day]) || !store[day].length) {
      store[day] = DEFAULT_STATIC_TASKS.map((t, idx) => ({
        id: idx + 1,
        user: "Demo Lansia",
        task: t.task,
        done: 0,
        day,
        time_slot: t.time_slot,
      }));
      localStorage.setItem(STORAGE_KEYS.staticChecks, JSON.stringify(store));
    }
    return store[day];
  }

  function saveStaticChecks(items) {
    const day = todayKey();
    const store = loadJSON(STORAGE_KEYS.staticChecks, {});
    store[day] = items;
    localStorage.setItem(STORAGE_KEYS.staticChecks, JSON.stringify(store));
  }

  let cart = loadJSON(STORAGE_KEYS.cart, []);
  let role = localStorage.getItem(STORAGE_KEYS.role) || "Keluarga";
  if (!ROLE_CONFIG[role]) role = "Keluarga";
  let area = localStorage.getItem(STORAGE_KEYS.area) || "Yogyakarta & Sekitarnya";
  let filterGroup = "Semua";
  let filterPillar = "";
  let checklistItems = [];
  let ordersCache = [];
  let toastTimer = null;

  function loadJSON(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch {
      return fallback;
    }
  }

  function saveCart() {
    localStorage.setItem(STORAGE_KEYS.cart, JSON.stringify(cart));
  }

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function money(amount) {
    return new Intl.NumberFormat("id-ID", {
      style: "currency",
      currency: "IDR",
      maximumFractionDigits: 0,
    }).format(amount || 0);
  }

  function getGreetingPrefix() {
    const hour = new Date().getHours();
    if (hour < 11) return "SELAMAT PAGI";
    if (hour < 15) return "SELAMAT SIANG";
    if (hour < 18) return "SELAMAT SORE";
    return "SELAMAT MALAM";
  }

  function notify(msg) {
    const el = document.getElementById("toast");
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 2600);
  }

  function setActiveNav(navId) {
    document.querySelectorAll(".navitem, .desktopNav button").forEach((btn) => {
      btn.classList.toggle("selected", btn.dataset.nav === navId);
      btn.classList.toggle("active", btn.dataset.nav === navId);
    });
  }

  function jump(sectionId, navId) {
    const target = document.getElementById(sectionId);
    if (target) {
      target.scrollIntoView({ behavior: "smooth", block: "start" });
    }
    if (navId) setActiveNav(navId);
  }

  /* Accessibility: Large Text Mode */
  function applyLargeText(enabled) {
    document.documentElement.classList.toggle("large-text", enabled);
    const btn = document.getElementById("textScaleBtn");
    if (btn) {
      btn.classList.toggle("active", enabled);
      btn.setAttribute("aria-pressed", String(enabled));
    }
    localStorage.setItem(STORAGE_KEYS.largeText, enabled ? "1" : "0");
  }

  function toggleLargeText() {
    const next = !document.documentElement.classList.contains("large-text");
    applyLargeText(next);
    notify(next ? "Mode huruf besar diaktifkan" : "Ukuran huruf dikembalikan normal");
  }

  /* Role Switcher */
  function applyRole(nextRole, silent = false) {
    if (!ROLE_CONFIG[nextRole]) return;
    role = nextRole;
    localStorage.setItem(STORAGE_KEYS.role, role);
    const cfg = ROLE_CONFIG[role];

    const setText = (id, text) => {
      const el = document.getElementById(id);
      if (el) el.textContent = text;
    };
    const setHtml = (id, html) => {
      const el = document.getElementById(id);
      if (el) el.innerHTML = html;
    };

    setText("roleName", role);
    setText("greeting", `${getGreetingPrefix()} • ${cfg.eyebrow}`);
    setHtml("heroTitle", cfg.title);
    setText("heroSub", cfg.subtitle);
    setText("roleStripBadge", `${cfg.icon} ${role}`);
    setText("roleStripTip", cfg.tip);

    document.querySelectorAll(".roleOption").forEach((opt) => {
      opt.classList.toggle("active", opt.dataset.role === role);
    });
    document.querySelectorAll(".userRoleCard").forEach((card) => {
      card.classList.toggle("active", card.dataset.userCard === role);
    });
    const lansiaDock = document.getElementById("lansiaDock");
    if (lansiaDock) {
      lansiaDock.hidden = role !== "Lansia";
    }
    document.body.classList.toggle("mode-lansia", role === "Lansia");

    if (!silent) {
      if (role === "Lansia") {
        window.scrollTo({ top: 0, behavior: "smooth" });
      }
      notify(`Beralih ke mode demo: ${role}`);
    }
  }

  function openWorkspace(tab) {
    const isDaily = tab === "daily";
    document.getElementById("tabBtnCatalog")?.classList.toggle("active", !isDaily);
    document.getElementById("tabBtnDaily")?.classList.toggle("active", isDaily);
    document.getElementById("catalog")?.classList.toggle("active", !isDaily);
    document.getElementById("daily")?.classList.toggle("active", isDaily);
    jump("workspace", isDaily ? "daily" : "catalog");
  }

  /* Area */
  function applyArea(nextArea) {
    area = nextArea.trim() || "Yogyakarta & Sekitarnya";
    localStorage.setItem(STORAGE_KEYS.area, area);
    document.getElementById("area").textContent = area;
    const areaChip = document.getElementById("areaChip");
    if (areaChip) areaChip.textContent = area;
    const addrInput = document.getElementById("address");
    if (addrInput && !addrInput.value.trim()) {
      addrInput.placeholder = `Contoh: Jl. Kaliurang KM 6, ${area}`;
    }
  }

  /* Pillar & Catalog Filtering */
  function setFilter(group, el) {
    filterGroup = group;
    document.querySelectorAll(".filter").forEach((btn) => {
      const match = el ? btn === el : btn.dataset.group === group;
      btn.classList.toggle("active", match);
    });
    renderCatalog();
  }

  function selectPillar(pillarKey) {
    filterPillar = filterPillar === pillarKey ? "" : pillarKey;
    document.querySelectorAll(".pillar, .pillarCard, .pillarRow").forEach((card) => {
      card.classList.toggle("active", card.dataset.pillar === filterPillar);
    });
    const resetLink = document.getElementById("resetPillarBtn");
    if (resetLink) {
      resetLink.hidden = !filterPillar;
    }
    renderCatalog();
    if (filterPillar) {
      openWorkspace("catalog");
    }
  }

  function clearPillarFilter() {
    filterPillar = "";
    document.querySelectorAll(".pillar, .pillarCard, .pillarRow").forEach((card) => card.classList.remove("active"));
    const resetLink = document.getElementById("resetPillarBtn");
    if (resetLink) resetLink.hidden = true;
    renderCatalog();
  }

  function renderCatalog() {
    const searchInput = document.getElementById("search");
    const q = searchInput.value.trim().toLowerCase();
    document.getElementById("clearSearchBtn").classList.toggle("visible", q.length > 0);

    const activePillarWrap = document.getElementById("activePillarChip");
    if (filterPillar) {
      activePillarWrap.innerHTML = `<button type="button" class="pillarChip" onclick="Harkat.clearPillarFilter()">Pilar: ${esc(filterPillar)} ✕</button>`;
    } else {
      activePillarWrap.innerHTML = "";
    }

    const filtered = CATALOG.filter((item) => {
      if (filterGroup === "Gratis") {
        if (item.price !== 0) return false;
      } else if (filterGroup !== "Semua" && item.group !== filterGroup) {
        return false;
      }
      if (filterPillar && item.pillar !== filterPillar) return false;
      if (!q) return true;
      const hay = `${item.name} ${item.desc} ${item.pillar} ${item.group} ${item.badge || ""} ${(item.highlights || []).join(" ")}`.toLowerCase();
      return hay.includes(q);
    });

    const sortMode = document.getElementById("sortSelect")?.value || "default";
    if (sortMode === "cheapest") {
      filtered.sort((a, b) => a.price - b.price || a.id - b.id);
    } else if (sortMode === "free") {
      filtered.sort((a, b) => (a.price === 0 ? -1 : 1) - (b.price === 0 ? -1 : 1) || a.price - b.price);
    }

    document.getElementById("resultCount").textContent = `${filtered.length} layanan tersedia`;

    const listEl = document.getElementById("catalogList");
    if (!filtered.length) {
      listEl.innerHTML = `
        <div class="emptyState">
          <p><strong>Belum ada layanan yang cocok.</strong></p>
          <p class="muted">Coba kata kunci lain atau tampilkan semua kategori.</p>
          <button type="button" class="linkBtn" onclick="Harkat.resetCatalogFilters()">Reset pencarian</button>
        </div>`;
      return;
    }

    listEl.innerHTML = filtered
      .map((p) => {
        const entry = cart.find((c) => c.id === p.id);
        const qtyVal = entry ? entry.qty : 0;
        const badgeClass = p.price === 0 ? "itemBadge free" : "itemBadge";
        const actionHtml = qtyVal > 0
          ? `<div class="stepper" aria-label="Jumlah ${esc(p.name)}">
               <button type="button" onclick="Harkat.changeQty(${p.id}, -1)" aria-label="Kurangi jumlah">−</button>
               <span>${qtyVal}</span>
               <button type="button" onclick="Harkat.changeQty(${p.id}, 1)" aria-label="Tambah jumlah">+</button>
             </div>`
          : `<button type="button" class="addBtn" onclick="Harkat.addToCart(${p.id})">+ Tambah</button>`;

        return `
          <article class="item ${qtyVal > 0 ? "inCart" : ""}">
            <button type="button" class="itemTopBtn" onclick="Harkat.openDetail(${p.id})" aria-label="Lihat detail ${esc(p.name)}">
              <div class="itemIcon" aria-hidden="true">${esc(p.icon)}</div>
              <div class="itemInfo">
                <span class="itemTag">${esc(p.group)} • ${esc(p.pillar)}</span>
                <b>${esc(p.name)}</b>
                <p>${esc(p.desc)}</p>
              </div>
            </button>
            <div class="itemFoot">
              <div class="priceWrap">
                <strong>${p.price ? money(p.price) : "Gratis"}</strong>
                <small>/ ${esc(p.unit)}</small>
              </div>
              ${actionHtml}
            </div>
          </article>`;
      })
      .join("");
  }

  function resetCatalogFilters() {
    document.getElementById("search").value = "";
    filterGroup = "Semua";
    filterPillar = "";
    document.querySelectorAll(".filter").forEach((b) => {
      b.classList.toggle("active", b.dataset.group === "Semua");
    });
    document.querySelectorAll(".pillar").forEach((c) => c.classList.remove("active"));
    const resetLink = document.getElementById("resetPillarBtn");
    if (resetLink) resetLink.hidden = true;
    renderCatalog();
  }

  /* Cart */
  function addToCart(id) {
    const product = CATALOG.find((x) => x.id === id);
    if (!product) return;
    const found = cart.find((x) => x.id === id);
    if (found) {
      found.qty = Math.min(50, found.qty + 1);
    } else {
      cart.push({ id, qty: 1 });
    }
    saveCart();
    updateCartUI();
    renderCatalog();
    notify(`${product.name} ditambahkan`);
  }

  function changeQty(id, delta) {
    const found = cart.find((x) => x.id === id);
    if (!found) return;
    found.qty += delta;
    if (found.qty < 1) {
      cart = cart.filter((x) => x.id !== id);
    } else if (found.qty > 50) {
      found.qty = 50;
    }
    saveCart();
    updateCartUI();
    renderCatalog();
  }

  function clearCart() {
    cart = [];
    saveCart();
    updateCartUI();
    renderCatalog();
    notify("Keranjang dikosongkan");
  }

  function updateCartUI() {
    // Filter out any stale IDs no longer in CATALOG
    cart = cart.filter((x) => CATALOG.some((p) => p.id === x.id));
    const count = cart.reduce((sum, x) => sum + x.qty, 0);
    const total = cart.reduce((sum, x) => {
      const p = CATALOG.find((item) => item.id === x.id);
      return sum + (p ? p.price * x.qty : 0);
    }, 0);

    document.querySelectorAll("[data-cart-count]").forEach((el) => {
      el.textContent = count;
    });

    const floating = document.getElementById("floatingCart");
    document.getElementById("floatingCartCount").textContent = `${count} item di keranjang`;
    document.getElementById("floatingCartTotal").textContent = total ? money(total) : "Gratis";
    floating.classList.toggle("show", count > 0);

    const linesEl = document.getElementById("cartLines");
    const clearBtn = document.getElementById("clearCartBtn");
    const submitBtn = document.getElementById("checkoutSubmitBtn");

    if (!cart.length) {
      linesEl.innerHTML = `<p class="muted">Keranjang masih kosong. Pilih produk atau jasa di katalog terlebih dahulu.</p>`;
      clearBtn.hidden = true;
      submitBtn.disabled = true;
    } else {
      clearBtn.hidden = false;
      submitBtn.disabled = false;
      linesEl.innerHTML = cart
        .map((x) => {
          const p = CATALOG.find((item) => item.id === x.id);
          const priceLabel = p.price ? `${money(p.price)} × ${x.qty}` : `Gratis × ${x.qty}`;
          return `
            <div class="cartLine">
              <div>
                <b>${esc(p.icon)} ${esc(p.name)}</b>
                <small>${priceLabel}</small>
              </div>
              <div class="stepper">
                <button type="button" onclick="Harkat.changeQty(${p.id}, -1)" aria-label="Kurangi">−</button>
                <span>${x.qty}</span>
                <button type="button" onclick="Harkat.changeQty(${p.id}, 1)" aria-label="Tambah">+</button>
              </div>
            </div>`;
        })
        .join("");
    }
    document.getElementById("total").textContent = total ? money(total) : "Rp0 (Gratis)";
  }

  async function submitOrder(event) {
    event.preventDefault();
    if (!cart.length) {
      notify("Keranjang masih kosong.");
      return;
    }
    const submitBtn = document.getElementById("checkoutSubmitBtn");
    const origText = submitBtn.textContent;
    submitBtn.disabled = true;
    submitBtn.textContent = "Menyimpan pesanan...";

    const payload = {
      items: cart,
      name: document.getElementById("buyer").value.trim(),
      phone: document.getElementById("phone").value.trim(),
      address: document.getElementById("address").value.trim(),
      notes: document.getElementById("notes").value.trim(),
      role,
      area,
    };

    try {
      let data;
      if (STATIC_MODE) {
        const digits = payload.phone.replace(/\D/g, "");
        if (!payload.name || !payload.phone || !payload.address) {
          notify("Nama, nomor WhatsApp, dan alamat wajib diisi.");
          return;
        }
        if (digits.length < 9 || digits.length > 15) {
          notify("Masukkan nomor WhatsApp yang valid (9–15 digit).");
          return;
        }
        let total = 0;
        const lines = payload.items
          .map((row) => {
            const p = CATALOG.find((x) => x.id === row.id);
            if (!p) return null;
            const qty = Math.max(1, Math.min(50, row.qty));
            const subtotal = p.price * qty;
            total += subtotal;
            return { id: p.id, name: p.name, qty, unit: p.unit, price: p.price, subtotal };
          })
          .filter(Boolean);
        const code = "HL-" + Math.random().toString(16).slice(2, 9).toUpperCase();
        const created = nowLabel();
        const orderObj = {
          code,
          name: payload.name,
          phone: payload.phone,
          address: payload.address,
          items: lines,
          total,
          status: "Pesanan diterima",
          created,
          notes: payload.notes,
          role: payload.role,
          area: payload.area,
        };
        const existing = loadJSON(STORAGE_KEYS.staticOrders, []);
        existing.unshift(orderObj);
        localStorage.setItem(STORAGE_KEYS.staticOrders, JSON.stringify(existing.slice(0, 50)));
        data = orderObj;
      } else {
        const res = await fetch("/api/orders", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        data = await res.json();
        if (!res.ok) {
          notify(data.error || "Gagal membuat pesanan.");
          return;
        }
      }
      cart = [];
      saveCart();
      updateCartUI();
      renderCatalog();
      localStorage.setItem(
        STORAGE_KEYS.buyerProfile,
        JSON.stringify({ name: payload.name, phone: payload.phone, address: payload.address })
      );
      document.getElementById("checkout").reset();
      prefillBuyerProfile();
      closeSheet("cartModal");
      notify(`Pesanan dibuat: ${data.code}`);
      await openOrders();
    } catch {
      notify("Koneksi terganggu. Coba lagi.");
    } finally {
      submitBtn.disabled = cart.length === 0;
      submitBtn.textContent = origText;
    }
  }

  /* Orders */
  function statusBadgeClass(status) {
    if (status === "Diproses") return "statusBadge proses";
    if (status === "Dalam perjalanan") return "statusBadge jalan";
    if (status === "Selesai") return "statusBadge selesai";
    if (status === "Dibatalkan") return "statusBadge batal";
    return "statusBadge";
  }

  function nextStatusFor(status) {
    if (status === "Pesanan diterima") return { label: "Proses pesanan", next: "Diproses" };
    if (status === "Diproses") return { label: "Mulai antar / layanan", next: "Dalam perjalanan" };
    if (status === "Dalam perjalanan") return { label: "Tandai selesai", next: "Selesai" };
    return null;
  }

  async function refreshOrderCount() {
    try {
      if (STATIC_MODE) {
        ordersCache = loadJSON(STORAGE_KEYS.staticOrders, []);
      } else {
        const res = await fetch("/api/orders");
        if (!res.ok) return;
        ordersCache = await res.json();
      }
      const statEl = document.getElementById("heroOrderStat");
      if (statEl) {
        statEl.textContent = `${ordersCache.length} riwayat pesanan`;
      }
    } catch {
      // ignore offline preview error
    }
  }

  function renderOrdersList() {
    const container = document.getElementById("orderList");
    const canManage = role === "Provider" || role === "Caregiver";
    const q = (document.getElementById("orderHistorySearch")?.value || "").trim().toLowerCase();

    const filtered = ordersCache.filter((o) => {
      if (!q) return true;
      const itemsText = (o.items || []).map((i) => i.name).join(" ");
      return `${o.code} ${o.name} ${o.status} ${o.area || ""} ${itemsText}`.toLowerCase().includes(q);
    });

    if (!filtered.length) {
      container.innerHTML = `<p class="muted">${
        q
          ? "Tidak ada pesanan yang cocok dengan pencarian."
          : "Belum ada pesanan yang tercatat. Pesanan yang Anda buat akan muncul di sini."
      }</p>`;
      return;
    }

    container.innerHTML = filtered
      .map((o) => {
        const itemsHtml = (o.items || [])
          .map((i) => `${esc(i.name)} × ${i.qty}`)
          .join("<br>");

        const step = canManage ? nextStatusFor(o.status) : null;
        const canCancel = o.status === "Pesanan diterima";

        let actionsHtml = `<button type="button" class="miniBtn" onclick="Harkat.reorder('${esc(o.code)}')">↻ Pesan Lagi</button>`;
        actionsHtml += `<button type="button" class="miniBtn" onclick="Harkat.copyOrderSummary('${esc(o.code)}')">📋 Salin</button>`;
        if (step) {
          actionsHtml += `<button type="button" class="miniBtn" onclick="Harkat.updateOrderStatus('${esc(o.code)}', '${esc(step.next)}')">${esc(step.label)}</button>`;
        }
        if (canCancel) {
          actionsHtml += `<button type="button" class="miniBtn danger" onclick="Harkat.updateOrderStatus('${esc(o.code)}', 'Dibatalkan')">Batalkan</button>`;
        }

        return `
          <article class="order">
            <div class="orderHead">
              <b class="orderCode">${esc(o.code)}</b>
              <span class="${statusBadgeClass(o.status)}">${esc(o.status)}</span>
            </div>
            <div class="orderMeta">
              ${esc(o.created)} • ${esc(o.name)} (${esc(o.phone)})<br>
              📍 ${esc(o.address)}${o.area ? ` • ${esc(o.area)}` : ""}
              ${o.notes ? `<br>📝 Catatan: ${esc(o.notes)}` : ""}
            </div>
            <div class="orderItems">${itemsHtml}</div>
            <div class="orderFoot">
              <strong>${o.total ? money(o.total) : "Gratis"}</strong>
              <div class="orderActions">${actionsHtml}</div>
            </div>
          </article>`;
      })
      .join("");
  }

  async function openOrders() {
    openSheet("ordersModal");
    const container = document.getElementById("orderList");
    container.innerHTML = `<p class="muted">Memuat riwayat pesanan...</p>`;
    await refreshOrderCount();
    renderOrdersList();
  }

  async function updateOrderStatus(code, status) {
    try {
      if (STATIC_MODE) {
        const existing = loadJSON(STORAGE_KEYS.staticOrders, []);
        const found = existing.find((o) => o.code === code);
        if (!found) {
          notify("Pesanan tidak ditemukan.");
          return;
        }
        found.status = status;
        localStorage.setItem(STORAGE_KEYS.staticOrders, JSON.stringify(existing));
      } else {
        const res = await fetch(`/api/orders/${encodeURIComponent(code)}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ status }),
        });
        const data = await res.json();
        if (!res.ok) {
          notify(data.error || "Gagal memperbarui status.");
          return;
        }
      }
      notify(`Status ${code}: ${status}`);
      await refreshOrderCount();
      renderOrdersList();
    } catch {
      notify("Gagal menghubungi server.");
    }
  }

  /* Checklist */
  function renderChecklist() {
    const wrap = document.getElementById("checklist");
    const total = checklistItems.length;
    const done = checklistItems.filter((x) => x.done).length;
    const pct = total ? Math.round((done / total) * 100) : 0;

    document.getElementById("progressLabel").textContent =
      done === total && total > 0
        ? `Semua ${total} rutinitas hari ini selesai!`
        : `${done} dari ${total} rutinitas selesai`;
    document.getElementById("progressPct").textContent = `${pct}%`;
    document.getElementById("progressFill").style.width = `${pct}%`;
    const hc = document.getElementById("heroCheckStat");
    if (hc) hc.textContent = `${done}/${total} rutinitas hari ini`;
    const wsBadge = document.getElementById("wsCheckBadge");
    if (wsBadge) wsBadge.textContent = `${done}/${total}`;

    if (!total) {
      wrap.innerHTML = `<p class="muted">Belum ada rutinitas hari ini. Tambahkan aktivitas di bawah.</p>`;
      return;
    }

    wrap.innerHTML = checklistItems
      .map(
        (x) => `
          <div class="check ${x.done ? "done" : ""}">
            <label class="checkMain">
              <input type="checkbox" ${x.done ? "checked" : ""} onchange="Harkat.toggleCheck(${x.id}, this.checked)">
              <span class="checkText">
                <span>${esc(x.task)}</span>
                <small class="slotPill">${esc(x.time_slot || "Harian")}</small>
              </span>
            </label>
            <button type="button" class="delTask" onclick="Harkat.deleteCheck(${x.id})" aria-label="Hapus aktivitas ${esc(x.task)}">×</button>
          </div>`
      )
      .join("");
  }

  async function loadChecks() {
    try {
      if (STATIC_MODE) {
        checklistItems = loadStaticChecks();
        renderChecklist();
        return;
      }
      const res = await fetch("/api/checklist");
      if (!res.ok) throw new Error();
      checklistItems = await res.json();
      renderChecklist();
    } catch {
      document.getElementById("checklist").innerHTML = `<p class="muted">Gagal memuat aktivitas harian.</p>`;
    }
  }

  async function toggleCheck(id, done) {
    const item = checklistItems.find((x) => x.id === id);
    if (item) {
      item.done = done ? 1 : 0;
      renderChecklist();
    }
    if (STATIC_MODE) {
      saveStaticChecks(checklistItems);
      return;
    }
    try {
      const res = await fetch(`/api/checklist/${id}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ done }),
      });
      if (!res.ok) throw new Error();
    } catch {
      notify("Gagal menyimpan perubahan rutinitas.");
      loadChecks();
    }
  }

  async function addCheck(event) {
    event.preventDefault();
    const input = document.getElementById("newTaskInput");
    const slot = document.getElementById("newTaskSlot").value;
    const task = input.value.trim();
    if (!task) return;

    if (STATIC_MODE) {
      const nextId = checklistItems.reduce((m, x) => Math.max(m, x.id), 0) + 1;
      checklistItems.push({
        id: nextId,
        user: role,
        task,
        done: 0,
        day: todayKey(),
        time_slot: slot,
      });
      saveStaticChecks(checklistItems);
      input.value = "";
      renderChecklist();
      notify("Rutinitas baru ditambahkan");
      return;
    }

    try {
      const res = await fetch("/api/checklist", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ task, time_slot: slot, user: role }),
      });
      const data = await res.json();
      if (!res.ok) {
        notify(data.error || "Gagal menambah rutinitas.");
        return;
      }
      checklistItems.push(data);
      input.value = "";
      renderChecklist();
      notify("Rutinitas baru ditambahkan");
    } catch {
      notify("Gagal menghubungi server.");
    }
  }

  async function deleteCheck(id) {
    if (STATIC_MODE) {
      checklistItems = checklistItems.filter((x) => x.id !== id);
      saveStaticChecks(checklistItems);
      renderChecklist();
      notify("Rutinitas dihapus");
      return;
    }
    try {
      const res = await fetch(`/api/checklist/${id}`, { method: "DELETE" });
      if (!res.ok) throw new Error();
      checklistItems = checklistItems.filter((x) => x.id !== id);
      renderChecklist();
      notify("Rutinitas dihapus");
    } catch {
      notify("Gagal menghapus rutinitas.");
    }
  }

  /* Emergency Contact (Local Demo Storage) */
  function loadSosContact() {
    const contact = loadJSON(STORAGE_KEYS.sosContact, {
      name: "Anak / Keluarga Utama (Demo)",
      phone: "0812-0000-0000",
    });
    document.getElementById("sosFamilyName").textContent = contact.name;
    const phoneEl = document.getElementById("sosFamilyPhone");
    phoneEl.textContent = contact.phone;
    const dialDigits = String(contact.phone || "").replace(/[^\d+]/g, "");
    if (phoneEl.tagName === "A") {
      phoneEl.href = dialDigits ? `tel:${dialDigits}` : "#";
    }
    document.getElementById("sosNameInput").value = contact.name;
    document.getElementById("sosPhoneInput").value = contact.phone;
  }

  function saveSosContact(event) {
    event.preventDefault();
    const name = document.getElementById("sosNameInput").value.trim();
    const phone = document.getElementById("sosPhoneInput").value.trim();
    if (!name || !phone) {
      notify("Isi nama dan nomor kontak keluarga.");
      return;
    }
    localStorage.setItem(STORAGE_KEYS.sosContact, JSON.stringify({ name, phone }));
    loadSosContact();
    notify("Kontak keluarga darurat diperbarui");
  }

  /* Modals */
  function openSheet(id) {
    if (id === "cartModal") updateCartUI();
    if (id === "areaModal") {
      document.getElementById("areaInput").value = area;
      document.querySelectorAll(".areaPresets button").forEach((btn) => {
        btn.classList.toggle("active", btn.textContent === area);
      });
    }
    if (id === "emergencyModal") loadSosContact();
    const el = document.getElementById(id);
    if (el) {
      el.classList.add("open");
      document.body.style.overflow = "hidden";
    }
  }

  function closeSheet(id) {
    const el = document.getElementById(id);
    if (el) el.classList.remove("open");
    if (!document.querySelector(".shade.open")) {
      document.body.style.overflow = "";
    }
  }

  function outside(event, id) {
    if (event.target.id === id) closeSheet(id);
  }

  function saveAreaForm(event) {
    event.preventDefault();
    const val = document.getElementById("areaInput").value.trim();
    if (!val) return;
    applyArea(val);
    closeSheet("areaModal");
    notify(`Wilayah layanan: ${area}`);
  }

  function pickAreaPreset(preset) {
    applyArea(preset);
    closeSheet("areaModal");
    notify(`Wilayah layanan: ${area}`);
  }

  /* Keyboard Escape Support */
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      document.querySelectorAll(".shade.open").forEach((modal) => {
        modal.classList.remove("open");
      });
      document.body.style.overflow = "";
    }
  });

  function prefillBuyerProfile() {
    const saved = loadJSON(STORAGE_KEYS.buyerProfile, null);
    if (!saved) return;
    const b = document.getElementById("buyer");
    const p = document.getElementById("phone");
    const a = document.getElementById("address");
    if (b && !b.value) b.value = saved.name || "";
    if (p && !p.value) p.value = saved.phone || "";
    if (a && !a.value) a.value = saved.address || "";
  }

  function openDetail(id) {
    const p = CATALOG.find((x) => x.id === id);
    if (!p) return;
    const entry = cart.find((x) => x.id === id);
    const qtyVal = entry ? entry.qty : 0;
    const highlights = (p.highlights || [])
      .map((h) => `<li>✓ ${esc(h)}</li>`)
      .join("");
    const actionHtml = qtyVal > 0
      ? `<div class="stepper">
           <button type="button" onclick="Harkat.changeQty(${p.id}, -1);Harkat.openDetail(${p.id})" aria-label="Kurangi">−</button>
           <span>${qtyVal}</span>
           <button type="button" onclick="Harkat.changeQty(${p.id}, 1);Harkat.openDetail(${p.id})" aria-label="Tambah">+</button>
         </div>`
      : `<button type="button" class="addBtn" onclick="Harkat.addToCart(${p.id});Harkat.openDetail(${p.id})">+ Tambah ke Keranjang</button>`;

    document.getElementById("detailModalTitle").textContent = p.name;
    document.getElementById("detailContent").innerHTML = `
      <div class="detailHero">
        <div class="detailIcon" aria-hidden="true">${esc(p.icon)}</div>
        <div>
          <div class="itemMeta">
            <span class="itemTag">${esc(p.group)} • Pilar ${esc(p.pillar)}</span>
            ${p.badge ? `<span class="itemBadge ${p.price === 0 ? "free" : ""}">${esc(p.badge)}</span>` : ""}
          </div>
          ${p.eta ? `<span class="itemEta">⏱ ${esc(p.eta)}</span>` : ""}
        </div>
      </div>
      <p class="muted">${esc(p.desc)}</p>
      ${highlights ? `<ul class="detailHighlights">${highlights}</ul>` : ""}
      <div class="detailFoot">
        <div class="priceWrap">
          <strong>${p.price ? money(p.price) : "Gratis"}</strong>
          <small>/ ${esc(p.unit)}</small>
        </div>
        ${actionHtml}
      </div>`;
    openSheet("detailModal");
  }

  function reorder(code) {
    const order = ordersCache.find((o) => o.code === code);
    if (!order || !Array.isArray(order.items)) return;
    let added = 0;
    order.items.forEach((line) => {
      const product = CATALOG.find((p) => p.id === line.id || p.name === line.name);
      if (!product) return;
      const found = cart.find((c) => c.id === product.id);
      if (found) {
        found.qty = Math.min(50, found.qty + (line.qty || 1));
      } else {
        cart.push({ id: product.id, qty: Math.min(50, line.qty || 1) });
      }
      added++;
    });
    if (!added) {
      notify("Item dari pesanan ini tidak tersedia di katalog.");
      return;
    }
    saveCart();
    updateCartUI();
    renderCatalog();
    closeSheet("ordersModal");
    openSheet("cartModal");
    notify(`Item dari ${code} ditambahkan ke keranjang`);
  }

  async function quickAddCheck(task, slot) {
    const exists = checklistItems.some(
      (x) => x.task.toLowerCase() === task.toLowerCase()
    );
    if (exists) {
      notify("Aktivitas tersebut sudah ada di daftar hari ini");
      return;
    }
    document.getElementById("newTaskInput").value = task;
    document.getElementById("newTaskSlot").value = slot || "Pagi";
    await addCheck({ preventDefault() {} });
  }

  async function copyEmergencyInfo() {
    const contact = loadJSON(STORAGE_KEYS.sosContact, {
      name: "Anak / Keluarga Utama (Demo)",
      phone: "0812-0000-0000",
    });
    const buyer = loadJSON(STORAGE_KEYS.buyerProfile, {});
    const lines = [
      "INFO DARURAT KELUARGA (HARKAT LANSIA)",
      `Kontak Keluarga: ${contact.name} (${contact.phone})`,
      `Wilayah: ${area}`,
      buyer.address ? `Alamat: ${buyer.address}` : "Alamat: (belum tersimpan)",
      "Nomor Darurat Nasional: 112 | Ambulans: 119",
    ].join("\n");
    try {
      await navigator.clipboard.writeText(lines);
      notify("Ringkasan info darurat berhasil disalin");
    } catch {
      notify("Browser tidak mengizinkan salin otomatis");
    }
  }

  function setupScrollSpy() {
    const sections = [
      { id: "workspace", nav: "catalog" },
      { id: "worrySection", nav: "worry" },
    ];
    let ticking = false;
    window.addEventListener("scroll", () => {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(() => {
        const y = window.scrollY + 180;
        let current = "home";
        for (const s of sections) {
          const el = document.getElementById(s.id);
          if (el && el.offsetTop <= y) {
            current = s.nav;
            break;
          }
        }
        setActiveNav(current);
        ticking = false;
      });
    }, { passive: true });
  }

  /* Worry Check-in ("Saya Khawatir Ayah/Ibu") */
  function readWorryInputs() {
    return {
      eaten: Boolean(document.getElementById("wqEaten")?.checked),
      medicine: Boolean(document.getElementById("wqMedicine")?.checked),
      complaint: Boolean(document.getElementById("wqComplaint")?.checked),
      left_room: Boolean(document.getElementById("wqLeftRoom")?.checked),
      communicated: Boolean(document.getElementById("wqCommunicated")?.checked),
      activity: Boolean(document.getElementById("wqActivity")?.checked),
      note: (document.getElementById("worryNote")?.value || "").trim(),
      checked_by: role,
    };
  }

  function evaluateWorryLocal(ans) {
    const missing = [ans.eaten, ans.medicine, ans.left_room, ans.communicated, ans.activity].filter((v) => !v).length;
    if (ans.complaint || missing >= 3 || (!ans.medicine && !ans.eaten)) {
      return {
        level: "PERLU TINDAKAN",
        recommendation: "Hubungi tenaga kesehatan / emergency service segera untuk pemeriksaan lebih lanjut.",
      };
    }
    if (missing >= 1) {
      return {
        level: "PERLU PERHATIAN",
        recommendation: "Hubungi orang tua atau caregiver untuk memastikan kondisi dan kebutuhan hari ini.",
      };
    }
    return {
      level: "AMAN",
      recommendation: "Tidak ada tindakan khusus. Kondisi harian orang tua terpantau baik.",
    };
  }

  function syncFamilyMiniCard(ans) {
    const setCell = (id, text, cls) => {
      const el = document.getElementById(id);
      if (!el) return;
      el.textContent = text;
      el.className = cls || "";
    };
    setCell("fmEaten", ans.eaten ? "Sudah" : "Belum", ans.eaten ? "" : "warn");
    setCell("fmMed", ans.medicine ? "Sudah" : "Belum", ans.medicine ? "" : "bad");
    setCell("fmComp", ans.complaint ? "Ada" : "Tidak", ans.complaint ? "bad" : "");
    setCell("fmRoom", ans.left_room ? "Sudah" : "Belum", ans.left_room ? "" : "warn");
    setCell("fmComm", ans.communicated ? "Sudah" : "Belum", ans.communicated ? "" : "warn");
    setCell("fmAct", ans.activity ? "Ada" : "Belum", ans.activity ? "" : "warn");
  }

  let lastWorryLevel = "AMAN";

  function previewWorryStatus() {
    const ans = readWorryInputs();
    const res = evaluateWorryLocal(ans);
    lastWorryLevel = res.level;
    document.querySelectorAll(".triageItem").forEach((el) => {
      el.classList.toggle("active", el.dataset.level === res.level);
    });
    const adv = document.getElementById("worryAdviceText");
    if (adv) adv.textContent = res.recommendation;

    const actionBtn = document.getElementById("worryActionBtn");
    if (actionBtn) {
      if (res.level === "PERLU TINDAKAN") {
        actionBtn.hidden = false;
        actionBtn.className = "worryActionBtn urgent";
        actionBtn.textContent = "🆘 Buka Kontak Nakes / Darurat (112/119)";
      } else if (res.level === "PERLU PERHATIAN") {
        actionBtn.hidden = false;
        actionBtn.className = "worryActionBtn";
        actionBtn.textContent = "📞 Hubungi Orang Tua / Pesan Caregiver";
      } else {
        actionBtn.hidden = true;
      }
    }

    syncFamilyMiniCard(ans);
  }

  function triggerWorryAction() {
    if (lastWorryLevel === "PERLU TINDAKAN") {
      openSheet("emergencyModal");
    } else if (lastWorryLevel === "PERLU PERHATIAN") {
      selectPillar("Care");
    }
  }

  function renderLatestWorryBadge(record) {
    const el = document.getElementById("worryLastSaved");
    if (!el || !record) return;
    el.innerHTML = `Terakhir disimpan (${esc(record.created)} oleh ${esc(record.checked_by)}): <strong>${esc(record.level)}</strong>${record.note ? ` — "${esc(record.note)}"` : ""}`;
  }

  async function loadLatestWorryCheck() {
    try {
      if (STATIC_MODE) {
        const list = loadJSON(STORAGE_KEYS.staticWorry, []);
        if (list.length) renderLatestWorryBadge(list[0]);
        return;
      }
      const res = await fetch("/api/worry-check");
      if (!res.ok) return;
      const list = await res.json();
      if (list.length) renderLatestWorryBadge(list[0]);
    } catch {
      // ignore
    }
  }

  async function submitWorryCheck(event) {
    event.preventDefault();
    const payload = readWorryInputs();
    try {
      let saved;
      if (STATIC_MODE) {
        const evalRes = evaluateWorryLocal(payload);
        saved = {
          ...payload,
          level: evalRes.level,
          recommendation: evalRes.recommendation,
          created: nowLabel(),
        };
        const list = loadJSON(STORAGE_KEYS.staticWorry, []);
        list.unshift(saved);
        localStorage.setItem(STORAGE_KEYS.staticWorry, JSON.stringify(list.slice(0, 10)));
      } else {
        const res = await fetch("/api/worry-check", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        saved = await res.json();
        if (!res.ok) {
          notify(saved.error || "Gagal menyimpan pengecekan kondisi.");
          return;
        }
      }
      renderLatestWorryBadge(saved);
      notify(`Kondisi dicatat: ${saved.level}`);
      if (saved.level === "PERLU TINDAKAN") {
        openSheet("emergencyModal");
      }
    } catch {
      notify("Gagal menghubungi server.");
    }
  }

  function triggerLansiaAction(type) {
    if (type === "anak") {
      const contact = loadJSON(STORAGE_KEYS.sosContact, {
        name: "Anak / Keluarga Utama (Demo)",
        phone: "0812-0000-0000",
      });
      notify(`Kontak keluarga: ${contact.name} (${contact.phone})`);
      openSheet("emergencyModal");
    }
  }

  async function copyOrderSummary(code) {
    const o = ordersCache.find((x) => x.code === code);
    if (!o) return;
    const lines = [
      `PESANAN HARKAT LANSIA — ${o.code}`,
      `Status: ${o.status}`,
      `Pemesan: ${o.name} (${o.phone})`,
      `Alamat: ${o.address}${o.area ? " • " + o.area : ""}`,
      "Rincian:",
      ...(o.items || []).map((i) => `- ${i.name} × ${i.qty}`),
      `Total: ${o.total ? money(o.total) : "Gratis"}`,
      o.notes ? `Catatan: ${o.notes}` : "",
    ]
      .filter(Boolean)
      .join("\n");
    try {
      await navigator.clipboard.writeText(lines);
      notify(`Ringkasan ${code} berhasil disalin`);
    } catch {
      notify("Browser tidak mengizinkan salin otomatis");
    }
  }

  /* Public API */
  window.Harkat = {
    jump,
    toggleLargeText,
    applyRole,
    setFilter,
    selectPillar,
    clearPillarFilter,
    renderCatalog,
    resetCatalogFilters,
    openDetail,
    addToCart,
    changeQty,
    clearCart,
    submitOrder,
    openOrders,
    renderOrdersList,
    reorder,
    copyOrderSummary,
    updateOrderStatus,
    toggleCheck,
    addCheck,
    quickAddCheck,
    deleteCheck,
    saveSosContact,
    copyEmergencyInfo,
    openSheet,
    openWorkspace,
    closeSheet,
    outside,
    saveAreaForm,
    pickAreaPreset,
    previewWorryStatus,
    triggerWorryAction,
    submitWorryCheck,
    triggerLansiaAction,
  };

  /* Init */
  if (STATIC_MODE) {
    const tag = document.querySelector(".daily .tag");
    if (tag) tag.textContent = "Tersimpan di Browser";
    const disc = document.querySelector("#checkout .disclaimer");
    if (disc) disc.textContent = "Mode demo statis (GitHub Pages): pesanan tersimpan di browser perangkat ini.";
    const adminOpt = document.getElementById("adminRoleOption");
    if (adminOpt) adminOpt.hidden = true;
  }
  applyLargeText(localStorage.getItem(STORAGE_KEYS.largeText) === "1");
  applyRole(role, true);
  applyArea(area);
  prefillBuyerProfile();
  updateCartUI();
  renderCatalog();
  loadChecks();
  refreshOrderCount();
  loadSosContact();
  previewWorryStatus();
  loadLatestWorryCheck();
  setupScrollSpy();

  if ("serviceWorker" in navigator) {
    const swPath = STATIC_MODE ? "./sw.js" : "/static/sw.js";
    navigator.serviceWorker.register(swPath).catch(() => {});
  }
})();
