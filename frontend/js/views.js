/* ============================================================
   Pandangan modul TUAH. Setiap fungsi memulangkan HTML daripada
   data sebenar API; tiada angka atau aliran kerja yang direka.
   ============================================================ */
(function () {
  "use strict";

  const esc = (s) =>
    String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");

  const kosong = (tajuk, nota) => `<div class="kosong"><strong>${esc(tajuk)}</strong>${esc(nota || "")}</div>`;

  // Markdown minimum yang selamat: escape dahulu, kemudian hanya **tebal**, *condong*,
  // `kod`, dan senarai. Jadual dan tajuk markdown tidak disokong (UI ini bukan dokumen).
  function mdRingkas(teks) {
    const baris = esc(teks || "").split(/\r?\n/);
    const keluar = [];
    let senarai = null;
    const tutup = () => {
      if (senarai) { keluar.push("</" + senarai + ">"); senarai = null; }
    };
    for (const b of baris) {
      const item = b.match(/^\s*(?:[-*•]|(\d+)\.)\s+(.*)$/);
      if (item) {
        const jenis = item[1] ? "ol" : "ul";
        if (senarai !== jenis) { tutup(); keluar.push("<" + jenis + ">"); senarai = jenis; }
        keluar.push("<li>" + item[2] + "</li>");
        continue;
      }
      if (b.trim() === "") { continue; }
      tutup();
      keluar.push("<p>" + b + "</p>");
    }
    tutup();
    return keluar.join("\n")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<em>$2</em>")
      .replace(/`([^`]+)`/g, "<code>$1</code>");
  }

  const statusPil = (s) =>
    s === "fasa2" ? '<span class="pil rendah">Fasa 2</span>'
      : s === "separa" ? '<span class="pil rendah">Separa</span>'
        : '<span class="pil selesai">Aktif</span>';

  function fasaDua(nama, tujuan, keperluan) {
    return `
    <div class="grid-papan">
      <div class="panel">
        <div class="panel-kepala"><h2>${esc(nama)}</h2><span class="meta">Skop belum dilaksanakan</span></div>
        <div class="panel-isi">
          <p class="halus" style="max-width:62ch">${esc(tujuan)}</p>
          <div class="notis" style="margin-top:16px">
            <strong>Modul ini belum berfungsi.</strong> TUAH tidak memaparkan data contoh atau keputusan olok-olok
            bagi ruang ini. Antara muka hanya disediakan selepas sambungan sebenar disahkan.
          </div>
          <p class="label" style="margin-top:20px">Keperluan sebelum diaktifkan</p>
          <ul class="halus" style="padding-left:18px;line-height:1.9">${keperluan.map((k) => `<li>${esc(k)}</li>`).join("")}</ul>
        </div>
      </div>
      <div class="panel">
        <div class="panel-kepala"><h2>Prinsip</h2><span class="meta">Adab sistem</span></div>
        <div class="panel-isi">
          <p class="sederhana" style="line-height:1.6">Jika TUAH tidak dapat mengesahkan sesuatu, TUAH berkata demikian.</p>
          <p class="halus" style="margin-top:12px">Ruang kosong lebih jujur daripada angka yang tidak bersumber.
          Setiap modul akan diaktifkan hanya apabila sumber data, kebenaran dan hadnya telah ditetapkan.</p>
        </div>
      </div>
    </div>`;
  }

  // ===================================================== Balai Utama
  const balaiUtama = {
    tajuk: "Balai Utama",
    inggeris: "Command Center",
    async render(ctx) {
      const [taklimat, statistik, tugasan, perkenan] = await Promise.all([
        ctx.api("/api/taklimat"),
        ctx.api("/api/statistik"),
        ctx.api("/api/tugasan"),
        ctx.api("/api/perkenan?status=menunggu"),
      ]);
      const cuaca = taklimat.cuaca || {};
      const terbuka = tugasan.filter((t) => t.status !== "selesai").slice(0, 5);
      const jadual = taklimat.jadual_hari_ini || [];
      const per = taklimat.peribahasa;

      const cuacaHTML = cuaca.status === "ok"
        ? `<div class="grid-2" style="gap:12px">
             <div><p class="label">Suhu</p><p class="mono" style="font-size:20px;color:var(--gading)">${esc(cuaca.suhu_c)}°C</p></div>
             <div><p class="label">Keadaan</p><p class="halus" style="color:var(--gading)">${esc(cuaca.keadaan)}</p></div>
             <div><p class="label">Kelembapan</p><p class="mono halus">${esc(cuaca.kelembapan)}%</p></div>
             <div><p class="label">Terasa</p><p class="mono halus">${esc(cuaca.terasa_c)}°C</p></div>
           </div>
           <p class="kecil samar" style="margin:10px 0 0">Sumber: ${esc(cuaca.sumber)} · ${esc(cuaca.masa_pemerhatian || "")}</p>`
        : `<div class="notis"><strong>Cuaca tidak tersedia.</strong><br>${esc(cuaca.sebab || "Sumber tidak dikonfigurasi.")}</div>`;

      return `
      <div class="grid-papan">
        <div class="stack">
          <section class="panel">
            <div class="panel-kepala"><h2>Nadi TUAH</h2><span class="meta" id="nadi-meta">Teras kecerdasan</span></div>
            <div class="panel-isi">
              <div class="nadi">
                <div class="nadi-pentas-bekas">
                  <div class="nadi-pentas" id="nadi-pentas"></div>
                  <p class="nadi-cap">Nadi TUAH</p>
                </div>
                <div class="nadi-teks">
                  <p class="label">Pendamping Digital Berjiwa Melayu</p>
                  <h2 class="nadi-salam">Salam sejahtera, ${esc(ctx.identiti.panggilan)}.</h2>
                  <p class="nadi-huraian">TUAH bersedia untuk berkhidmat. Teras di sebelah kiri menunjukkan keadaan sebenar
                  sistem — bukan hiasan. Jika sambungan terputus, teras akan kelihatan tidak bersambung.</p>
                  <div class="nadi-status">
                    <span>Zon <b>${esc(taklimat.masa.zon_waktu)}</b></span>
                    <span>Tarikh <b>${esc(taklimat.masa.tarikh_melayu)}</b></span>
                    <span>Modul aktif <b>${ctx.identiti.modul.filter((m) => m.status === "aktif").length}</b></span>
                  </div>
                </div>
              </div>
            </div>
          </section>

          <section class="panel">
            <div class="panel-kepala"><h2>Ringkasan Amanah</h2><span class="meta">Pangkalan data tempatan</span></div>
            <div class="grid-stat" style="border-top:0">
              <div class="statistik"><div class="nilai">${esc(statistik?.tugasan_terbuka ?? 0)}</div><div class="unit">Tugasan terbuka</div></div>
              <div class="statistik"><div class="nilai">${esc(statistik?.tugasan_selesai ?? 0)}</div><div class="unit">Selesai</div></div>
              <div class="statistik"><div class="nilai emas">${esc(perkenan.length)}</div><div class="unit">Menanti perkenan</div></div>
              <div class="statistik"><div class="nilai">${esc(statistik?.nota ?? 0)}</div><div class="unit">Nota Khazanah</div></div>
            </div>
          </section>

          <section class="panel">
            <div class="panel-kepala"><h2>Amanah Terdekat</h2><span class="meta">${esc(taklimat.tugasan_tertunggak.length)} terbuka</span></div>
            <div class="panel-isi rapat">
              ${terbuka.length ? `<ul class="senarai">${terbuka.map((t) => `
                <li class="baris">
                  <span class="penanda" aria-hidden="true" style="width:6px;height:6px;border:1px solid var(--emas);transform:rotate(45deg)"></span>
                  <div class="baris-tajuk">
                    <strong>${esc(t.tajuk)}</strong>
                    <span>${esc(t.tarikh_akhir ? ctx.tarikhSahaja(t.tarikh_akhir) : "tiada tarikh akhir")}${t.terlewat ? " · terlewat" : ""}</span>
                  </div>
                  <span class="pil ${t.terlewat ? "lewat" : t.keutamaan === "tinggi" ? "tinggi" : "rendah"}">${esc(t.terlewat ? "lewat" : t.keutamaan)}</span>
                </li>`).join("")}</ul>` : kosong("Tiada tugasan terbuka", "Tambah amanah dalam modul Amanah.")}
            </div>
          </section>
        </div>

        <div class="stack">
          <section class="panel">
            <div class="panel-kepala"><h2>Taklimat Wawasan</h2><span class="meta">${esc(taklimat.masa.jam)} MYT</span></div>
            <div class="panel-isi">
              <p class="halus" style="margin:0 0 16px;color:var(--gading)">${esc(taklimat.salam)}</p>

              <p class="label">Cuaca — ${esc(cuaca.lokasi || "Kuala Lumpur")}</p>
              ${cuacaHTML}

              <hr style="border:0;border-top:1px solid var(--garis-lembut);margin:18px 0">

              <p class="label">Jadual hari ini</p>
              ${jadual.length ? `<ul class="senarai">${jadual.map((a) => `
                <li class="baris" style="padding:8px 0">
                  <span class="mono kecil emas">${esc(ctx.jamSahaja(a.mula))}</span>
                  <div class="baris-tajuk"><strong style="font-size:13px">${esc(a.tajuk)}</strong><span>${esc(a.lokasi || "")}</span></div>
                  <span></span>
                </li>`).join("")}</ul>`
      : `<p class="halus">Tiada acara dalam Waktu untuk hari ini.</p>`}

              <hr style="border:0;border-top:1px solid var(--garis-lembut);margin:18px 0">

              <p class="label">Peribahasa hari ini</p>
              ${per ? `<p class="sederhana" style="font-style:italic">“${esc(per.peribahasa)}”</p>
                       <p class="halus" style="margin-top:4px">${esc(per.maksud)}</p>`
                    : `<p class="halus">Dimatikan dalam Istiadat.</p>`}
            </div>
          </section>

          <section class="panel">
            <div class="panel-kepala"><h2>Sumber &amp; Had</h2><span class="meta">Ketelusan data</span></div>
            <div class="panel-isi">
              <p class="label">Sumber disahkan</p>
              <ul class="halus kecil" style="padding-left:16px;line-height:1.8;margin:0 0 12px">${taklimat.sumber.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>
              <p class="label">Belum disambung</p>
              <ul class="halus kecil" style="padding-left:16px;line-height:1.8;margin:0">${taklimat.had.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>
            </div>
          </section>
        </div>
      </div>`;
    },
  };

  // ========================================================= Warkah
  const warkah = {
    tajuk: "Warkah",
    inggeris: "Conversation",
    async render(ctx) {
      const data = await ctx.api("/api/warkah");
      const sedia = data.status.sedia;
      const mesej = data.mesej.length
        ? data.mesej.map((m) => `
          <div class="mesej ${m.peranan === "tuah" ? "tuah" : "pengguna"}">
            <div class="peranan">${m.peranan === "tuah" ? "TUAH" : esc(ctx.identiti.panggilan)}</div>
            <div class="isi">${m.peranan === "tuah" ? mdRingkas(m.isi) : esc(m.isi)}</div>
          </div>`).join("")
        : `<div class="kosong"><strong>Tiada warkah lagi</strong>Tulis mesej pertama untuk memulakan perbualan.</div>`;

      return `
      ${sedia ? "" : `<div class="notis"><strong>Warkah belum disambungkan kepada model bahasa.</strong><br>
        Tetapkan <code>TUAH_LLM_API_KEY</code> (atau <code>DEEPSEEK_API_KEY</code>) dalam persekitaran pelayan,
        kemudian mulakan semula. Model lalai: <code>${esc(data.status.model)}</code>, penyedia: <code>${esc(data.status.penyedia)}</code>.
        Mesej yang dihantar akan disimpan, tetapi tiada jawapan akan diberikan.</div>`}
      <section class="panel">
        <div class="panel-kepala">
          <h2>Warkah</h2>
          <span class="meta">Model: ${esc(data.status.model)} · ${sedia ? "bersambung" : "belum disambung"}</span>
        </div>
        <div class="warkah">
          <div class="warkah-aliran" id="warkah-aliran">${mesej}</div>
          <form class="warkah-hantar" id="borang-warkah">
            <label class="medan" style="min-width:0">
              <span class="label">Mesej kepada TUAH</span>
              <textarea id="warkah-teks" placeholder="Contoh: Susun tiga keutamaan saya untuk hari ini." required></textarea>
            </label>
            <div style="display:flex;gap:8px;align-items:flex-end">
              <button type="button" class="btn btn-kecil" id="btn-mik" title="Dengar melalui mikrofon">Mik</button>
              <button type="button" class="btn btn-kecil" id="btn-baca" aria-pressed="true" title="Baca jawapan dengan suara">Baca</button>
              <button type="submit" class="btn btn-utama">Hantar</button>
            </div>
          </form>
        </div>
      </section>`;
    },
    async selepas(root, ctx) {
      const aliran = root.querySelector("#warkah-aliran");
      aliran.scrollTop = aliran.scrollHeight;
      const borang = root.querySelector("#borang-warkah");
      const teks = root.querySelector("#warkah-teks");
      let baca = true;

      const btnBaca = root.querySelector("#btn-baca");
      btnBaca.addEventListener("click", () => {
        if (window.Suara) window.Suara.bangunkan();
        baca = !baca;
        btnBaca.setAttribute("aria-pressed", String(baca));
        btnBaca.classList.toggle("btn-utama", baca);
        if (!baca && window.Suara) window.Suara.hentiSebut();
      });
      btnBaca.classList.add("btn-utama");

      const panggilan = (ctx && ctx.identiti && ctx.identiti.panggilan) || "Tuan";
      let sedangHantar = false;
      let kawalan = null;

      function gelembung(peranan, isi, samar) {
        const el = document.createElement("div");
        el.className = "mesej " + (peranan === "tuah" ? "tuah" : "pengguna");
        el.innerHTML =
          `<div class="peranan">${peranan === "tuah" ? "TUAH" : esc(panggilan)}</div>` +
          `<div class="isi${samar ? " samar" : ""}">${peranan === "tuah" ? mdRingkas(isi) : esc(isi)}</div>`;
        aliran.appendChild(el);
        aliran.scrollTop = aliran.scrollHeight;
        return el;
      }

      async function hantar() {
        if (sedangHantar) return;
        const isi = teks.value.trim();
        if (!isi) {
          ctx.toast("Tulis mesej dahulu, " + panggilan + ".", true);
          return;
        }
        if (baca && window.Suara) window.Suara.bangunkan();
        sedangHantar = true;
        teks.value = "";
        gelembung("pengguna", isi);

        const menunggu = gelembung("tuah", "Menimbang…", true);
        const isiEl = menunggu.querySelector(".isi");
        const btnHantar = borang.querySelector('button[type="submit"]');
        const labelAsal = btnHantar ? btnHantar.textContent : "Hantar";

        let terkumpul = "";
        let ralat = null;
        if (window.Nadi) window.Nadi.setKeadaan("menimbang");

        const tangani = (ev) => {
          if (!ev || !ev.jenis) return;
          if (ev.jenis === "kepingan") {
            terkumpul += ev.teks || "";
            isiEl.classList.remove("samar");
            isiEl.innerHTML = mdRingkas(terkumpul);
            aliran.scrollTop = aliran.scrollHeight;
            if (window.Nadi) window.Nadi.setKeadaan("melaksanakan");
          } else if (ev.jenis === "selesai") {
            if (ev.balasan) {
              terkumpul = String(ev.balasan);
              isiEl.innerHTML = mdRingkas(terkumpul);
            }
            isiEl.classList.remove("samar");
          } else if (ev.jenis === "ralat") {
            ralat = ev.mesej || "Warkah gagal diproses.";
            terkumpul = ralat;
            isiEl.innerHTML = mdRingkas(ralat);
            isiEl.classList.add("samar");
            ctx.toast(ralat, true);
          }
        };

        try {
          if (typeof ctx.aliran === "function") {
            if (btnHantar) {
              // Butang jadi Henti. Jenis ditukar kepada "button": jika kekal
              // "submit", pengesahan `required` pada textarea yang sudah kosong
              // menyekat acara submit, jadi butang Henti tidak berbuat apa-apa.
              btnHantar.textContent = "Henti";
              btnHantar.type = "button";
              btnHantar.addEventListener("click", () => { if (kawalan) kawalan.henti(); }, { once: true });
            }
            const saluran = ctx.aliran("/api/warkah/aliran", { mesej: isi }, { onPeristiwa: tangani });
            kawalan = saluran; // dibaca oleh pengendali submit untuk Henti
            await saluran.janji;
          } else {
            // Pelayar dengan JS lama daripada cache: laluan bukan aliran masih sah.
            const hasil = await ctx.post("/api/warkah", { mesej: isi });
            tangani({
              jenis: hasil.status === "selesai" ? "selesai" : "ralat",
              balasan: hasil.balasan,
              mesej: hasil.balasan,
            });
          }
          if (!terkumpul.trim()) throw new Error("Pelayan memulangkan jawapan kosong");
          if (!ralat && baca && window.Suara) window.Suara.sebut(terkumpul);
        } catch (e) {
          if (e && e.name === "AbortError") {
            isiEl.classList.remove("samar");
            if (!terkumpul.trim()) isiEl.textContent = "Dihentikan oleh " + panggilan + ".";
            ctx.toast("Warkah dihentikan.", false);
          } else {
            isiEl.textContent =
              "Mohon maaf, " + panggilan + ". Warkah tidak dapat diselesaikan: " +
              (e.message || "ralat tidak diketahui") + ". Butiran disimpan dalam log pelayan dan audit.";
            isiEl.classList.remove("samar");
            ctx.toast("Warkah gagal: " + (e.message || "ralat"), true);
            if (window.Nadi) window.Nadi.setKeadaan("gangguan");
          }
        } finally {
          sedangHantar = false;
          kawalan = null;
          if (btnHantar) {
            btnHantar.textContent = labelAsal;
            btnHantar.type = "submit";
          }
          aliran.scrollTop = aliran.scrollHeight;
          if (window.Nadi) window.Nadi.setKeadaan(ralat ? "gangguan" : "bersedia");
        }
      }

      borang.addEventListener("submit", (ev) => {
        ev.preventDefault();
        if (sedangHantar) {
          if (kawalan) kawalan.henti();
          return;
        }
        hantar().catch((e) => {
          ctx.toast("Warkah gagal: " + (e.message || "ralat"), true);
          sedangHantar = false;
        });
      });
      teks.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) {
          ev.preventDefault();
          borang.requestSubmit();
        }
      });

      root.querySelector("#btn-mik").addEventListener("click", async () => {
        if (!window.Suara || !window.Suara.sokonganSTT) return ctx.toast("Pelayar ini tidak menyokong pengecaman suara.", true);
        window.Suara.onTeks = (t) => {
          teks.value = t;
          borang.requestSubmit();
        };
        const h = await window.Suara.mulaDengar();
        if (!h.ok) ctx.toast(h.sebab, true);
        else ctx.toast("TUAH mendengar…");
      });
    },
  };

  // ========================================================= Amanah
  const amanah = {
    tajuk: "Amanah",
    inggeris: "Task Management",
    async render(ctx) {
      const senarai = await ctx.api("/api/tugasan");
      const terbuka = senarai.filter((t) => t.status !== "selesai");
      const selesai = senarai.filter((t) => t.status === "selesai");
      const baris = (t) => `
        <li class="baris">
          <input type="checkbox" class="semak" data-selesai="${t.id}" ${t.status === "selesai" ? "checked" : ""} aria-label="Tandakan selesai">
          <div class="baris-tajuk">
            <strong style="${t.status === "selesai" ? "text-decoration:line-through;opacity:.6" : ""}">${esc(t.tajuk)}</strong>
            <span>${esc(t.tarikh_akhir ? ctx.tarikhSahaja(t.tarikh_akhir) : "tiada tarikh akhir")}${t.nota ? " · " + esc(t.nota.slice(0, 90)) : ""}</span>
          </div>
          <div class="baris-aksi">
            <span class="pil ${t.keutamaan === "tinggi" ? "tinggi" : t.keutamaan === "rendah" ? "rendah" : ""}">${esc(t.keutamaan)}</span>
            <button class="btn btn-kecil btn-bahaya" data-hapus="${t.id}">Hapus</button>
          </div>
        </li>`;

      return `
      <div class="grid-papan">
        <div class="stack">
          <section class="panel">
            <div class="panel-kepala"><h2>Amanah Terbuka</h2><span class="meta">${terbuka.length} rekod</span></div>
            <div class="panel-isi rapat">
              ${terbuka.length ? `<ul class="senarai">${terbuka.map(baris).join("")}</ul>` : kosong("Tiada amanah terbuka", "Semua telah disempurnakan.")}
            </div>
          </section>
          <section class="panel">
            <div class="panel-kepala"><h2>Disempurnakan</h2><span class="meta">${selesai.length} rekod</span></div>
            <div class="panel-isi rapat">
              ${selesai.length ? `<ul class="senarai">${selesai.slice(0, 20).map(baris).join("")}</ul>` : kosong("Belum ada", "Tandakan tugasan apabila selesai.")}
            </div>
          </section>
        </div>

        <div class="stack">
          <section class="panel">
            <div class="panel-kepala"><h2>Amanah Baharu</h2><span class="meta">Disimpan segera</span></div>
            <div class="panel-isi">
              <form class="borang" id="borang-tugasan">
                <div class="medan"><label for="t-tajuk">Tajuk</label>
                  <input id="t-tajuk" type="text" maxlength="160" required placeholder="Contoh: Hantar draf bab 3 kepada penyelia"></div>
                <div class="medan"><label for="t-nota">Nota</label>
                  <textarea id="t-nota" maxlength="600" placeholder="Butiran ringkas (pilihan)"></textarea></div>
                <div class="baris-medan">
                  <div class="medan"><label for="t-keutamaan">Keutamaan</label>
                    <select id="t-keutamaan"><option value="sederhana">Sederhana</option><option value="tinggi">Tinggi</option><option value="rendah">Rendah</option></select></div>
                  <div class="medan"><label for="t-tarikh">Tarikh akhir</label>
                    <input id="t-tarikh" type="datetime-local"></div>
                </div>
                <button class="btn btn-utama" type="submit">Terima Amanah</button>
              </form>
              <p class="kecil samar" style="margin:14px 0 0">Penghapusan tidak dilaksanakan terus — ia menjadi permintaan perkenan dalam Benteng.</p>
            </div>
          </section>
        </div>
      </div>`;
    },
    async selepas(root, ctx) {
      root.querySelector("#borang-tugasan").addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const tajuk = root.querySelector("#t-tajuk").value.trim();
        if (!tajuk) return;
        try {
          await ctx.post("/api/tindakan", {
            tindakan: "tugasan.cipta",
            muatan: {
              tajuk,
              nota: root.querySelector("#t-nota").value.trim(),
              keutamaan: root.querySelector("#t-keutamaan").value,
              tarikh_akhir: root.querySelector("#t-tarikh").value || null,
            },
          });
          ctx.toast("Baik, Tuan. Amanah ini telah diterima.");
          window.TUAH.paparLaluan();
        } catch (e) { ctx.toast(e.message, true); }
      });

      root.querySelectorAll("[data-selesai]").forEach((k) => {
        k.addEventListener("change", async () => {
          try {
            await ctx.post("/api/tindakan", { tindakan: "tugasan.selesai", muatan: { id: Number(k.dataset.selesai) } });
            ctx.toast("Amanah telah disempurnakan.");
            window.TUAH.paparLaluan();
          } catch (e) { ctx.toast(e.message, true); k.checked = !k.checked; }
        });
      });

      root.querySelectorAll("[data-hapus]").forEach((b) => {
        b.addEventListener("click", async () => {
          try {
            const hasil = await ctx.post("/api/tindakan", { tindakan: "tugasan.hapus", muatan: { id: Number(b.dataset.hapus) } });
            if (hasil.status === "menunggu_perkenan") {
              ctx.toast(hasil.pesanan + " Sila luluskan dalam Benteng.");
            } else {
              ctx.toast("Amanah telah disempurnakan.");
            }
            window.TUAH.paparLaluan();
          } catch (e) { ctx.toast(e.message, true); }
        });
      });
    },
  };

  // ========================================================= Waktu
  const waktu = {
    tajuk: "Waktu",
    inggeris: "Calendar",
    async render(ctx) {
      const acara = await ctx.api("/api/waktu");
      const kumpulan = new Map();
      acara.forEach((a) => {
        const hari = (a.mula || "").slice(0, 10);
        if (!kumpulan.has(hari)) kumpulan.set(hari, []);
        kumpulan.get(hari).push(a);
      });
      const senaraiHari = [...kumpulan.entries()].map(([hari, items]) => `
        <div class="panel-isi" style="border-bottom:1px solid var(--garis-lembut)">
          <p class="label">${esc(ctx.tarikhSahaja(hari + "T00:00"))}</p>
          <ul class="senarai">${items.map((a) => `
            <li class="baris" style="padding:9px 0">
              <span class="mono kecil emas" style="min-width:52px">${esc(ctx.jamSahaja(a.mula))}</span>
              <div class="baris-tajuk"><strong>${esc(a.tajuk)}</strong><span>${esc(a.lokasi || a.nota || "")}${a.tamat ? " · hingga " + esc(ctx.jamSahaja(a.tamat)) : ""}</span></div>
              <span></span>
            </li>`).join("")}</ul>
        </div>`).join("");

      return `
      <div class="grid-papan">
        <section class="panel">
          <div class="panel-kepala"><h2>Jadual</h2><span class="meta">${acara.length} acara</span></div>
          ${acara.length ? senaraiHari : `<div class="panel-isi">${kosong("Tiada acara", "Tambah acara pertama dalam borang di sebelah.")}</div>`}
        </section>
        <section class="panel">
          <div class="panel-kepala"><h2>Acara Baharu</h2><span class="meta">Waktu Malaysia</span></div>
          <div class="panel-isi">
            <form class="borang" id="borang-acara">
              <div class="medan"><label for="a-tajuk">Tajuk</label><input id="a-tajuk" type="text" required maxlength="160" placeholder="Contoh: Sesi semakan FYP"></div>
              <div class="medan"><label for="a-mula">Mula</label><input id="a-mula" type="datetime-local" required></div>
              <div class="medan"><label for="a-tamat">Tamat (pilihan)</label><input id="a-tamat" type="datetime-local"></div>
              <div class="medan"><label for="a-lokasi">Lokasi</label><input id="a-lokasi" type="text" maxlength="120" placeholder="Bilik mesyuarat / dalam talian"></div>
              <button class="btn btn-utama" type="submit">Simpan Acara</button>
            </form>
          </div>
        </section>
      </div>`;
    },
    async selepas(root, ctx) {
      root.querySelector("#borang-acara").addEventListener("submit", async (ev) => {
        ev.preventDefault();
        try {
          await ctx.post("/api/tindakan", {
            tindakan: "acara.cipta",
            muatan: {
              tajuk: root.querySelector("#a-tajuk").value.trim(),
              mula: root.querySelector("#a-mula").value,
              tamat: root.querySelector("#a-tamat").value || null,
              lokasi: root.querySelector("#a-lokasi").value.trim(),
            },
          });
          ctx.toast("Acara disimpan dalam Waktu.");
          window.TUAH.paparLaluan();
        } catch (e) { ctx.toast(e.message, true); }
      });
    },
  };

  // ========================================================= Khazanah
  const khazanah = {
    tajuk: "Khazanah",
    inggeris: "Memory Center",
    async render(ctx) {
      const nota = await ctx.api("/api/khazanah");
      return `
      <div class="grid-papan">
        <section class="panel">
          <div class="panel-kepala"><h2>Khazanah</h2><span class="meta">${nota.length} nota</span></div>
          <div class="panel-isi">
            ${nota.length ? `<div class="grid-2">${nota.map((n) => `
              <article class="panel" style="box-shadow:none">
                <div class="panel-isi">
                  <p class="label">${esc(n.tag || "tanpa tag")} · ${esc(ctx.tarikhMasa(new Date(n.dikemas_kini * 1000).toISOString()))}</p>
                  <h3 class="sederhana">${esc(n.tajuk)}</h3>
                  <p class="halus" style="margin:8px 0 12px;white-space:pre-wrap">${esc((n.isi || "").slice(0, 260))}${(n.isi || "").length > 260 ? "…" : ""}</p>
                  <button class="btn btn-kecil btn-bahaya" data-hapus-nota="${n.id}">Hapus</button>
                </div>
              </article>`).join("")}</div>`
      : kosong("Khazanah masih kosong", "Simpan maklumat yang TUAH perlu ingat: keutamaan, konteks, keputusan.")}
          </div>
        </section>
        <section class="panel">
          <div class="panel-kepala"><h2>Nota Baharu</h2><span class="meta">Simpanan tempatan</span></div>
          <div class="panel-isi">
            <form class="borang" id="borang-nota">
              <div class="medan"><label for="n-tajuk">Tajuk</label><input id="n-tajuk" type="text" required maxlength="160"></div>
              <div class="medan"><label for="n-tag">Tag</label><input id="n-tag" type="text" maxlength="60" placeholder="contoh: fyp, kewangan, peribadi"></div>
              <div class="medan"><label for="n-isi">Isi</label><textarea id="n-isi" maxlength="4000"></textarea></div>
              <button class="btn btn-utama" type="submit">Simpan Nota</button>
            </form>
          </div>
        </section>
      </div>`;
    },
    async selepas(root, ctx) {
      root.querySelector("#borang-nota").addEventListener("submit", async (ev) => {
        ev.preventDefault();
        try {
          await ctx.post("/api/tindakan", {
            tindakan: "nota.cipta",
            muatan: {
              tajuk: root.querySelector("#n-tajuk").value.trim(),
              tag: root.querySelector("#n-tag").value.trim(),
              isi: root.querySelector("#n-isi").value.trim(),
            },
          });
          ctx.toast("Nota disimpan dalam Khazanah.");
          window.TUAH.paparLaluan();
        } catch (e) { ctx.toast(e.message, true); }
      });
      root.querySelectorAll("[data-hapus-nota]").forEach((b) => {
        b.addEventListener("click", async () => {
          try {
            const hasil = await ctx.post("/api/tindakan", { tindakan: "nota.hapus", muatan: { id: Number(b.dataset.hapusNota) } });
            if (hasil.status === "menunggu_perkenan") ctx.toast(hasil.pesanan + " Sila luluskan dalam Benteng.");
            window.TUAH.paparLaluan();
          } catch (e) { ctx.toast(e.message, true); }
        });
      });
    },
  };

  // ========================================================= Benteng
  const benteng = {
    tajuk: "Benteng",
    inggeris: "Security",
    async render(ctx) {
      const [perkenan, audit, polisi] = await Promise.all([
        ctx.api("/api/perkenan"),
        ctx.api("/api/audit?had=40"),
        ctx.api("/api/polisi"),
      ]);
      const menunggu = perkenan.filter((p) => p.status === "menunggu");
      const tahap = (t) => polisi.tindakan[t] || "tidak diketahui";
      return `
      <div class="stack">
        <section class="panel">
          <div class="panel-kepala"><h2>Perkenan Menunggu</h2><span class="meta">${menunggu.length} permintaan</span></div>
          <div class="panel-isi rapat">
            ${menunggu.length ? `<ul class="senarai">${menunggu.map((p) => `
              <li class="baris" style="grid-template-columns:minmax(0,1fr) auto">
                <div class="baris-tajuk">
                  <strong>${esc(p.tindakan)}</strong>
                  <span>${esc(p.sebab)} · ${esc(JSON.stringify(p.muatan)).slice(0, 160)}</span>
                </div>
                <div class="baris-aksi">
                  <button class="btn btn-kecil btn-utama" data-lulus="${p.id}">Lulus</button>
                  <button class="btn btn-kecil btn-bahaya" data-tolak="${p.id}">Tolak</button>
                </div>
              </li>`).join("")}</ul>`
      : `<div class="panel-isi">${kosong("Tiada permintaan menunggu", "Tindakan berisiko akan muncul di sini sebelum dilaksanakan.")}</div>`}
          </div>
        </section>

        <div class="grid-papan">
          <section class="panel">
            <div class="panel-kepala"><h2>Rekod Audit</h2><span class="meta">${audit.length} terkini</span></div>
            <div class="panel-isi rapat" style="max-height:460px;overflow:auto">
              ${audit.length ? `<table class="jadual"><thead><tr><th>Masa</th><th>Tindakan</th><th>Hasil</th></tr></thead><tbody>
                ${audit.map((a) => `<tr>
                  <td class="mono">${esc(new Date(a.masa * 1000).toLocaleString("ms-MY", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }))}</td>
                  <td>${esc(a.tindakan)}<br><span class="kecil samar">${esc((a.butiran || "").slice(0, 110))}</span></td>
                  <td class="mono ${a.hasil === "ok" ? "hijau" : a.hasil === "ditolak" ? "" : "emas"}">${esc(a.hasil)}</td>
                </tr>`).join("")}
              </tbody></table>` : kosong("Tiada rekod", "Audit akan diisi apabila tindakan dibuat.")}
            </div>
          </section>

          <section class="panel">
            <div class="panel-kepala"><h2>Polisi Tindakan</h2><span class="meta">Kebenaran lalai</span></div>
            <div class="panel-isi rapat">
              <table class="jadual"><tbody>
                ${Object.entries(polisi.tindakan).map(([t, v]) => `<tr>
                  <td>${esc(t)}</td>
                  <td style="text-align:right"><span class="pil ${v === "auto" ? "selesai" : ""}">${esc(v === "perlu_perkenan" ? "perlu perkenan" : v)}</span></td>
                </tr>`).join("")}
              </tbody></table>
              <div class="panel-isi"><p class="kecil samar" style="margin:0">${esc(polisi.nota)}</p></div>
            </div>
          </section>
        </div>
      </div>`;
    },
    async selepas(root, ctx) {
      root.querySelectorAll("[data-lulus],[data-tolak]").forEach((b) => {
        b.addEventListener("click", async () => {
          const id = b.dataset.lulus || b.dataset.tolak;
          const keputusan = b.dataset.lulus ? "lulus" : "tolak";
          try {
            const hasil = await ctx.post(`/api/perkenan/${id}/putus`, { keputusan });
            ctx.toast(keputusan === "lulus" ? "Perkenan diberikan. Tindakan dilaksanakan." : "Permintaan ditolak.");
            window.TUAH.paparLaluan();
          } catch (e) { ctx.toast(e.message, true); }
        });
      });
    },
  };

  // ========================================================= Gerak
  const gerak = {
    tajuk: "Gerak",
    inggeris: "Automation Hub",
    async render(ctx) {
      const s = await ctx.api("/api/gerak/status");
      const senarai = s.arahan || [];
      const aktif = senarai.filter((a) => a.status === "aktif");
      return `
      <div class="grid-papan">
        <div class="stack">
          <section class="panel">
            <div class="panel-kepala">
              <h2>Sambungan GERAK</h2>
              <span class="meta">${s.token_ditetapkan ? "Token ditetapkan" : "Belum dikonfigurasi"}</span>
            </div>
            <div class="panel-isi">
              <div class="grid-2" style="gap:14px">
                <div><p class="label">Teras pelaksanaan</p><p class="halus" style="color:var(--gading)">n8n · GERAK-01 Intelligent Command Router</p></div>
                <div><p class="label">Webhook</p><p class="mono kecil" style="word-break:break-all">${ctx.esc(s.url)}</p></div>
                <div><p class="label">Token</p><p class="halus">${s.token_ditetapkan ? '<span class="pil selesai">ditetapkan</span>' : '<span class="pil lewat">tiada</span>'}</p></div>
                <div><p class="label">Had masa</p><p class="mono kecil">${ctx.esc(s.timeout_s)} s</p></div>
              </div>
              <div style="display:flex;gap:8px;margin-top:18px;flex-wrap:wrap;align-items:center">
                <button class="btn" id="gerak-semak" ${s.token_ditetapkan ? "" : "disabled"}>Semak Denyutan</button>
                <span class="kecil samar" id="gerak-semak-status">${s.semakan ? (s.semakan.ok ? "Semakan terakhir: berjaya" : "Semakan terakhir: gagal") : "Belum disemak dalam sesi ini"}</span>
              </div>
              <div id="gerak-semak-hasil" style="margin-top:14px">${s.semakan && !s.semakan.ok ? `<div class="notis bahaya"><strong>Denyutan gagal.</strong><br>${ctx.esc(s.semakan.mesej || "Sebab tidak dinyatakan")}${s.semakan.kod ? ` (kod ${ctx.esc(s.semakan.kod)})` : ""}</div>` : ""}</div>
              <p class="kecil samar" style="margin-top:14px">${ctx.esc(s.nota)}</p>
            </div>
          </section>

          <section class="panel">
            <div class="panel-kepala"><h2>Arahan Didaftarkan</h2><span class="meta">${aktif.length} aktif / ${senarai.length} jumlah</span></div>
            <div class="panel-isi rapat">
              <table class="jadual">
                <thead><tr><th>Arahan</th><th>Keterangan</th><th>Status</th><th></th></tr></thead>
                <tbody>
                ${senarai.map((a) => `
                  <tr>
                    <td class="mono kecil" style="white-space:nowrap">${ctx.esc(a.command)}</td>
                    <td class="kecil">${ctx.esc(a.keterangan)}</td>
                    <td><span class="pil ${a.status === "aktif" ? "selesai" : "rendah"}">${ctx.esc(a.status)}</span>
                        ${a.risiko === "perlu_perkenan" ? '<span class="pil lewat">perkenan</span>' : ""}</td>
                    <td style="text-align:right">
                      ${a.status === "aktif"
                        ? `<button class="btn btn-kecil" data-gerak="${ctx.esc(a.command)}" ${s.token_ditetapkan ? "" : "disabled"}>Jalankan</button>`
                        : ""}
                    </td>
                  </tr>`).join("")}
                </tbody>
              </table>
            </div>
          </section>

          <section class="panel">
            <div class="panel-kepala"><h2>Hasil Pelaksanaan</h2><span class="meta">Jawapan sebenar daripada n8n</span></div>
            <div class="panel-isi" id="gerak-hasil">
              ${kosong("Belum ada arahan dijalankan", "Jalankan gerak.ping untuk mengesahkan sambungan.")}
            </div>
          </section>
        </div>

        <div class="stack">
          <section class="panel">
            <div class="panel-kepala"><h2>Kontrak</h2><span class="meta">GERAK v1</span></div>
            <div class="panel-isi">
              <p class="label">Permintaan</p>
              <pre class="mono kecil" style="white-space:pre-wrap;color:var(--tinta-lembut);margin:0 0 14px">POST ${ctx.esc(s.url)}
x-tuah-token: &lt;token&gt;

{ "command": "gerak.ping",
  "params": {},
  "request_id": "…",
  "source": "hermes-web" }</pre>
              <p class="label">Jawapan</p>
              <pre class="mono kecil" style="white-space:pre-wrap;color:var(--tinta-lembut);margin:0">&#123; "ok": true, "kod": 200,
  "status": "ok",
  "command": "gerak.ping",
  "workflow": "GERAK-01",
  "masa_myt": "…",
  "hasil": &#123; … &#125; &#125;</pre>
            </div>
          </section>

          <section class="panel">
            <div class="panel-kepala"><h2>Persediaan</h2><span class="meta">Pemboleh ubah persekitaran</span></div>
            <div class="panel-isi">
              <ul class="halus kecil" style="padding-left:18px;line-height:1.9;margin:0 0 12px">
                <li><code>TUAH_N8N_BASE_URL</code> — hos n8n</li>
                <li><code>TUAH_N8N_WEBHOOK_PATH</code> — laluan webhook GERAK-01</li>
                <li><code>TUAH_N8N_TOKEN</code> — mesti sama dengan baris <code>webhook_token</code> dalam data table <code>TUAH_Gerak_Konfigurasi</code></li>
              </ul>
              <p class="kecil samar" style="margin:0">Nilai sebenar disimpan dalam <code>tuah-ai/.env</code> (diabaikan oleh git). TUAH tidak memaparkan token dalam antara muka.</p>
            </div>
          </section>
        </div>
      </div>`;
    },
    async selepas(root, ctx) {
      const kotak = root.querySelector("#gerak-hasil");
      const status = root.querySelector("#gerak-semak-status");
      const hasilSemak = root.querySelector("#gerak-semak-hasil");

      const tunjuk = (tajuk, data, ok) => {
        kotak.innerHTML = `
          <p class="label" style="margin-bottom:8px">${ctx.esc(tajuk)}</p>
          <pre class="mono kecil" style="white-space:pre-wrap;color:${ok ? "var(--gading)" : "var(--tinta-lembut)"};margin:0;max-height:340px;overflow:auto">${ctx.esc(JSON.stringify(data, null, 2))}</pre>`;
      };

      root.querySelector("#gerak-semak")?.addEventListener("click", async () => {
        status.textContent = "Menyemak…";
        try {
          const s = await ctx.api("/api/gerak/status?semak=1");
          const sem = s.semakan || {};
          status.textContent = "Semakan: " + (sem.ok ? "berjaya" : "gagal");
          hasilSemak.innerHTML = sem.ok
            ? `<div class="notis hijau"><strong>Sambungan sah.</strong><br>GERAK menjawab pada ${ctx.esc(sem.masa || "")}.</div>`
            : `<div class="notis bahaya"><strong>Denyutan gagal.</strong><br>${ctx.esc(sem.mesej || "Sebab tidak dinyatakan")}${sem.kod ? ` (kod ${ctx.esc(sem.kod)})` : ""}</div>`;
          tunjuk("Denyutan gerak.ping", sem, !!sem.ok);
        } catch (e) {
          status.textContent = "Semakan gagal";
          ctx.toast(e.message, true);
        }
      });

      root.querySelectorAll("[data-gerak]").forEach((b) => {
        b.addEventListener("click", async () => {
          const command = b.dataset.gerak;
          b.disabled = true;
          b.textContent = "Menghantar…";
          try {
            const hasil = await ctx.post("/api/gerak/arahan", { command, params: {} });
            if (hasil.status === "menunggu_perkenan") {
              ctx.toast(hasil.pesanan + " Sila luluskan dalam Benteng.");
              tunjuk(command + " — menunggu perkenan", hasil.perkenan, false);
            } else {
              ctx.toast(hasil.pesanan);
              tunjuk(command, hasil.hasil, hasil.status === "selesai");
            }
          } catch (e) {
            ctx.toast(e.message, true);
            tunjuk(command + " — gagal", { ralat: e.message }, false);
          } finally {
            b.disabled = false;
            b.textContent = "Jalankan";
          }
        });
      });
    },
  };

  // ================================================== Perbendaharaan
  const perbendaharaan = {
    tajuk: "Perbendaharaan",
    inggeris: "Finance",
    async render(ctx) {
      return `
      <div class="grid-papan">
        <section class="panel">
          <div class="panel-kepala"><h2>Senarai Pantau</h2><span class="meta">Belum dikonfigurasi</span></div>
          <div class="panel-isi">
            <p class="halus" style="max-width:62ch">Perbendaharaan memaparkan harga emas, mata wang dan senarai pantau hanya apabila
            penyedia harga yang sah disambungkan. TUAH tidak memaparkan harga anggaran atau harga lama tanpa tarikh.</p>
            <div class="notis bahaya" style="margin-top:16px">
              <strong>Tiada harga dipaparkan.</strong> Harga kewangan yang salah lebih merbahaya daripada harga yang tidak ada.
              Pemilik sistem mesti memilih penyedia dan menerima terma penggunaannya dahulu.
            </div>
            <p class="label" style="margin-top:20px">Cadangan penyedia</p>
            <ul class="halus kecil" style="padding-left:18px;line-height:1.9;margin:0">
              <li>Harga emas runcit Malaysia — penyedia tempatan berdaftar (contoh: harga jualan/belian balik peniaga emas).</li>
              <li>Kadar tukaran mata wang — API bank pusat atau penyedia berbayar dengan had kadar.</li>
              <li>Setiap harga mesti membawa tanda masa dan sumber dalam paparan.</li>
            </ul>
          </div>
        </section>
        <section class="panel">
          <div class="panel-kepala"><h2>Prinsip Syariah</h2><span class="meta">Nota</span></div>
          <div class="panel-isi">
            <p class="halus">Modul ini hanya alat maklumat. Ia tidak mengeluarkan fatwa dan tidak mengesyorkan instrumen kewangan.
            Sebarang keputusan pelaburan kekal pada Tuan, dengan rujukan kepada penasihat bertauliah.</p>
          </div>
        </section>
      </div>`;
    },
  };

  // ==================================================== Balai Bicara
  const balaiBicara = {
    tajuk: "Balai Bicara",
    inggeris: "Voice Assistant",
    async render(ctx) {
      const tetapan = await ctx.api("/api/tetapan");
      const stt = window.Suara && window.Suara.sokonganSTT;
      const tts = window.Suara && window.Suara.sokonganTTS;
      const melayu = window.Suara ? window.Suara.suaraMelayu() : [];
      const semua = window.Suara ? window.Suara.semuaSuara() : [];
      return `
      <div class="grid-papan">
        <div class="stack">
          <section class="panel">
            <div class="panel-kepala"><h2>Keupayaan Suara</h2><span class="meta">Web Speech API</span></div>
            <div class="panel-isi">
              <table class="jadual"><tbody>
                <tr><td>Pengecaman suara (STT)</td><td style="text-align:right"><span class="pil ${stt ? "selesai" : "lewat"}">${stt ? "tersedia" : "tidak disokong"}</span></td></tr>
                <tr><td>Sintesis suara (TTS)</td><td style="text-align:right"><span class="pil ${tts ? "selesai" : "lewat"}">${tts ? "tersedia" : "tidak disokong"}</span></td></tr>
                <tr><td>Suara Bahasa Melayu (ms-MY) dipasang</td><td style="text-align:right"><span class="pil ${melayu.length ? "selesai" : "lewat"}">${melayu.length ? melayu.length + " suara" : "tiada"}</span></td></tr>
                <tr><td>Jumlah suara sistem</td><td class="mono" style="text-align:right">${semua.length}</td></tr>
              </tbody></table>
              ${melayu.length ? "" : `<div class="notis" style="margin-top:14px"><strong>Tiada suara Bahasa Melayu dikesan.</strong>
                TUAH akan menggunakan suara sistem terdekat, dan sebutan istilah Melayu mungkin tidak tepat.
                Pasang pakej suara Bahasa Melayu dalam tetapan Windows (Masa &amp; Bahasa → Pertuturan) untuk hasil terbaik.</div>`}
              <p class="kecil samar" style="margin-top:14px">Sintesis menggunakan suara sistem yang berlesen dengan OS. TUAH tidak meniru suara individu sebenar.</p>
            </div>
          </section>

          <section class="panel">
            <div class="panel-kepala"><h2>Kebenaran Mikrofon</h2><span class="meta">Kawalan Tuan</span></div>
            <div class="panel-isi">
              <div class="grid-2">
                <div class="medan">
                  <label for="v-frasa">Frasa jaga</label>
                  <input id="v-frasa" type="text" value="${esc(tetapan.frasa_jaga)}" maxlength="40">
                </div>
                <div class="medan">
                  <label for="v-kadar">Kadar tutur (<span id="v-kadar-nilai">${esc(tetapan.kadar_suara)}</span>×)</label>
                  <input id="v-kadar" type="number" min="0.6" max="1.6" step="0.05" value="${esc(tetapan.kadar_suara)}">
                </div>
              </div>
              <div class="toggle" style="margin:16px 0">
                <input type="checkbox" id="v-berterusan" ${tetapan.mikrofon_berterusan === "true" ? "checked" : ""}>
                <label for="v-berterusan" class="halus" style="margin:0">Benarkan pemantauan mikrofon berterusan (wake phrase)</label>
              </div>
              <div style="display:flex;gap:8px;flex-wrap:wrap">
                <button class="btn" id="v-mula">Mula Dengar</button>
                <button class="btn" id="v-henti">Henti</button>
                <button class="btn" id="v-uji">Uji Suara</button>
              </div>
              <div class="notis" style="margin-top:16px"><strong>Mikrofon tidak dihidupkan secara automatik.</strong>
                Pemantauan berterusan hanya bermula selepas Tuan menekan butang dan memberi kebenaran pelayar.
                Hentikan bila-bila masa dengan butang Henti.</div>
            </div>
          </section>
        </div>

        <section class="panel">
          <div class="panel-kepala"><h2>Frasa &amp; Contoh</h2><span class="meta">Adab suara</span></div>
          <div class="panel-isi">
            <p class="label">Frasa jaga dibenarkan</p>
            <ul class="halus" style="padding-left:18px;line-height:2;margin:0 0 16px">
              <li>“Hey TUAH”</li><li>“Salam, TUAH”</li><li>“TUAH, bersedia”</li>
            </ul>
            <p class="label">Contoh perintah</p>
            <ul class="halus" style="padding-left:18px;line-height:2;margin:0 0 16px">
              <li>“TUAH, apa taklimat hari ini?”</li>
              <li>“TUAH, senaraikan amanah yang belum selesai.”</li>
              <li>“TUAH, baca nota Khazanah tentang FYP.”</li>
            </ul>
            <p class="kecil samar">Frasa jaga dan kadar tutur disimpan melalui permintaan perkenan dalam Benteng.</p>
            <button class="btn btn-utama" id="v-simpan" style="margin-top:16px">Simpan Tetapan Suara</button>
          </div>
        </section>
      </div>`;
    },
    async selepas(root, ctx) {
      const frasa = root.querySelector("#v-frasa");
      const kadar = root.querySelector("#v-kadar");
      const nilai = root.querySelector("#v-kadar-nilai");
      const berterusan = root.querySelector("#v-berterusan");
      kadar.addEventListener("input", () => { nilai.textContent = kadar.value; });
      if (window.Suara) window.Suara.setKadar(kadar.value);

      root.querySelector("#v-mula").addEventListener("click", async () => {
        if (!window.Suara) return;
        if (berterusan.checked && !confirm("TUAH akan mendengar secara berterusan sehingga dihentikan. Teruskan?")) return;
        window.Suara.setFrasaJaga(frasa.value, berterusan.checked);
        window.Suara.onTeks = async (teks, k) => {
          const f = (k && k.jaga ? k.jaga : frasa.value).toLowerCase().trim();
          let ayat = teks;
          if (f && teks.toLowerCase().startsWith(f)) ayat = teks.slice(f.length).replace(/^[,.\s]+/, "");
          if (!ayat) return;
          ctx.toast("TUAH mendengar: " + ayat);
          try {
            const hasil = await ctx.post("/api/warkah", { mesej: ayat });
            window.Suara.sebut(hasil.balasan);
            if (hasil.status !== "selesai") ctx.toast(hasil.balasan, true);
          } catch (e) { ctx.toast(e.message, true); }
        };
        const h = await window.Suara.mulaDengar();
        ctx.toast(h.ok ? "TUAH mendengar. Sila bertutur." : h.sebab, !h.ok);
      });

      root.querySelector("#v-henti").addEventListener("click", () => {
        if (window.Suara) window.Suara.hentiDengar();
        ctx.toast("Mikrofon dimatikan.");
      });

      root.querySelector("#v-uji").addEventListener("click", () => {
        if (window.Suara) window.Suara.sebut("Salam sejahtera, Tuan. TUAH bersedia untuk berkhidmat.");
      });

      root.querySelector("#v-simpan").addEventListener("click", async () => {
        try {
          const hasil = await ctx.post("/api/tindakan", {
            tindakan: "tetapan.kemas",
            muatan: { tetapan: { frasa_jaga: frasa.value.trim(), kadar_suara: kadar.value, mikrofon_berterusan: berterusan.checked } },
          });
          if (hasil.status === "menunggu_perkenan") ctx.toast(hasil.pesanan + " Sila luluskan dalam Benteng.");
          else ctx.toast("Tetapan suara disimpan.");
        } catch (e) { ctx.toast(e.message, true); }
      });
    },
  };

  // ========================================================= Siaga
  const siaga = {
    tajuk: "Siaga",
    inggeris: "System Monitor",
    async render(ctx) {
      const [s, kesihatan] = await Promise.all([ctx.api("/api/siaga"), ctx.api("/api/kesihatan")]);
      const bar = (label, peratus, nota) => `
        <div style="margin-bottom:16px">
          <div style="display:flex;justify-content:space-between"><span class="label" style="margin:0">${esc(label)}</span><span class="mono kecil">${peratus == null ? "—" : esc(peratus) + "%"}</span></div>
          <div class="meter"><span style="width:${peratus == null ? 0 : Math.min(100, peratus)}%"></span></div>
          <p class="kecil samar" style="margin:4px 0 0">${esc(nota || "")}</p>
        </div>`;
      return `
      <div class="grid-papan">
        <section class="panel">
          <div class="panel-kepala"><h2>Kesihatan Hos</h2><span class="meta">${esc(s.sistem)}</span></div>
          <div class="panel-isi">
            ${s.psutil ? `
              ${bar("Penggunaan CPU", s.cpu_peratus, "psutil, sampel 0.2 saat")}
              ${bar("Penggunaan RAM", s.ram_peratus, s.ram_tersedia_gb + " GB tersedia")}
              ${bar("Cakera sistem", s.cakera_peratus, s.cakera_bebas_gb + " GB bebas")}
            ` : `<div class="notis"><strong>psutil tidak dipasang.</strong> Metrik CPU/RAM/cakera tidak tersedia.
                 Pasang dengan <code>uv pip install psutil</code>.</div>`}
            <table class="jadual" style="margin-top:8px"><tbody>
              <tr><td>Hos</td><td class="mono" style="text-align:right">${esc(s.hos)}</td></tr>
              <tr><td>Python</td><td class="mono" style="text-align:right">${esc(s.python)}</td></tr>
              <tr><td>Proses</td><td class="mono" style="text-align:right">${esc(s.proses ?? "—")}</td></tr>
              <tr><td>But sistem</td><td class="mono" style="text-align:right">${s.but_dalam_s ? Math.floor(s.but_dalam_s / 3600) + " jam" : "—"}</td></tr>
            </tbody></table>
          </div>
        </section>
        <section class="panel">
          <div class="panel-kepala"><h2>Perkhidmatan TUAH</h2><span class="meta">v${esc(kesihatan.versi)}</span></div>
          <div class="panel-isi">
            <table class="jadual"><tbody>
              <tr><td>API</td><td style="text-align:right"><span class="pil selesai">sihat</span></td></tr>
              <tr><td>Masa pelayan</td><td class="mono" style="text-align:right">${esc(Math.floor(kesihatan.masa_pelayan))} s</td></tr>
              <tr><td>Masa Malaysia</td><td class="mono" style="text-align:right">${esc(kesihatan.masa_myt.replace("T", " "))}</td></tr>
              <tr><td>Warkah (model bahasa)</td><td style="text-align:right"><span class="pil ${kesihatan.warkah.sedia ? "selesai" : "lewat"}">${kesihatan.warkah.sedia ? "sedia" : "belum dikonfigurasi"}</span></td></tr>
              <tr><td>Keadaan Nadi</td><td style="text-align:right"><span class="pil">${esc(kesihatan.keadaan.label)}</span></td></tr>
            </tbody></table>
            <p class="kecil samar" style="margin-top:12px">${esc(kesihatan.warkah.nota)}</p>
          </div>
        </section>
      </div>`;
    },
  };

  // ========================================================= Istiadat
  const istiadat = {
    tajuk: "Istiadat",
    inggeris: "Settings",
    async render(ctx) {
      const t = await ctx.api("/api/tetapan");
      return `
      <div class="grid-papan">
        <section class="panel">
          <div class="panel-kepala"><h2>Istiadat</h2><span class="meta">Perubahan melalui perkenan</span></div>
          <div class="panel-isi">
            <form class="borang" id="borang-tetapan">
              <div class="baris-medan">
                <div class="medan"><label for="s-panggilan">Sapaan kepada Tuan</label>
                  <input id="s-panggilan" type="text" maxlength="40" value="${esc(t.panggilan)}"></div>
                <div class="medan"><label for="s-bahasa">Bahasa lalai</label>
                  <select id="s-bahasa"><option value="ms" ${t.bahasa === "ms" ? "selected" : ""}>Bahasa Melayu Malaysia</option>
                  <option value="en" ${t.bahasa === "en" ? "selected" : ""}>English</option></select></div>
              </div>
              <div class="baris-medan">
                <div class="medan"><label for="s-waktu">Waktu Taklimat Wawasan</label>
                  <input id="s-waktu" type="time" value="${esc(t.waktu_taklimat)}"></div>
                <div class="medan"><label for="s-zon">Zon waktu</label>
                  <input id="s-zon" type="text" value="${esc(t.zon_waktu)}" readonly></div>
              </div>
              <div class="toggle"><input type="checkbox" id="s-peribahasa" ${t.peribahasa_harian === "true" ? "checked" : ""}>
                <label for="s-peribahasa" class="halus" style="margin:0">Sertakan peribahasa harian dalam Taklimat Wawasan</label></div>
              <div class="toggle"><input type="checkbox" id="s-cuaca" ${t.cuaca_aktif !== "false" ? "checked" : ""}>
                <label for="s-cuaca" class="halus" style="margin:0">Ambil cuaca sebenar daripada Open-Meteo</label></div>
              <button class="btn btn-utama" type="submit">Mohon Perkenan Simpan</button>
            </form>
          </div>
        </section>
        <section class="panel">
          <div class="panel-kepala"><h2>Identiti Sistem</h2><span class="meta">Brand</span></div>
          <div class="panel-isi">
            <p class="sederhana">TUAH AI</p>
            <p class="halus" style="margin:4px 0 14px">${esc(ctx.identiti.nama_sistem)} — ${esc(ctx.identiti.identiti_budaya)}</p>
            <p class="moto" style="font-size:13px">${esc(ctx.identiti.moto)}</p>
            <p class="kecil samar">${esc(ctx.identiti.slogan)}</p>
            <div class="grid-2" style="margin-top:16px;gap:10px">
              ${ctx.identiti.akronim.map((a) => `<div><span class="mono emas">${esc(a.huruf)}</span> <span class="halus kecil">${esc(a.kata)}</span></div>`).join("")}
            </div>
            <p class="kecil samar" style="margin-top:16px">Versi ${esc(ctx.identiti.versi)} · Bahasa lalai: ${esc(t.bahasa)}</p>
          </div>
        </section>
      </div>`;
    },
    async selepas(root, ctx) {
      root.querySelector("#borang-tetapan").addEventListener("submit", async (ev) => {
        ev.preventDefault();
        try {
          const hasil = await ctx.post("/api/tindakan", {
            tindakan: "tetapan.kemas",
            muatan: {
              tetapan: {
                panggilan: root.querySelector("#s-panggilan").value.trim() || "Tuan",
                bahasa: root.querySelector("#s-bahasa").value,
                waktu_taklimat: root.querySelector("#s-waktu").value,
                peribahasa_harian: root.querySelector("#s-peribahasa").checked,
                cuaca_aktif: root.querySelector("#s-cuaca").checked,
              },
            },
          });
          if (hasil.status === "menunggu_perkenan") ctx.toast(hasil.pesanan + " Sila luluskan dalam Benteng.");
          else ctx.toast("Istiadat dikemas kini.");
        } catch (e) { ctx.toast(e.message, true); }
      });
    },
  };

  // ======================================================= Ibadah — utiliti
  const IBADAH_KOORD = "tuah.ibadah.koordinat";
  const IBADAH_ZON = "tuah.ibadah.zon";
  const IBADAH_GPS = "tuah.ibadah.gps";
  const IBADAH_SIMPANAN = "tuah.doa.simpanan";
  const DOA_INGAT = new Map();
  let DOA_AWAL = [];

  function bacaStoran(storan, kunci) {
    try {
      const teks = storan.getItem(kunci);
      return teks ? JSON.parse(teks) : null;
    } catch (e) {
      return null;
    }
  }

  function tulisStoran(storan, kunci, nilai) {
    try {
      storan.setItem(kunci, JSON.stringify(nilai));
      return true;
    } catch (e) {
      return false;
    }
  }

  // Koordinat hanya disimpan dalam sesi (sessionStorage) dan luput selepas
  // 30 minit — ia tidak ditulis ke pangkalan data pelayan.
  function koordinatSesi() {
    const k = bacaStoran(window.sessionStorage, IBADAH_KOORD);
    if (!k || typeof k.lat !== "number" || typeof k.lon !== "number") return null;
    if (!isFinite(k.lat) || !isFinite(k.lon)) return null;
    if (Date.now() - (k.ts || 0) > 30 * 60 * 1000) return null;
    return k;
  }

  function simpanKoordinat(lat, lon, ketepatan) {
    tulisStoran(window.sessionStorage, IBADAH_KOORD, {
      lat: Number(lat.toFixed(6)),
      lon: Number(lon.toFixed(6)),
      ketepatan: ketepatan || null,
      ts: Date.now(),
    });
  }

  function lupakanKoordinat() {
    try {
      window.sessionStorage.removeItem(IBADAH_KOORD);
      window.sessionStorage.removeItem(IBADAH_GPS);
    } catch (e) { /* storan dihalang */ }
  }

  function zonPilihan() {
    try {
      return window.localStorage.getItem(IBADAH_ZON) || null;
    } catch (e) {
      return null;
    }
  }

  function simpanZon(kod) {
    try { window.localStorage.setItem(IBADAH_ZON, kod); } catch (e) { /* dihalang */ }
  }

  function lupakanZon() {
    try { window.localStorage.removeItem(IBADAH_ZON); } catch (e) { /* dihalang */ }
  }

  function mesejRalat(e) {
    const d = e && e.data && e.data.detail;
    if (d && typeof d === "object" && d.mesej) return d.mesej;
    if (typeof d === "string") return d;
    return (e && e.message) || "Ralat tidak diketahui.";
  }

  function mintaGps() {
    return new Promise((resolve, reject) => {
      if (!navigator.geolocation) {
        reject(new Error("Pelayar ini tidak menyokong geolokasi."));
        return;
      }
      navigator.geolocation.getCurrentPosition(
        (pos) => resolve({
          lat: pos.coords.latitude,
          lon: pos.coords.longitude,
          ketepatan: Math.round(pos.coords.accuracy || 0),
        }),
        (err) => {
          const mesej = err && err.code === 1 ? "Kebenaran lokasi ditolak. Pilih zon secara manual."
            : err && err.code === 2 ? "Lokasi tidak dapat ditentukan. Pilih zon secara manual."
              : "Permintaan lokasi tamat masa. Pilih zon secara manual.";
          reject(new Error(mesej));
        },
        { enableHighAccuracy: false, timeout: 10000, maximumAge: 5 * 60 * 1000 }
      );
    });
  }

  // Satu permintaan GPS automatik sahaja setiap sesi — selepas ditolak, TUAH
  // tidak mengganggu lagi sehingga Tuan menekan butang "Kesan lokasi".
  async function cubaKoordinatSekali() {
    const sedia = koordinatSesi();
    if (sedia) return sedia;
    let sudah = false;
    try { sudah = window.sessionStorage.getItem(IBADAH_GPS) === "1"; } catch (e) { /* dihalang */ }
    if (sudah) return null;
    try { window.sessionStorage.setItem(IBADAH_GPS, "1"); } catch (e) { /* dihalang */ }
    try {
      const g = await mintaGps();
      simpanKoordinat(g.lat, g.lon, g.ketepatan);
      return koordinatSesi();
    } catch (e) {
      return null;
    }
  }

  function saatKeTeks(s) {
    if (s == null || !isFinite(s)) return "--:--:--";
    s = Math.max(0, Math.floor(s));
    const j = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const d = s % 60;
    return [j, m, d].map((n) => String(n).padStart(2, "0")).join(":");
  }

  function dedikasiSaat(el, baki) {
    let tinggal = baki;
    const mula = Date.now();
    el.textContent = saatKeTeks(tinggal);
    const jam = setInterval(() => {
      if (!document.body.contains(el)) { clearInterval(jam); return; }
      tinggal = baki - (Date.now() - mula) / 1000;
      el.textContent = saatKeTeks(tinggal);
      if (tinggal <= 0) {
        clearInterval(jam);
        window.TUAH.paparLaluan();
      }
    }, 1000);
  }

  function pilihanZon(lokasi, dipilih) {
    if (!lokasi || !Array.isArray(lokasi.zon)) return "";
    const negeri = new Map();
    lokasi.zon.forEach((z) => {
      if (!negeri.has(z.negeri)) negeri.set(z.negeri, []);
      negeri.get(z.negeri).push(z);
    });
    const kosong = dipilih ? "" : '<option value="">— Pilih zon —</option>';
    return kosong + [...negeri.entries()].map(([nama, senarai]) =>
      `<optgroup label="${esc(nama)}">${senarai.map((z) =>
        `<option value="${esc(z.kod)}"${z.kod === dipilih ? " selected" : ""}>${esc(z.kod)} — ${esc((z.lokasi || []).join(", "))}</option>`
      ).join("")}</optgroup>`
    ).join("");
  }

  function gagalIbadah(mesej, butiran) {
    return `<div class="panel"><div class="panel-isi">
      <div class="notis bahaya"><strong>Sumber tidak dapat dihubungi.</strong><br>${esc(mesej)}
      ${butiran ? `<br><span class="kecil samar">${esc(butiran)}</span>` : ""}</div>
      <p class="halus" style="margin-top:14px">TUAH tidak memaparkan waktu atau teks contoh apabila sumber sebenar gagal.</p>
      <button class="btn" style="margin-top:14px" onclick="window.TUAH.paparLaluan()">Cuba lagi</button>
    </div></div>`;
  }

  // ==================================================== Ibadah — Waktu Solat
  const waktuSolat = {
    tajuk: "Waktu Solat",
    inggeris: "Prayer Times",
    async render(ctx) {
      const koordinat = await cubaKoordinatSekali();
      const zon = zonPilihan();
      let lokasi = null;
      try {
        lokasi = await ctx.api("/api/ibadah/lokasi");
      } catch (e) {
        lokasi = null;
      }

      let data = null;
      let ralat = null;
      let param = null;
      if (koordinat) param = `latitude=${koordinat.lat}&longitude=${koordinat.lon}`;
      else if (zon) param = `zon=${encodeURIComponent(zon)}`;

      if (param) {
        try {
          data = await ctx.api(`/api/ibadah/waktu-solat?${param}`);
        } catch (e) {
          ralat = e;
        }
      }

      const pemilih = `
        <div class="panel-isi">
          <form class="borang" id="borang-zon">
            <div class="medan">
              <label for="pilih-zon">Zon waktu solat (JAKIM)</label>
              <select id="pilih-zon" ${lokasi ? "" : "disabled"}>
                ${lokasi ? pilihanZon(lokasi, data ? data.zon : zon) : '<option>Senarai zon tidak tersedia</option>'}
              </select>
            </div>
            <div class="baris-medan">
              <button class="btn" type="submit" ${lokasi ? "" : "disabled"}>Guna zon ini</button>
              <button class="btn" type="button" id="kesan-gps">Kesan lokasi GPS</button>
            </div>
          </form>
          <p class="kecil samar" style="margin:12px 0 0">
            ${koordinat
              ? `Koordinat sesi: ${esc(koordinat.lat)}, ${esc(koordinat.lon)}${koordinat.ketepatan ? ` (±${esc(koordinat.ketepatan)} m)` : ""}. Disimpan dalam sesi ini sahaja.`
              : "Tiada koordinat GPS dalam sesi ini. Permintaan lokasi tidak diulang secara automatik."}
          </p>
        </div>`;

      if (!param || (!data && ralat)) {
        const sebab = ralat ? mesejRalat(ralat)
          : "Kebenaran lokasi tidak diberikan dan tiada zon dipilih.";
        return `
        <div class="grid-papan">
          <section class="panel">
            <div class="panel-kepala"><h2>Waktu Solat</h2><span class="meta">JAKIM · solat.my</span></div>
            <div class="panel-isi">
              <div class="notis"><strong>Zon diperlukan.</strong><br>${esc(sebab)}
                <br><span class="kecil">Pilih zon di sebelah, atau benarkan akses lokasi pada pelayar.</span></div>
              <p class="halus" style="margin-top:16px">TUAH tidak menganggap Kuala Lumpur sebagai lokasi kekal.
              Waktu solat hanya dipaparkan selepas zon sebenar diketahui.</p>
            </div>
          </section>
          <section class="panel">
            <div class="panel-kepala"><h2>Lokasi &amp; Zon</h2><span class="meta">60 zon JAKIM</span></div>
            ${pemilih}
          </section>
        </div>`;
      }

      const seterus = data.seterusnya || {};
      const kini = data.kini;
      const baris = data.solat.map((s) => {
        const kelas = ["solat-baris"];
        if (!s.wajib) kelas.push("bukan-fardu");
        if (seterus.kunci === s.kunci) kelas.push("seterusnya");
        if (kini && kini.kunci === s.kunci) kelas.push("kini");
        return `<li class="${kelas.join(" ")}">
          <span class="solat-nama">${esc(s.nama)}${s.wajib ? "" : '<span class="tanda-fasa">bukan fardu</span>'}</span>
          <span class="solat-masa mono">${esc(s.masa || "--:--")}</span>
        </li>`;
      }).join("");

      return `
      <div class="grid-papan" data-param="${esc(param)}" data-zon="${esc(data.zon)}" data-tarikh="${esc(data.tarikh)}">
        <div class="stack">
          <section class="panel ibadah-hero">
            <div class="panel-kepala">
              <h2>Waktu Solat</h2>
              <span class="meta">${esc(data.sumber.data)} · ${esc(data.sumber.nama)}</span>
            </div>
            <div class="panel-isi">
              <p class="label">${esc(data.tarikh_paparan)}${data.hijri ? ` · Hijri ${esc(data.hijri)}` : ""}</p>
              <div class="ibadah-lokasi">
                <strong>${esc(data.lokasi || data.zon)}</strong>
                <span>Zon ${esc(data.zon)}${data.negeri ? ` · ${esc(data.negeri)}` : ""}${data.jarak_km != null ? ` · ${esc(data.jarak_km)} km` : ""}</span>
              </div>

              <div class="kira">
                <div>
                  <p class="label">Solat seterusnya</p>
                  <p class="kira-nama">${esc(seterus.nama || "—")}${seterus.esok ? " (esok)" : ""}</p>
                  <p class="halus">${seterus.masa ? `pada ${esc(seterus.masa)}${seterus.esok ? " esok" : ""}` : (seterus.nota || "Jadual esok belum tersedia.")}</p>
                </div>
                <div class="kira-angka">
                  <p class="label">Baki masa</p>
                  <p class="kira-masa mono" id="kira-masa" ${seterus.baki_saat != null ? `data-baki="${esc(seterus.baki_saat)}"` : ""}>${seterus.baki_saat != null ? saatKeTeks(seterus.baki_saat) : "--:--:--"}</p>
                </div>
              </div>

              ${kini ? `<p class="kecil samar" style="margin:0 0 6px">Sedang berlangsung: <span class="emas">${esc(kini.nama)}</span> (${esc(kini.masa)})</p>` : ""}

              <ul class="solat-senarai">${baris}</ul>

              <div class="ibadah-kaki">
                <span class="kecil samar">Imsak ${esc((data.tambahan.imsak || {}).masa || "—")} · Dhuha ${esc((data.tambahan.dhuha || {}).masa || "—")} · Sumber ${esc(data.sumber.nama)}</span>
                <button class="btn btn-kecil" id="segarkan-solat">Segarkan</button>
              </div>
            </div>
          </section>

          <section class="panel">
            <div class="panel-kepala"><h2>Jadual Bulanan</h2><span class="meta">${esc(data.zon)}</span></div>
            <div class="panel-isi">
              <div class="baris-medan">
                <div class="medan">
                  <label for="pilih-bulan">Bulan</label>
                  <select id="pilih-bulan">
                    ${["Januari","Februari","Mac","April","Mei","Jun","Julai","Ogos","September","Oktober","November","Disember"]
                      .map((n, i) => `<option value="${i + 1}"${Number(data.tarikh.slice(5, 7)) === i + 1 ? " selected" : ""}>${n}</option>`).join("")}
                  </select>
                </div>
                <div class="medan">
                  <label>&nbsp;</label>
                  <button class="btn" id="muat-bulan">Muat jadual</button>
                </div>
              </div>
              <div id="bulan-slot" style="margin-top:14px"></div>
            </div>
          </section>
        </div>

        <div class="stack">
          <section class="panel">
            <div class="panel-kepala"><h2>Lokasi &amp; Zon</h2><span class="meta">${data.mod === "gps" ? "GPS" : "Manual"}</span></div>
            ${pemilih}
          </section>
          <section class="panel">
            <div class="panel-kepala"><h2>Adab &amp; Nota</h2><span class="meta">Ketelusan data</span></div>
            <div class="panel-isi">
              <p class="halus" style="line-height:1.65">${esc(data.nota)}</p>
              <p class="halus kecil" style="margin-top:12px">Waktu solat diambil terus daripada solat.my (data JAKIM e-Solat).
              TUAH tidak mengira semula waktu solat dan tidak menyimpan koordinat Tuan pada pelayan.</p>
              <p class="label" style="margin-top:16px">Had</p>
              <ul class="halus kecil" style="padding-left:16px;line-height:1.8;margin:0">
                <li>Jadual bulanan hanya untuk tahun semasa (had API solat.my).</li>
                <li>GPS memerlukan HTTPS atau localhost.</li>
                <li>Jika zon salah dipilih, waktu mungkin berbeza beberapa minit.</li>
              </ul>
            </div>
          </section>
        </div>
      </div>`;
    },

    async selepas(root, ctx) {
      // `root` ialah bekas #pandangan; konfigurasi ada pada grid dalamannya.
      const papan = root.querySelector("[data-param]") || root;
      const param = papan.dataset.param;
      const zon = papan.dataset.zon;
      const tarikh = papan.dataset.tarikh;

      const kiraEl = root.querySelector("#kira-masa");
      if (kiraEl && kiraEl.dataset.baki) dedikasiSaat(kiraEl, Number(kiraEl.dataset.baki));

      const borang = root.querySelector("#borang-zon");
      if (borang) {
        borang.addEventListener("submit", (ev) => {
          ev.preventDefault();
          const pilih = root.querySelector("#pilih-zon");
          if (!pilih || !pilih.value) {
            ctx.toast("Pilih zon terlebih dahulu.", true);
            return;
          }
          simpanZon(pilih.value);
          lupakanKoordinat();
          ctx.toast("Zon " + pilih.value + " disimpan.");
          window.TUAH.paparLaluan();
        });
      }

      const gps = root.querySelector("#kesan-gps");
      if (gps) {
        gps.addEventListener("click", async () => {
          gps.disabled = true;
          const asal = gps.textContent;
          gps.textContent = "Mengesan…";
          try {
            const g = await mintaGps();
            simpanKoordinat(g.lat, g.lon, g.ketepatan);
            lupakanZon();
            window.TUAH.paparLaluan();
          } catch (e) {
            ctx.toast(e.message, true);
            gps.disabled = false;
            gps.textContent = asal;
          }
        });
      }

      const segar = root.querySelector("#segarkan-solat");
      if (segar) {
        segar.addEventListener("click", async () => {
          if (!param) return;
          segar.disabled = true;
          segar.textContent = "Menyegarkan…";
          try {
            await ctx.api(`/api/ibadah/waktu-solat?${param}&segarkan=1`);
            ctx.toast("Waktu solat disegarkan daripada solat.my.");
            window.TUAH.paparLaluan();
          } catch (e) {
            ctx.toast(mesejRalat(e), true);
            segar.disabled = false;
            segar.textContent = "Segarkan";
          }
        });
      }

      const muatBulan = root.querySelector("#muat-bulan");
      if (muatBulan) {
        muatBulan.addEventListener("click", async () => {
          const slot = root.querySelector("#bulan-slot");
          const bulan = Number(root.querySelector("#pilih-bulan").value);
          if (!zon || !slot) return;
          muatBulan.disabled = true;
          slot.innerHTML = '<div class="memuat" style="padding:18px 0">Memuatkan jadual bulanan…</div>';
          try {
            const d = await ctx.api(`/api/ibadah/waktu-solat/bulanan?zon=${encodeURIComponent(zon)}&bulan=${bulan}`);
            slot.innerHTML = `<p class="label">${esc(d.nama_bulan)} ${esc(d.tahun)} · ${esc(d.zon)}</p>
              <div class="jadual-bekas">
                <table class="jadual">
                  <thead><tr><th>Tarikh</th><th>Hijri</th><th>Subuh</th><th>Syuruk</th><th>Zohor</th><th>Asar</th><th>Maghrib</th><th>Isyak</th></tr></thead>
                  <tbody>${d.hari.map((h) => `<tr${h.tarikh === tarikh ? ' class="baris-hari-ini"' : ""}>
                    <td>${esc(h.paparan.split(", ").slice(0, 2).join(", "))}</td>
                    <td class="mono kecil">${esc(h.hijri || "—")}</td>
                    <td class="mono">${esc(h.subuh || "—")}</td>
                    <td class="mono samar">${esc(h.syuruk || "—")}</td>
                    <td class="mono">${esc(h.zohor || "—")}</td>
                    <td class="mono">${esc(h.asar || "—")}</td>
                    <td class="mono">${esc(h.maghrib || "—")}</td>
                    <td class="mono">${esc(h.isyak || "—")}</td>
                  </tr>`).join("")}</tbody>
                </table>
              </div>
              <p class="kecil samar" style="margin-top:10px">${esc(d.nota)}</p>`;
          } catch (e) {
            slot.innerHTML = `<div class="notis bahaya"><strong>Jadual tidak dapat dimuatkan.</strong><br>${esc(mesejRalat(e))}</div>`;
          } finally {
            muatBulan.disabled = false;
          }
        });
      }
    },
  };

  // ========================================================= Ibadah — Kiblat
  const kiblat = {
    tajuk: "Kiblat",
    inggeris: "Qibla Compass",
    async render(ctx) {
      let koordinat = koordinatSesi();
      let zon = zonPilihan();
      let lokasi = null;
      let asal = koordinat ? "GPS sesi" : null;

      if (!koordinat && zon) {
        try {
          lokasi = await ctx.api("/api/ibadah/lokasi");
          const z = lokasi.zon.find((x) => x.kod === zon);
          if (z && z.lat != null && z.lon != null) {
            koordinat = { lat: z.lat, lon: z.lon, ketepatan: null };
            asal = "Pusat zon " + zon;
          }
        } catch (e) { /* pemilih akan dipaparkan */ }
      }

      if (!koordinat) {
        koordinat = await cubaKoordinatSekali();
        if (koordinat) asal = asal || "GPS sesi";
      }

      if (!lokasi) {
        try { lokasi = await ctx.api("/api/ibadah/lokasi"); } catch (e) { lokasi = null; }
      }

      let data = null;
      let ralat = null;
      if (koordinat) {
        try {
          data = await ctx.api(`/api/ibadah/kiblat?latitude=${koordinat.lat}&longitude=${koordinat.lon}`);
        } catch (e) {
          ralat = e;
        }
      }

      const pemilih = `
        <div class="panel-isi">
          <form class="borang" id="borang-zon-kiblat">
            <div class="medan">
              <label for="pilih-zon-kiblat">Zon waktu solat</label>
              <select id="pilih-zon-kiblat" ${lokasi ? "" : "disabled"}>
                ${lokasi ? pilihanZon(lokasi, zon) : '<option>Senarai zon tidak tersedia</option>'}
              </select>
            </div>
            <button class="btn" type="submit" ${lokasi ? "" : "disabled"}>Guna koordinat pusat zon</button>
          </form>
          <button class="btn" style="margin-top:10px;width:100%" id="kesan-gps-kiblat">Kesan lokasi GPS</button>
          <p class="kecil samar" style="margin:12px 0 0">Koordinat pusat zon hanyalah anggaran; arah kiblat berubah kira-kira 0.5° bagi setiap 50 km.</p>
        </div>`;

      if (!koordinat) {
        return `
        <div class="grid-papan">
          <section class="panel">
            <div class="panel-kepala"><h2>Kiblat</h2><span class="meta">AlAdhan</span></div>
            <div class="panel-isi">
              <div class="notis"><strong>Koordinat diperlukan.</strong><br>
                ${ralat ? esc(mesejRalat(ralat)) : "Kebenaran lokasi tidak diberikan dan tiada zon dipilih."}</div>
              <p class="halus" style="margin-top:14px">Bearing kiblat dikira daripada latitud dan longitud sebenar.
              Pilih zon sebagai anggaran, atau aktifkan GPS.</p>
            </div>
          </section>
          <section class="panel">
            <div class="panel-kepala"><h2>Lokasi</h2><span class="meta">Pilihan manual</span></div>
            ${pemilih}
          </section>
        </div>`;
      }

      if (!data) return gagalIbadah(mesejRalat(ralat));

      const bearing = Number(data.arah);
      const tanda = [];
      for (let i = 0; i < 72; i += 1) {
        const besar = i % 9 === 0;
        tanda.push(`<line x1="200" y1="${besar ? 20 : 28}" x2="200" y2="${besar ? 42 : 36}" transform="rotate(${i * 5} 200 200)" class="kompas-tanda${besar ? " besar" : ""}"/>`);
      }
      const huruf = [["U", 0], ["TL", 45], ["T", 90], ["TG", 135], ["S", 180], ["BD", 225], ["B", 270], ["BL", 315]]
        .map(([t, a]) => `<text x="200" y="70" transform="rotate(${a} 200 200)" class="kompas-huruf">${t}</text>`).join("");

      return `
      <div class="grid-papan">
        <div class="stack">
          <section class="panel">
            <div class="panel-kepala"><h2>Kompas Kiblat</h2><span class="meta">${esc(data.sumber.nama)}</span></div>
            <div class="panel-isi">
              <div class="kompas-bekas">
                <div class="kompas-penunjuk" aria-hidden="true"></div>
                <div class="kompas-dail statik" id="kompas-dail" data-bearing="${bearing}" style="transform:rotate(0deg)">
                  <svg viewBox="0 0 400 400" class="kompas-svg" role="img" aria-label="Kompas kiblat, bearing ${bearing} darjah">
                    <circle cx="200" cy="200" r="190" class="kompas-cincin-luar"></circle>
                    <circle cx="200" cy="200" r="150" class="kompas-cincin-dalam"></circle>
                    ${tanda.join("")}
                    ${huruf}
                    <g class="kompas-jarum" transform="rotate(${bearing} 200 200)">
                      <line x1="200" y1="200" x2="200" y2="86" class="jarum-kiblat"></line>
                      <polygon points="200,58 189,90 211,90" class="hujung-kiblat"></polygon>
                    </g>
                    <circle cx="200" cy="200" r="7" class="kompas-paksi"></circle>
                  </svg>
                </div>
                <div class="kompas-tengah">
                  <span class="kompas-darjah mono">${bearing.toFixed(1)}°</span>
                  <span class="kecil samar">${esc(data.mata_angin)}</span>
                </div>
              </div>

              <div class="kompas-status">
                <div>
                  <p class="label">Hala peranti</p>
                  <p class="mono kompas-hala" id="kompas-hala">tidak tersedia</p>
                </div>
                <div class="kompas-nota">
                  <p class="kecil samar" id="kompas-nota">Sensor orientasi belum aktif.</p>
                  <button class="btn btn-kecil" id="kompas-benarkan" hidden>Aktifkan kompas sensor</button>
                </div>
              </div>

              <div class="kompas-manual" id="kompas-manual">
                <label class="label" for="kompas-slider">Hala peranti secara manual</label>
                <div class="kompas-manual-baris">
                  <input type="range" id="kompas-slider" min="0" max="359" step="1" value="0"
                         aria-label="Hala peranti dalam darjah, 0 hingga 359">
                  <span class="mono kecil" id="kompas-slider-nilai">0°</span>
                </div>
                <p class="kecil samar">
                  Untuk peranti tanpa magnetometer: hadapkan bahagian atas skrin ke utara (rujuk kompas
                  telefon/peta), kemudian set pengawal ini ke <span class="mono">0°</span>. Jarum emas akan
                  menunjuk arah kiblat relatif kepada skrin.
                </p>
              </div>

              <div class="notis" id="kompas-amaran">
                <strong>Kompas statik.</strong> Utara diletakkan di atas kad ini dan jarum kiblat berada pada
                bearing ${bearing.toFixed(1)}° daripada utara. Ini bukan bacaan sensor peranti — gunakan bearing ini
                dengan kompas fizikal, atau aktifkan sensor jika tersedia.
              </div>
            </div>
          </section>
        </div>

        <div class="stack">
          <section class="panel">
            <div class="panel-kepala"><h2>Bearing Kiblat</h2><span class="meta">Darjah dari utara benar</span></div>
            <div class="panel-isi">
              <p class="label">Arah</p>
              <p class="besar mono" style="font-size:34px;color:var(--emas)">${bearing.toFixed(2)}°</p>
              <p class="halus">${esc(data.mata_angin)} daripada utara benar.</p>
              <p class="label" style="margin-top:18px">Koordinat</p>
              <p class="mono halus">${Number(data.koordinat.lat).toFixed(4)}, ${Number(data.koordinat.lon).toFixed(4)}</p>
              <p class="kecil samar" style="margin-top:6px">${esc(asal || "GPS")}</p>
              <p class="label" style="margin-top:18px">Kaedah</p>
              <p class="halus kecil">${esc(data.kaedah)}</p>
            </div>
          </section>

          <section class="panel">
            <div class="panel-kepala"><h2>Kalibrasi</h2><span class="meta">Sensor peranti</span></div>
            <div class="panel-isi">
              <ul class="halus kecil" style="padding-left:16px;line-height:1.8;margin:0">
                <li>Gerakkan peranti membentuk angka 8 di udara untuk kalibrasi kompas.</li>
                <li>Jauhkan peranti daripada logam, magnet dan bekalan elektrik.</li>
                <li>Bearing kiblat dikira daripada koordinat; jarum tidak mengukur medan magnet.</li>
                <li>Di iOS, kebenaran sensor perlu diberi melalui butang di atas.</li>
              </ul>
            </div>
          </section>

          <section class="panel">
            <div class="panel-kepala"><h2>Lokasi Kiblat</h2><span class="meta">Tukar koordinat</span></div>
            ${pemilih}
          </section>
        </div>
      </div>`;
    },

    async selepas(root, ctx) {
      const borang = root.querySelector("#borang-zon-kiblat");
      if (borang) {
        borang.addEventListener("submit", (ev) => {
          ev.preventDefault();
          const pilih = root.querySelector("#pilih-zon-kiblat");
          if (!pilih || !pilih.value) {
            ctx.toast("Pilih zon terlebih dahulu.", true);
            return;
          }
          simpanZon(pilih.value);
          lupakanKoordinat();
          window.TUAH.paparLaluan();
        });
      }

      const gps = root.querySelector("#kesan-gps-kiblat");
      if (gps) {
        gps.addEventListener("click", async () => {
          gps.disabled = true;
          gps.textContent = "Mengesan…";
          try {
            const g = await mintaGps();
            simpanKoordinat(g.lat, g.lon, g.ketepatan);
            lupakanZon();
            window.TUAH.paparLaluan();
          } catch (e) {
            ctx.toast(e.message, true);
            gps.disabled = false;
            gps.textContent = "Kesan lokasi GPS";
          }
        });
      }

      const dail = root.querySelector("#kompas-dail");
      const halaEl = root.querySelector("#kompas-hala");
      const notaEl = root.querySelector("#kompas-nota");
      const amaranEl = root.querySelector("#kompas-amaran");
      const btnIzin = root.querySelector("#kompas-benarkan");
      if (!dail || !halaEl) return;

      let diterima = false;
      let magnetik = false;
      let bingkai = null;
      let sasaran = null;
      let semasa = 0;

      const lukis = () => {
        bingkai = null;
        if (!document.body.contains(dail)) return;
        if (sasaran == null) return;
        semasa += (sasaran - semasa) * 0.22;
        if (Math.abs(sasaran - semasa) < 0.05) {
          semasa = sasaran;
        } else {
          bingkai = requestAnimationFrame(lukis);
        }
        dail.style.transform = `rotate(${-semasa}deg)`;
      };

      const pakai = (h, mutlak) => {
        if (!isFinite(h)) return;
        sasaran = ((h % 360) + 360) % 360;
        magnetik = !mutlak;
        halaEl.textContent = `${sasaran.toFixed(0)}°`;
        dail.classList.remove("statik");
        if (!diterima) {
          diterima = true;
          amaranEl.className = "notis hijau";
          amaranEl.innerHTML = "<strong>Kompas langsung aktif.</strong> Pusingkan peranti sehingga jarum kiblat bertemu penunjuk di atas.";
          notaEl.textContent = mutlak
            ? "Rujukan: utara sebenar."
            : "Rujukan: utara magnetik (anggaran). Kalibrasi dengan gerakan angka 8.";
        } else if (!mutlak) {
          notaEl.textContent = "Rujukan: utara magnetik (anggaran). Kalibrasi dengan gerakan angka 8.";
        }
        if (bingkai == null) bingkai = requestAnimationFrame(lukis);
      };

      const onOrient = (e) => {
        if (!document.body.contains(dail)) {
          window.removeEventListener("deviceorientation", onOrient, true);
          window.removeEventListener("deviceorientationabsolute", onOrient, true);
          return;
        }
        if (typeof e.webkitCompassHeading === "number" && isFinite(e.webkitCompassHeading)) {
          pakai(e.webkitCompassHeading, true);
          return;
        }
        if (e.alpha != null && isFinite(e.alpha)) {
          pakai(360 - Number(e.alpha), !!e.absolute);
        }
      };

      const pasang = () => {
        window.addEventListener("deviceorientationabsolute", onOrient, true);
        window.addEventListener("deviceorientation", onOrient, true);
      };

      const adaSokongan = typeof DeviceOrientationEvent !== "undefined";
      const perluIzin = adaSokongan && typeof DeviceOrientationEvent.requestPermission === "function";

      if (perluIzin) {
        btnIzin.hidden = false;
        notaEl.textContent = "iOS memerlukan kebenaran sensor sebelum kompas boleh berpusing.";
        btnIzin.addEventListener("click", async () => {
          try {
            const izin = await DeviceOrientationEvent.requestPermission();
            if (izin === "granted") {
              btnIzin.hidden = true;
              notaEl.textContent = "Menunggu bacaan sensor…";
              pasang();
            } else {
              ctx.toast("Kebenaran sensor ditolak. Kompas kekal statik.", true);
            }
          } catch (e) {
            ctx.toast("Pelayar tidak membenarkan akses sensor.", true);
          }
        });
      } else if (adaSokongan) {
        pasang();
        btnIzin.hidden = false;
        // Desktop atau komputer riba biasanya tiada magnetometer: beri penjelasan
        // yang jujur, bukan butang yang tidak berbuat apa-apa.
        btnIzin.addEventListener("click", () => {
          ctx.toast(
            "Peranti ini tidak memancarkan bacaan kompas. Buka TUAH pada telefon melalui HTTPS, atau guna bearing ini dengan kompas fizikal.",
            true
          );
        });
      } else {
        notaEl.textContent = "Pelayar ini tidak menyokong sensor orientasi. Gunakan kompas fizikal dengan bearing di atas.";
      }

      // Jika tiada bacaan dalam 2.5 saat, nyatakan dengan jujur bahawa kad ini statik.
      setTimeout(() => {
        if (!diterima && document.body.contains(dail)) {
          notaEl.textContent = perluIzin
            ? "Tiada bacaan selepas kebenaran sensor — kompas kekal statik dan tidak menjejaki hala peranti."
            : "Tiada bacaan sensor diterima — kompas kekal statik dan tidak menjejaki hala peranti.";
          if (btnIzin && !btnIzin.hidden) {
            btnIzin.textContent = "Sensor kompas tidak tersedia";
            btnIzin.disabled = true;
            btnIzin.title = "Peranti ini tiada magnetometer. Buka pada telefon melalui HTTPS untuk kompas langsung.";
          }
        }
      }, 2500);

      // Pengawal manual — satu-satunya cara jujur pada peranti tanpa magnetometer.
      const slider = root.querySelector("#kompas-slider");
      const sliderNilai = root.querySelector("#kompas-slider-nilai");
      if (slider) {
        slider.addEventListener("input", () => {
          const h = Number(slider.value);
          if (!isFinite(h)) return;
          if (sliderNilai) sliderNilai.textContent = `${h}°`;
          diterima = true;
          pakai(h, true);
          dail.classList.remove("statik");
          notaEl.textContent = `Hala manual: ${h}° (rujukan utara sebenar, bukan sensor).`;
          amaranEl.className = "notis";
          amaranEl.innerHTML =
            "<strong>Hala peranti ditetapkan secara manual.</strong> Jarum kiblat menunjukkan arah relatif kepada hala yang Tuan tetapkan; ia tidak menjejaki peranti.";
        });
      }
    },
  };

  // ======================================================== Ibadah — Doa-Doa
  const doaDoa = {
    tajuk: "Doa-Doa",
    inggeris: "Supplications Library",
    async render(ctx) {
      let koleksi = null;
      let kategori = null;
      let awal = null;
      let ralat = null;

      try {
        koleksi = await ctx.api("/api/ibadah/doa/koleksi");
        const k = (koleksi.koleksi || [])[0];
        if (k) {
          kategori = await ctx.api(`/api/ibadah/doa/kategori/${k.id}`);
          const bab = (kategori.kategori || [])[0];
          if (bab) awal = await ctx.api(`/api/ibadah/doa/kategori/${k.id}/${bab.id}?had=8`);
        }
      } catch (e) {
        ralat = e;
      }

      if (ralat) {
        return `<div class="grid-papan">
          <div class="stack">
            ${gagalIbadah(mesejRalat(ralat), "OpenDua mungkin mengehadkan permintaan (60/minit).")}
          </div>
          <section class="panel">
            <div class="panel-kepala"><h2>Sumber</h2><span class="meta">OpenDua</span></div>
            <div class="panel-isi">
              <p class="halus">Perpustakaan doa ini menggunakan <a href="https://opendua.org" target="_blank" rel="noopener">OpenDua</a>
              (koleksi Hisn al-Muslim). Teks Arab, transliterasi dan terjemahan tidak diubah oleh TUAH.</p>
            </div>
          </section>
        </div>`;
      }

      const k = (koleksi.koleksi || [])[0];
      if (!k) return gagalIbadah("Senarai koleksi kosong.", "OpenDua tidak memulangkan sebarang koleksi.");

      const senaraiBab = kategori.kategori || [];
      const babAwal = senaraiBab[0] || null;
      const simpanan = simpananDoa();
      DOA_AWAL = (awal && awal.entri) || [];

      const kadAwal = DOA_AWAL.map((e) => kadDoa(e, !!simpanan[e.id])).join("");
      const kosongAwal = `<div class="kosong"><strong>Tiada doa dimuatkan</strong>Pilih bab lain atau gunakan carian.</div>`;

      return `
      <div class="grid-papan" data-koleksi="${esc(k.id)}" data-bab="${esc(babAwal ? babAwal.id : "")}" data-tajuk="${esc(babAwal ? babAwal.tajuk : "")}">
        <div class="stack">
          <section class="panel">
            <div class="panel-kepala">
              <h2 id="tajuk-kandungan">${esc(babAwal ? babAwal.tajuk : k.tajuk)}</h2>
              <span class="meta" id="meta-kandungan">${esc(awal ? awal.jumlah + " doa" : "")}</span>
            </div>
            <div class="panel-isi">
              <form class="carian-doa" id="carian-doa">
                <input id="q-doa" type="search" placeholder="Cari doa (contoh: tidur, perjalanan, kesihatan)…" autocomplete="off">
                <button class="btn btn-utama" type="submit">Cari</button>
              </form>

              <div class="doa-tab" role="tablist">
                <button class="tab aktif" data-tab="bab" role="tab">Kandungan bab</button>
                <button class="tab" data-tab="simpanan" role="tab">Simpanan (<span id="kira-simpanan">${Object.keys(simpanan).length}</span>)</button>
              </div>

              <div id="hasil-doa" class="hasil-doa" aria-live="polite">
                ${kadAwal || kosongAwal}
              </div>
            </div>
          </section>
        </div>

        <div class="stack">
          <section class="panel">
            <div class="panel-kepala"><h2>Bab</h2><span class="meta">${senaraiBab.length} bab</span></div>
            <div class="panel-isi">
              <div class="medan">
                <label for="tapis-bab">Tapis bab</label>
                <input id="tapis-bab" type="search" placeholder="Contoh: tidur, solat, perjalanan" autocomplete="off">
              </div>
              <div class="senarai-bab" id="senarai-bab">
                ${senaraiBab.map((b) => `
                  <button class="bab-item${babAwal && b.id === babAwal.id ? " aktif" : ""}" data-bab-id="${esc(b.id)}" data-bab-tajuk="${esc(b.tajuk)}">
                    <span class="bab-nombor mono">${String(b.nombor).padStart(3, "0")}</span>
                    <span class="bab-teks">${esc(b.tajuk)}</span>
                    <span class="bab-kira mono">${esc(b.bilangan)}</span>
                  </button>`).join("")}
              </div>
              <p class="kecil samar" id="tapis-kira" style="margin:10px 0 0"></p>
            </div>
          </section>

          <section class="panel">
            <div class="panel-kepala"><h2>Sumber &amp; Lesen</h2><span class="meta">OpenDua</span></div>
            <div class="panel-isi">
              <p class="halus kecil" style="line-height:1.7">
                Koleksi <strong>${esc(k.tajuk)}</strong> — ${esc(k.bilangan_bab)} bab, ${esc(k.bilangan_entri)} entri.
                Teks Arab, transliterasi dan terjemahan dipaparkan seperti asal daripada
                <a href="${esc(koleksi.sumber.url)}" target="_blank" rel="noopener">OpenDua</a>.
                Lesen data: <a href="${esc(koleksi.sumber.lesen)}" target="_blank" rel="noopener">OpenDua Data Licence</a>.
              </p>
              <p class="kecil samar" style="margin-top:10px">TUAH tidak menambah, memendekkan atau menterjemah semula teks doa.
              Tiada darjat kesahihan yang direka; rujukan nombor adalah seperti dalam sumber.</p>
            </div>
          </section>
        </div>
      </div>`;
    },

    async selepas(root, ctx) {
      const papan = root.querySelector("[data-koleksi]") || root;
      const koleksi = papan.dataset.koleksi;
      const hasil = root.querySelector("#hasil-doa");
      const tajukEl = root.querySelector("#tajuk-kandungan");
      const metaEl = root.querySelector("#meta-kandungan");
      const kiraSimpanan = root.querySelector("#kira-simpanan");
      if (!hasil || !koleksi) return;

      DOA_AWAL.forEach((e) => DOA_INGAT.set(e.id, e));

      const setKira = () => {
        if (kiraSimpanan) kiraSimpanan.textContent = String(Object.keys(simpananDoa()).length);
      };

      const rangka = (n) => Array.from({ length: n }).map(() => `
        <div class="doa-kad rangka-kad" aria-hidden="true">
          <div class="rangka" style="width:44%;height:12px"></div>
          <div class="rangka" style="width:100%;height:26px;margin-top:14px"></div>
          <div class="rangka" style="width:92%;height:26px;margin-top:6px"></div>
          <div class="rangka" style="width:70%;height:12px;margin-top:14px"></div>
        </div>`).join("");

      const simpanTeks = async (id) => {
        const e = DOA_INGAT.get(id);
        if (!e) return;
        const teks = (e.dua || []).map((d) => [d.arab, d.transliterasi, d.terjemahan].filter(Boolean).join("\n\n")).join("\n\n———\n\n");
        const penuh = `${teks}\n\nSumber: Hisn al-Muslim${e.sumber_rujukan ? " No. " + e.sumber_rujukan : ""} (OpenDua)`;
        try {
          await navigator.clipboard.writeText(penuh);
          ctx.toast("Teks doa disalin.");
        } catch (err) {
          const ta = document.createElement("textarea");
          ta.value = penuh;
          ta.style.position = "fixed";
          ta.style.opacity = "0";
          document.body.appendChild(ta);
          ta.select();
          try {
            document.execCommand("copy");
            ctx.toast("Teks doa disalin.");
          } catch (e2) {
            ctx.toast("Pelayar menyekat salinan. Pilih teks secara manual.", true);
          }
          document.body.removeChild(ta);
        }
      };

      const toggleSimpan = (btn, id) => {
        const e = DOA_INGAT.get(id);
        if (!e) return;
        const s = simpananDoa();
        if (s[id]) {
          delete s[id];
          btn.textContent = "Simpan";
          btn.classList.remove("btn-utama");
          btn.setAttribute("aria-pressed", "false");
          ctx.toast("Simpanan dibuang.");
        } else {
          s[id] = Object.assign({}, e, { ts: Date.now() });
          btn.textContent = "Tersimpan";
          btn.classList.add("btn-utama");
          btn.setAttribute("aria-pressed", "true");
          ctx.toast("Doa disimpan pada peranti ini.");
        }
        if (Object.keys(s).length > 200) {
          const tertua = Object.values(s).sort((a, b) => (a.ts || 0) - (b.ts || 0))[0];
          if (tertua) delete s[tertua.id];
        }
        tulisStoran(window.localStorage, IBADAH_SIMPANAN, s);
        setKira();
      };

      const muatBab = async (id, tajuk, mula, tambah) => {
        if (!tambah) {
          tajukEl.textContent = tajuk;
          hasil.innerHTML = rangka(3);
        }
        try {
          const d = await ctx.api(`/api/ibadah/doa/kategori/${koleksi}/${id}?mula=${mula || 0}&had=8`);
          const s = simpananDoa();
          const kad = d.entri.map((e) => {
            DOA_INGAT.set(e.id, e);
            return kadDoa(e, !!s[e.id]);
          }).join("");
          if (tambah) {
            const lama = hasil.querySelector("#muat-lagi");
            if (lama) lama.remove();
            hasil.insertAdjacentHTML("beforeend", kad);
          } else {
            hasil.innerHTML = (d.had_kadar
              ? '<div class="notis"><strong>Had kadar OpenDua dicapai.</strong><br>Sebahagian doa belum dimuatkan. Cuba lagi sebentar.</div>'
              : "") + (kad || `<div class="kosong"><strong>Tiada entri</strong>Bab ini tiada teks doa yang dapat dipaparkan.</div>`);
          }
          metaEl.textContent = `${d.jumlah} doa dalam bab ini`;
          const baki = d.jumlah - ((d.mula || 0) + d.entri.length);
          if (!d.lengkap && d.entri.length) {
            hasil.insertAdjacentHTML("beforeend", `<button class="btn doa-muat-lagi" id="muat-lagi" data-bab="${esc(id)}" data-tajuk="${esc(tajuk)}" data-mula="${(d.mula || 0) + d.entri.length}">Muat lagi (${baki} baki)</button>`);
          }
          root.dataset.bab = id;
          root.dataset.tajuk = tajuk;
          papan.dataset.bab = id;
          papan.dataset.tajuk = tajuk;
        } catch (e) {
          if (tambah) {
            ctx.toast(mesejRalat(e), true);
          } else {
            hasil.innerHTML = `<div class="notis bahaya"><strong>Bab tidak dapat dimuatkan.</strong><br>${esc(mesejRalat(e))}</div>
              <button class="btn" id="cuba-bab" data-bab="${esc(id)}" data-tajuk="${esc(tajuk)}" style="margin-top:12px">Cuba lagi</button>`;
          }
        }
      };

      const cariDoa = async (q) => {
        tajukEl.textContent = `Carian: “${q}”`;
        metaEl.textContent = "";
        hasil.innerHTML = rangka(2);
        try {
          const d = await ctx.api(`/api/ibadah/doa/carian?q=${encodeURIComponent(q)}&had=10`);
          const s = simpananDoa();
          const kad = d.entri.map((e) => {
            DOA_INGAT.set(e.id, e);
            return kadDoa(e, !!s[e.id]);
          }).join("");
          hasil.innerHTML = kad || `<div class="kosong"><strong>Tiada padanan</strong>Cuba kata kunci lain, contoh: “tidur”, “musafir”, “hujan”.</div>`;
          if (d.had_kadar) {
            hasil.insertAdjacentHTML("afterbegin", '<div class="notis"><strong>Had kadar OpenDua dicapai.</strong><br>Hasil dipaparkan sebahagian sahaja.</div>');
          }
          metaEl.textContent = `${d.jumlah} padanan · ${d.entri.length} dipaparkan`;
        } catch (e) {
          hasil.innerHTML = `<div class="notis bahaya"><strong>Carian gagal.</strong><br>${esc(mesejRalat(e))}</div>
            <button class="btn" id="cuba-cari" data-q="${esc(q)}" style="margin-top:12px">Cuba lagi</button>`;
        }
      };

      const paparSimpanan = () => {
        const s = simpananDoa();
        const senarai = Object.values(s).sort((a, b) => (b.ts || 0) - (a.ts || 0));
        tajukEl.textContent = "Doa Simpanan";
        metaEl.textContent = `${senarai.length} simpanan pada peranti ini`;
        if (!senarai.length) {
          hasil.innerHTML = `<div class="kosong"><strong>Belum ada simpanan</strong>Tekan “Simpan” pada mana-mana doa untuk menyimpannya dalam pelayar ini.</div>`;
          return;
        }
        senarai.forEach((e) => DOA_INGAT.set(e.id, e));
        hasil.innerHTML = senarai.map((e) => kadDoa(e, true)).join("");
      };

      // --------------------------------------------------------- interaksi
      const borang = root.querySelector("#carian-doa");
      if (borang) {
        borang.addEventListener("submit", (ev) => {
          ev.preventDefault();
          const q = root.querySelector("#q-doa").value.trim();
          if (q.length < 2) {
            ctx.toast("Masukkan sekurang-kurangnya 2 aksara.", true);
            return;
          }
          cariDoa(q);
        });
      }

      root.querySelectorAll("#senarai-bab .bab-item").forEach((b) => {
        b.addEventListener("click", () => {
          root.querySelectorAll("#senarai-bab .bab-item").forEach((x) => x.classList.remove("aktif"));
          b.classList.add("aktif");
          root.querySelectorAll(".doa-tab .tab").forEach((x) => x.classList.toggle("aktif", x.dataset.tab === "bab"));
          muatBab(b.dataset.babId, b.dataset.babTajuk, 0, false);
        });
      });

      const tapis = root.querySelector("#tapis-bab");
      if (tapis) {
        tapis.addEventListener("input", () => {
          const q = tapis.value.trim().toLowerCase();
          let nampak = 0;
          root.querySelectorAll("#senarai-bab .bab-item").forEach((b) => {
            const padan = !q || b.dataset.babTajuk.toLowerCase().includes(q);
            b.hidden = !padan;
            if (padan) nampak += 1;
          });
          const kira = root.querySelector("#tapis-kira");
          if (kira) kira.textContent = q ? `${nampak} bab sepadan` : "";
        });
      }

      root.querySelectorAll(".doa-tab .tab").forEach((t) => {
        t.addEventListener("click", () => {
          root.querySelectorAll(".doa-tab .tab").forEach((x) => x.classList.remove("aktif"));
          t.classList.add("aktif");
          if (t.dataset.tab === "simpanan") {
            paparSimpanan();
          } else {
            muatBab(papan.dataset.bab, papan.dataset.tajuk, 0, false);
          }
        });
      });

      hasil.addEventListener("click", (ev) => {
        const salin = ev.target.closest("[data-salin]");
        if (salin) { simpanTeks(salin.dataset.salin); return; }
        const simpan = ev.target.closest("[data-simpan]");
        if (simpan) { toggleSimpan(simpan, simpan.dataset.simpan); return; }
        const lagi = ev.target.closest("#muat-lagi");
        if (lagi) { muatBab(lagi.dataset.bab, lagi.dataset.tajuk, Number(lagi.dataset.mula), true); return; }
        const cuba = ev.target.closest("#cuba-bab");
        if (cuba) { muatBab(cuba.dataset.bab, cuba.dataset.tajuk, 0, false); return; }
        const cubaCari = ev.target.closest("#cuba-cari");
        if (cubaCari) { cariDoa(cubaCari.dataset.q); }
      });

      setKira();
    },
  };

  function kadDoa(entri, disimpan) {
    const dua = (entri.dua || []).map((d) => `
      <div class="doa-teks">
        <p class="doa-arab" dir="rtl" lang="ar">${esc(d.arab)}</p>
        ${d.transliterasi ? `<p class="doa-transliterasi">${esc(d.transliterasi)}</p>` : ""}
        ${d.terjemahan ? `<p class="doa-terjemahan">${esc(d.terjemahan)}</p>` : ""}
      </div>`).join("");
    const arahan = (entri.arahan || []).map((a) => `<p class="doa-arahan">${esc(a)}</p>`).join("");
    const tag = (entri.tag || []).slice(0, 3).map((t) => `<span class="tanda-fasa">${esc(t)}</span>`).join("");
    return `
    <article class="doa-kad" data-entri="${esc(entri.id)}">
      <header class="doa-kepala">
        <h3>${esc(entri.tajuk)}</h3>
        ${entri.sumber_rujukan ? `<span class="pil">No. ${esc(entri.sumber_rujukan)}</span>` : ""}
      </header>
      ${arahan}
      ${dua}
      <footer class="doa-kaki">
        <span class="kecil samar">Hisn al-Muslim · OpenDua ${tag}</span>
        <div class="baris-aksi">
          ${entri.audio && entri.audio.url ? `<audio class="doa-audio" controls preload="none" src="${esc(entri.audio.url)}"></audio>` : ""}
          <button class="btn btn-kecil" data-salin="${esc(entri.id)}">Salin</button>
          <button class="btn btn-kecil${disimpan ? " btn-utama" : ""}" data-simpan="${esc(entri.id)}" aria-pressed="${disimpan ? "true" : "false"}">${disimpan ? "Tersimpan" : "Simpan"}</button>
        </div>
      </footer>
    </article>`;
  }

  function simpananDoa() {
    const s = bacaStoran(window.localStorage, IBADAH_SIMPANAN);
    return s && typeof s === "object" && !Array.isArray(s) ? s : {};
  }

  window.Views = {
    "balai-utama": balaiUtama,
    warkah: warkah,
    amanah: amanah,
    waktu: waktu,
    khazanah: khazanah,
    benteng: benteng,
    gerak: gerak,
    perbendaharaan: perbendaharaan,
    "balai-bicara": balaiBicara,
    siaga: siaga,
    istiadat: istiadat,
    "waktu-solat": waktuSolat,
    kiblat: kiblat,
    "doa-doa": doaDoa,
    pustaka: {
      tajuk: "Pustaka", inggeris: "Academic Assistant",
      async render() {
        return fasaDua("Pustaka", "Pembantu akademik untuk rujukan, nota kuliah dan semakan FYP — dengan sitasi yang boleh disemak.",
          ["Sambungan pustaka rujukan (contoh: arXiv, Crossref) dengan had kadar.",
           "Penyimpanan dokumen peribadi dan dasar privasi yang jelas.",
           "Pengesahan sitasi: setiap rujukan mesti boleh dibuka semula."]);
      },
    },
    musafir: {
      tajuk: "Musafir", inggeris: "Travel Assistant",
      async render() {
        return fasaDua("Musafir", "Perancangan perjalanan: jadual, bajet dan dokumen — tanpa membuat tempahan tanpa perkenan.",
          ["Penyedia carian penerbangan/hotel berbayar atau berdaftar.",
           "Polisi perkenan untuk sebarang pembelian.",
           "Penyimpanan dokumen perjalanan yang disulitkan."]);
      },
    },
    bengkel: {
      tajuk: "Bengkel", inggeris: "Developer Tools",
      async render() {
        return fasaDua("Bengkel", "Alat pembangun: semakan kod, ujian dan automasi repo.",
          ["Akses git/gh yang disahkan dengan token berasingan.",
           "Kotak pasir untuk menjalankan arahan terminal.",
           "Log audit penuh bagi setiap arahan yang dijalankan."]);
      },
    },
    utusan: {
      tajuk: "Utusan", inggeris: "Communication",
      async render() {
        return fasaDua("Utusan", "Draf dan hantar mesej merentas e-mel, Telegram dan WhatsApp.",
          ["Kelayakan SMTP/IMAP atau API platform yang disahkan.",
           "Polisi perkenan wajib sebelum sebarang penghantaran.",
           "Log penerima dan kandungan untuk semakan Tuan."]);
      },
    },
    wawasan: {
      tajuk: "Wawasan", inggeris: "Career Assistant",
      async render() {
        return fasaDua("Wawasan", "Peluang kerjaya, saringan permohonan dan penyediaan temuduga.",
          ["Sumber peluang kerja yang sah (API atau suapan rasmi).",
           "Penyimpanan resume yang disulitkan.",
           "Semakan manusia sebelum sebarang permohonan dihantar."]);
      },
    },
  };
})();
