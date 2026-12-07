/* ============================================================
   TUAH AI — rangka aplikasi: laluan, API, sambungan masa nyata.
   ============================================================ */
(function () {
  "use strict";

  const MODUL = new Set();
  let identiti = null;
  let statistik = null;
  let keadaanPelayan = "bersedia";
  let keadaanSuara = null;
  let bersambung = false;
  let cubaan = 0;
  let ws = null;

  // ------------------------------------------------------------ utiliti
  const esc = (s) =>
    String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");

  async function api(laluan, pilihan) {
    const kfg = window.TuahKonfig;
    if (!kfg) throw new Error("Konfigurasi sambungan tidak dimuatkan.");
    const opt = Object.assign({}, pilihan || {});
    opt.headers = kfg.tajuk(Object.assign({ "Content-Type": "application/json" }, opt.headers || {}));
    const resp = await fetch(kfg.url(laluan), opt);
    let data = null;
    try {
      data = await resp.json();
    } catch (e) {
      data = null;
    }
    if (resp.status === 401) {
      bukaGerbang("Token tidak sah atau sudah luput. Masukkan token semasa.");
      const ralat = new Error("Token TUAH tidak sah.");
      ralat.status = 401;
      ralat.data = data;
      throw ralat;
    }
    if (!resp.ok) {
      const mesej = (data && (data.detail || data.mesej)) || `Ralat ${resp.status}`;
      const ralat = new Error(typeof mesej === "string" ? mesej : JSON.stringify(mesej));
      ralat.status = resp.status;
      ralat.data = data;
      throw ralat;
    }
    return data;
  }

  const get = (laluan) => api(laluan);
  const post = (laluan, badan) => api(laluan, { method: "POST", body: JSON.stringify(badan || {}) });

  function tarikhMasa(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    if (isNaN(d.getTime())) return String(iso);
    return d.toLocaleString("ms-MY", {
      day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit",
    });
  }

  function jamSahaja(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    if (isNaN(d.getTime())) return String(iso);
    return d.toLocaleTimeString("ms-MY", { hour: "2-digit", minute: "2-digit" });
  }

  function tarikhSahaja(iso) {
    if (!iso) return "tiada tarikh akhir";
    const d = new Date(iso);
    if (isNaN(d.getTime())) return String(iso);
    return d.toLocaleDateString("ms-MY", { weekday: "long", day: "numeric", month: "long" });
  }

  function toast(mesej, gagal) {
    const el = document.getElementById("toast");
    el.textContent = mesej;
    el.classList.toggle("gagal", !!gagal);
    el.classList.add("tunjuk");
    clearTimeout(toast._t);
    toast._t = setTimeout(() => el.classList.remove("tunjuk"), 4200);
  }

  // --------------------------------------------------------------- nav
  const KUMPULAN = [
    { nama: "Teras", id: ["balai-utama", "warkah", "amanah", "waktu", "khazanah"] },
    { nama: "Ibadah", id: ["waktu-solat", "kiblat", "doa-doa"] },
    { nama: "Pertahanan", id: ["benteng", "siaga", "istiadat"] },
    { nama: "Bidang", id: ["gerak", "perbendaharaan", "pustaka", "musafir", "bengkel", "utusan", "wawasan", "balai-bicara"] },
  ];

  function binaNav(modul) {
    const nav = document.getElementById("nav");
    const peta = new Map(modul.map((m) => [m.id, m]));
    nav.innerHTML = KUMPULAN.map((k) => {
      const item = k.id
        .filter((id) => peta.has(id))
        .map((id) => {
          const m = peta.get(id);
          const fasa = m.status === "fasa2" ? '<span class="tanda-fasa">fasa 2</span>' : m.status === "separa" ? '<span class="tanda-fasa">separa</span>' : "";
          return `<button class="nav-item" data-laluan="${esc(m.id)}" aria-current="false">
            <span class="penanda" aria-hidden="true"></span>
            <span class="nav-teks">
              <span class="nav-nama">${esc(m.nama)}${fasa}</span>
              <span class="nav-inggeris">${esc(m.inggeris)}</span>
            </span>
          </button>`;
        })
        .join("");
      if (!item) return "";
      return `<div class="nav-kumpulan"><h2>${esc(k.nama)}</h2>${item}</div>`;
    }).join("");

    nav.addEventListener("click", (ev) => {
      const btn = ev.target.closest("[data-laluan]");
      if (!btn) return;
      document.body.classList.remove("sisi-buka");
      location.hash = "#/" + btn.dataset.laluan;
    });
  }

  function tandaNav(id) {
    document.querySelectorAll(".nav-item").forEach((b) => {
      b.setAttribute("aria-current", b.dataset.laluan === id ? "page" : "false");
    });
  }

  // -------------------------------------------------------------- laluan
  function laluanSemasa() {
    const h = (location.hash || "").replace(/^#\/?/, "");
    return h && window.Views[h] ? h : "balai-utama";
  }

  async function paparLaluan() {
    const id = laluanSemasa();
    const pandangan = window.Views[id];
    tandaNav(id);
    document.getElementById("tajuk-modul").textContent = pandangan.tajuk;
    document.getElementById("tajuk-inggeris").textContent = pandangan.inggeris;
    const bekas = document.getElementById("pandangan");
    bekas.innerHTML = '<div class="memuat">TUAH sedang menyediakan pandangan…</div>';
    try {
      const html = await pandangan.render({ api: get, post, esc, toast, tarikhMasa, jamSahaja, tarikhSahaja, identiti, statistik });
      bekas.innerHTML = html;
      // Konteks yang sama mesti dihantar kepada selepas() — kekurangan medan di sini
      // pernah menyebabkan pembaca ctx.identiti gagal senyap dalam Warkah.
      const ctx = { api: get, post, esc, toast, tarikhMasa, jamSahaja, tarikhSahaja, identiti, statistik };
      if (pandangan.selepas) await pandangan.selepas(bekas, ctx);
      if (window.Nadi && bekas.querySelector(".nadi-pentas")) window.Nadi.pasang(bekas.querySelector(".nadi-pentas"));
      if (window.Nadi) window.Nadi.setKeadaan(keadaanBerkesan());
    } catch (e) {
      bekas.innerHTML = `<div class="panel"><div class="panel-isi"><div class="notis bahaya">
        <strong>Pandangan tidak dapat dimuatkan.</strong><br>${esc(e.message)}
      </div></div></div>`;
    }
  }

  // -------------------------------------------------------- keadaan Nadi
  function keadaanBerkesan() {
    if (!bersambung) return "tidak_bersambung";
    if (keadaanSuara) return keadaanSuara;
    return keadaanPelayan;
  }

  const LABEL = {
    bersedia: "Bersedia",
    mendengar: "Mendengar",
    menimbang: "Menimbang",
    melaksanakan: "Melaksanakan Amanah",
    menyampaikan: "Menyampaikan",
    menanti_perkenan: "Menanti Perkenan",
    gangguan: "Gangguan Sistem",
    tidak_bersambung: "Tidak Bersambung",
  };

  function kemasKeadaan() {
    const k = keadaanBerkesan();
    document.body.dataset.keadaan = k;
    const teks = document.querySelector("#lencana-keadaan .lencana-teks");
    if (teks) teks.textContent = LABEL[k] || k;
    if (window.Nadi) window.Nadi.setKeadaan(k);
  }

  function setSuara(k) {
    keadaanSuara = k && k !== "bersedia" ? k : null;
    kemasKeadaan();
  }

  // ------------------------------------------------------------- gerbang
  let gerbangDipasang = false;

  function bukaGerbang(mesej) {
    const kotak = document.getElementById("sambungan");
    if (!kotak) return;
    kotak.hidden = false;
    const ralat = document.getElementById("sambungan-ralat");
    if (ralat && mesej) ralat.textContent = mesej;
    const alas = document.getElementById("medan-alas");
    const token = document.getElementById("medan-token");
    if (alas && !alas.value) alas.value = window.TuahKonfig.alas;
    if (token && !token.value) token.value = window.TuahKonfig.token;
    const batal = document.getElementById("butang-batal");
    if (batal) batal.hidden = !window.TuahKonfig.adaToken;
    const bekas = document.getElementById("pandangan");
    if (bekas && !window.TuahKonfig.adaToken) {
      bekas.innerHTML = '<div class="panel"><div class="panel-isi"><div class="notis">' +
        "<strong>Sambungan diperlukan.</strong><br>Masukkan token sambungan TUAH untuk memulakan sesi.</div></div></div>";
    }
    setTimeout(() => { if (token) token.focus(); }, 30);
  }

  function tutupGerbang() {
    const kotak = document.getElementById("sambungan");
    if (kotak) kotak.hidden = true;
  }

  async function ujiSambungan(alas, token) {
    const asas = window.TuahKonfig.normalisasiAlas(alas);
    const resp = await fetch((asas || "") + "/api/kesihatan", {
      headers: { Authorization: "Bearer " + token },
    });
    if (resp.status === 401) {
      const e = new Error("Token tidak sah.");
      e.status = 401;
      throw e;
    }
    if (!resp.ok) {
      const e = new Error("Pelayan memulangkan ralat " + resp.status + ".");
      e.status = resp.status;
      throw e;
    }
    return resp.json();
  }

  function pasangGerbang() {
    if (gerbangDipasang) return;
    const borang = document.getElementById("borang-sambungan");
    if (!borang) return;
    gerbangDipasang = true;

    const buka = document.getElementById("buka-sambungan");
    if (buka) {
      buka.addEventListener("click", () => {
        document.getElementById("sambungan-ralat").textContent = "";
        bukaGerbang("");
      });
    }
    const batal = document.getElementById("butang-batal");
    if (batal) batal.addEventListener("click", tutupGerbang);

    borang.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const alas = document.getElementById("medan-alas").value;
      const token = document.getElementById("medan-token").value.trim();
      const ralat = document.getElementById("sambungan-ralat");
      const butang = document.getElementById("butang-sambung");
      ralat.textContent = "";
      if (!window.TuahKonfig.tokenSah(token)) {
        ralat.textContent = `Token terlalu pendek — minimum ${window.TuahKonfig.PANJANG_MIN} aksara.`;
        return;
      }
      butang.disabled = true;
      butang.textContent = "Menyambung…";
      try {
        await ujiSambungan(alas, token);
        window.TuahKonfig.simpan(alas, token);
        butang.textContent = "Bersambung — memuat semula…";
        location.reload();
        return;
      } catch (e) {
        ralat.textContent = e.status === 401
          ? "Token tidak sah. Semak token pada konsol pelayan (TUAH_CETAK_TOKEN=1)."
          : "Pelayan tidak dapat dihubungi. Semak alamat pelayan dan pastikan ia berjalan.";
      } finally {
        butang.disabled = false;
        butang.textContent = "Sambung";
      }
    });
  }

  // Selepas dua kegagalan WebSocket, TUAH beralih ke tinjauan berkala (/api/keadaan).
  // Ini perlu pada hos yang tidak menyokong WebSocket (contoh: Vercel Functions).
  // Tanpa ini, antara muka terkunci pada gerbang "sambungan gagal" walaupun API
  // biasa berfungsi sepenuhnya.
  const CUBAAN_SEBELUM_TINJAU = 2;
  const JARAK_TINJAU_MS = 5000;
  let wsDihentikan = false;
  let tinjauTimer = null;

  function hentikanSambungWS(mesej) {
    wsDihentikan = true;
    bersambung = false;
    if (tinjauTimer) {
      clearInterval(tinjauTimer);
      tinjauTimer = null;
    }
    kemasKeadaan();
    try {
      if (ws) ws.close();
    } catch (e) {
      /* diabaikan */
    }
    ws = null;
    bukaGerbang(mesej);
    toast(mesej, true);
  }

  function mulaTinjau() {
    if (tinjauTimer) return;
    const kitar = async () => {
      try {
        const s = await get("/api/keadaan");
        if (s && s.keadaan) keadaanPelayan = s.keadaan;
        cubaan = 0;
        bersambung = true;
        kemasKeadaan();
      } catch (e) {
        bersambung = false;
        kemasKeadaan();
        if (e && (e.status === 401 || e.status === 403)) {
          hentikanSambungWS(
            "Sesi masa nyata ditolak oleh pelayan (" + e.status + "). " +
            "Masukkan token sambungan yang sah untuk menyambung semula."
          );
        }
      }
    };
    kitar();
    tinjauTimer = setInterval(kitar, JARAK_TINJAU_MS);
  }

  async function sambungWS() {
    if (wsDihentikan) return;
    if (!window.TuahKonfig || !window.TuahKonfig.adaToken) return;
    let tiket = "";
    try {
      // Token jangka panjang TIDAK masuk URL: tukar kepada tiket sekali guna.
      tiket = (await get("/api/ws-tiket")).tiket;
    } catch (e) {
      // 401/403 = kelayakan ditolak. Cuba semula tidak akan membantu dan
      // hanya menghasilkan gelung tanpa henti; tunjuk gerbang sambungan.
      if (e.status === 401 || e.status === 403) {
        hentikanSambungWS(
          "Sesi masa nyata ditolak oleh pelayan (" + e.status + "). " +
          "Masukkan token sambungan yang sah untuk menyambung semula."
        );
        return;
      }
      jadualSemulaWS();
      return;
    }
    if (wsDihentikan) return;
    // Tiket dihantar sebagai subprotokol (header handshake), bukan dalam URL:
    // header tidak masuk log akses uvicorn, URL masuk. Pelayan memilih
    // "tuah.v1" dan membaca "tuah.tiket.<tiket>" daripada senarai yang sama.
    const protokol = ["tuah.v1"];
    if (tiket) protokol.push("tuah.tiket." + tiket);
    const alamat = window.TuahKonfig.wsUrl("/ws/keadaan");
    try {
      ws = new WebSocket(alamat, protokol);
    } catch (e) {
      jadualSemulaWS();
      return;
    }
    ws.onopen = () => {
      bersambung = true;
      cubaan = 0;
      kemasKeadaan();
    };
    ws.onmessage = (ev) => {
      let m;
      try {
        m = JSON.parse(ev.data);
      } catch (e) {
        return;
      }
      if ((m.jenis === "keadaan" || m.jenis === "denyut") && m.keadaan) {
        keadaanPelayan = m.keadaan;
        kemasKeadaan();
      }
    };
    ws.onclose = (ev) => {
      ws = null;
      // 4401 = tiket tidak sah/luput, 1008 = pelanggaran dasar. Kedua-duanya
      // keputusan pelayan, bukan gangguan rangkaian: berhenti, jangan ulang.
      if (ev && (ev.code === 4401 || ev.code === 1008)) {
        hentikanSambungWS(
          "Sesi masa nyata ditolak oleh pelayan (kod " + ev.code + "). " +
          "Muat semula halaman dan masukkan token semula."
        );
        return;
      }
      jadualSemulaWS();
    };
    ws.onerror = () => {
      try { ws.close(); } catch (e) { /* diabaikan */ }
    };
  }

  function jadualSemulaWS() {
    bersambung = false;
    kemasKeadaan();
    if (wsDihentikan) return;
    if (cubaan >= CUBAAN_SEBELUM_TINJAU) {
      // Hos ini tidak menyokong WebSocket (atau WS disekat rangkaian).
      // Jangan kunci antara muka: teruskan dengan tinjauan berkala.
      mulaTinjau();
      return;
    }
    cubaan += 1;
    setTimeout(sambungWS, Math.min(1000 * Math.pow(1.7, cubaan), 15000));
  }

  // ---------------------------------------------------------------- jam
  function mulaJam() {
    const elMasa = document.querySelector("#jam .jam-masa");
    const elTarikh = document.querySelector("#jam .jam-tarikh");
    const kitar = () => {
      const d = new Date();
      elMasa.textContent = d.toLocaleTimeString("ms-MY", { timeZone: "Asia/Kuala_Lumpur", hour12: false, hour: "2-digit", minute: "2-digit" });
      elTarikh.textContent = d.toLocaleDateString("ms-MY", { timeZone: "Asia/Kuala_Lumpur", weekday: "long", day: "numeric", month: "long" });
    };
    kitar();
    setInterval(kitar, 1000);
  }

  // -------------------------------------------------------------- butang
  function pasangKawalan() {
    const btn = document.getElementById("buka-sisi");
    btn.addEventListener("click", () => {
      const buka = document.body.classList.toggle("sisi-buka");
      btn.setAttribute("aria-expanded", buka ? "true" : "false");
    });
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") document.body.classList.remove("sisi-buka");
    });
    window.addEventListener("hashchange", paparLaluan);
  }

  // --------------------------------------------------------------- mula
  async function mula() {
    mulaJam();
    pasangKawalan();
    pasangGerbang();
    if (!window.TuahKonfig) {
      document.getElementById("pandangan").innerHTML = '<div class="panel"><div class="panel-isi">' +
        '<div class="notis bahaya"><strong>Konfigurasi tidak dimuatkan.</strong><br>' +
        "js/config.js tiada atau gagal dimuatkan. Muat semula halaman ini.</div></div></div>";
      return;
    }
    window.TuahKonfig.ambilDariUrl();
    // Mod demo: pelayan boleh dimulakan dengan TUAH_AUTH=mati (tiada gerbang
    // token) untuk kegunaan mesin sendiri. Tanya gerbang dahulu supaya antara
    // muka tidak meminta token yang tidak diperlukan. Pelayan lama tiada laluan
    // ini — dalam kes itu gerbang dianggap hidup.
    let modDemo = false;
    try {
      const gerbang = await fetch(window.TuahKonfig.url("/api/gerbang"));
      if (gerbang.ok) {
        const data = await gerbang.json();
        modDemo = !!(data && data.auth === "mati");
      }
    } catch (e) {
      /* pelayan tidak dapat dihubungi: aliran biasa akan melaporkannya */
    }
    if (!modDemo && !window.TuahKonfig.adaToken) {
      bukaGerbang("Masukkan token sambungan TUAH untuk memulakan sesi.");
      return;
    }
    if (window.Suara) {
      window.Suara.onKeadaan = (k) => {
        setSuara(k);
        post("/api/suara/keadaan", { keadaan: k === "bersedia" ? "bersedia" : k }).catch(() => {});
      };
      window.Suara.pilihSuara();
    }
    try {
      identiti = await get("/api/identiti");
    } catch (e) {
      if (e.status === 401) return; // bukaGerbang() sudah dipanggil oleh api()
      document.getElementById("pandangan").innerHTML = `<div class="panel"><div class="panel-isi">
        <div class="notis bahaya"><strong>Pelayan tidak dapat dihubungi.</strong><br>
        Semak alamat pelayan melalui butang “Sambungan”, kemudian muat semula halaman ini.</div></div></div>`;
      return;
    }
    identiti.modul.forEach((m) => MODUL.add(m.id));
    binaNav(identiti.modul);
    document.getElementById("versi").textContent = "v" + identiti.versi;
    document.getElementById("warkah-status").textContent = identiti.identiti_budaya;
    try {
      statistik = await get("/api/statistik");
    } catch (e) { statistik = null; }
    sambungWS();
    paparLaluan();
  }

  // Kegagalan senyap tidak dibenarkan: sebarang promise yang tidak dikendalikan
  // mesti kelihatan kepada Tuan, bukan hilang dalam konsol.
  window.addEventListener("unhandledrejection", (ev) => {
    if (ev.reason && ev.reason.status === 401) return; // gerbang sudah dipaparkan
    const sebab = ev.reason && ev.reason.message ? ev.reason.message : String(ev.reason);
    console.error("TUAH: promise tidak dikendalikan:", ev.reason);
    toast("Ralat antara muka: " + sebab, true);
    if (window.Nadi) window.Nadi.setKeadaan("gangguan");
  });

  window.TUAH = { api, get, post, esc, toast, tarikhMasa, jamSahaja, tarikhSahaja, paparLaluan, get identiti() { return identiti; } };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mula);
  else mula();
})();
