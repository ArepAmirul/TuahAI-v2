/* ============================================================
   TUAH AI — konfigurasi sambungan.

   Menyimpan alamat pelayan dan token sambungan pada peranti ini sahaja
   (localStorage). Token TIDAK pernah diletakkan dalam URL selepas pendaftaran:
   `?token=`/`#token=` dibaca sekali, disimpan, kemudian dibuang dari bar alamat.

   Nota keselamatan: localStorage boleh dibaca oleh skrip yang berjalan pada
   asal yang sama. TUAH tidak memuatkan skrip pihak ketiga (hanya fon Google),
   tetapi XSS pada masa hadapan akan mendedahkan token. Ini had yang diterima
   untuk klien statik tanpa pelayan sesi; lihat laporan Fasa 3C.
   ============================================================ */
(function () {
  "use strict";

  var KUNCI = "tuah.sambungan.v1";
  var PANJANG_MIN = 24;
  var state = { alas: "", token: "" };
  var dimuat = false;

  function normalisasiAlas(nilai) {
    var a = String(nilai == null ? "" : nilai).trim();
    if (!a) return "";
    if (!/^[a-z][a-z0-9+.-]*:\/\//i.test(a)) a = "http://" + a;
    return a.replace(/\/+$/, "");
  }

  function tokenSah(t) {
    if (typeof t !== "string") return false;
    var v = t.trim();
    return v.length >= PANJANG_MIN && !/\s/.test(v);
  }

  function muat() {
    if (dimuat) return state;
    dimuat = true;
    try {
      var mentah = window.localStorage.getItem(KUNCI);
      if (mentah) {
        var data = JSON.parse(mentah);
        if (data && typeof data === "object") {
          state.alas = normalisasiAlas(data.alas);
          state.token = tokenSah(data.token) ? data.token.trim() : "";
        }
      }
    } catch (e) {
      /* storan tidak tersedia (mod peribadi) — gerbang akan diminta */
    }
    return state;
  }

  function simpan(alas, token) {
    var bersihToken = tokenSah(token) ? token.trim() : "";
    if (!bersihToken) throw new Error("Token terlalu pendek (minimum " + PANJANG_MIN + " aksara).");
    state.alas = normalisasiAlas(alas);
    state.token = bersihToken;
    dimuat = true;
    try {
      window.localStorage.setItem(KUNCI, JSON.stringify({ alas: state.alas, token: state.token }));
    } catch (e) {
      /* sesi ini masih berfungsi walaupun storan gagal */
    }
    return state;
  }

  function lupakan() {
    state.alas = "";
    state.token = "";
    dimuat = true;
    try {
      window.localStorage.removeItem(KUNCI);
    } catch (e) {
      /* diabaikan */
    }
  }

  function url(laluan) {
    muat();
    var l = laluan.charAt(0) === "/" ? laluan : "/" + laluan;
    return state.alas ? state.alas + l : l;
  }

  function wsUrl(laluan) {
    muat();
    var asas = state.alas || location.protocol + "//" + location.host;
    var a = asas.replace(/^http:/i, "ws:").replace(/^https:/i, "wss:");
    var l = laluan.charAt(0) === "/" ? laluan : "/" + laluan;
    return a + l;
  }

  function tajuk(tambahan) {
    muat();
    var h = Object.assign({}, tambahan || {});
    if (state.token) h.Authorization = "Bearer " + state.token;
    return h;
  }

  /* Adakah alamat ini asal yang sama (atau hos yang sama, contoh Tailscale
     http vs https)? Pautan jahat seperti ?alas=https://evil.example tidak boleh
     mengarahkan gerbang menghantar token Tuan ke hos penyerang — alamat pelayan
     lain masih boleh ditaip secara manual oleh Tuan sendiri. */
  function asalSama(nilai) {
    try {
      var u = new URL(normalisasiAlas(nilai), location.href);
      var a = new URL(location.href);
      return u.origin === a.origin || u.host === a.host;
    } catch (e) {
      return false;
    }
  }

  /* Baca token/alamat daripada URL (pendaftaran sekali sahaja), kemudian
     buang daripada bar alamat supaya token tidak kekal dalam sejarah/agihan. */
  function ambilDariUrl() {
    muat();
    var q = new URLSearchParams(location.search);
    var dariQuery = q.get("token") || q.get("t") || "";
    var alasQuery = q.get("alas") || "";
    var dariHash = "";
    var hash = location.hash || "";
    if (hash && hash.indexOf("token=") !== -1) {
      var hp = new URLSearchParams(hash.charAt(0) === "#" ? hash.slice(1) : hash);
      if (hp.get("token")) dariHash = hp.get("token");
    }

    // `alas` daripada URL hanya diterima jika ia hos yang sama.
    var alasSelamat = alasQuery && asalSama(alasQuery) ? alasQuery : "";

    var calon = dariQuery || dariHash;
    if (tokenSah(calon)) {
      simpan(alasSelamat || state.alas, calon);
    }

    if (dariQuery || dariHash || alasQuery) {
      q.delete("token");
      q.delete("t");
      q.delete("alas");
      var cari = q.toString();
      var hashBersih = hash.indexOf("token=") !== -1 ? "" : hash;
      try {
        history.replaceState(null, "", location.pathname + (cari ? "?" + cari : "") + hashBersih);
      } catch (e) {
        /* pelayar lama: biarkan */
      }
    }
    return state;
  }

  window.TuahKonfig = {
    KUNCI: KUNCI,
    PANJANG_MIN: PANJANG_MIN,
    muat: muat,
    simpan: simpan,
    lupakan: lupakan,
    url: url,
    wsUrl: wsUrl,
    tajuk: tajuk,
    ambilDariUrl: ambilDariUrl,
    normalisasiAlas: normalisasiAlas,
    tokenSah: tokenSah,
    get alas() { return muat().alas; },
    get token() { return muat().token; },
    get adaToken() { return !!muat().token; },
  };
})();
