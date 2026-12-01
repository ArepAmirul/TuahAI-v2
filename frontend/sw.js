/* ============================================================
   TUAH AI — service worker.

   Strategi: rangkaian dahulu, cache hanya sebagai sandaran luar talian.
   Pelayan TUAH menghantar Cache-Control: no-cache untuk CSS/JS supaya
   perubahan kelihatan serta-merta; cache-dahulu akan membatalkan niat itu.

   PENTING (Fasa 3C): pelayan ini ialah SPA — laluan yang tidak wujud
   memulangkan index.html. Tanpa pemeriksaan jenis kandungan, service worker
   akan menyimpan HTML itu sebagai "js/config.js" atau "css/sambungan.css",
   kemudian menyajikannya sebagai aset rosak. Setiap respons mesti sepadan
   dengan jenis permintaan sebelum disimpan.
   ============================================================ */
"use strict";

const VERSI = "tuah-v3";
const RANGKA = [
  "/",
  "/index.html",
  "/manifest.json",
  "/css/tuah.css",
  "/css/sambungan.css",
  "/js/config.js",
  "/js/core.js",
  "/js/voice.js",
  "/js/views.js",
  "/js/app.js",
  "/assets/favicon.svg",
  "/assets/ikon-180.png",
  "/assets/ikon-192.png",
  "/assets/ikon-512.png",
];

/* Adakah respons ini selamat disimpan untuk jenis permintaan ini?
   HTML tidak sekali-kali disimpan untuk skrip/gaya/imej. */
function sepadan(req, resp) {
  const jenis = (resp.headers.get("content-type") || "").toLowerCase();
  if (req.mode === "navigate" || req.destination === "document") {
    return jenis.indexOf("text/html") !== -1;
  }
  if (req.destination === "script") return jenis.indexOf("javascript") !== -1;
  if (req.destination === "style") return jenis.indexOf("text/css") !== -1;
  if (req.destination === "image") return jenis.indexOf("image/") === 0;
  if (req.destination === "manifest") return jenis.indexOf("json") !== -1;
  // Permintaan lain: HTML tidak pernah dikongsi sebagai aset.
  return jenis.indexOf("text/html") === -1;
}

self.addEventListener("install", (ev) => {
  ev.waitUntil(
    caches
      .open(VERSI)
      .then((cache) =>
        // Tambah satu demi satu: satu aset hilang tidak menggagalkan pemasangan.
        Promise.all(
          RANGKA.map((laluan) =>
            fetch(laluan, { cache: "no-cache" })
              .then((resp) => {
                if (resp && resp.ok) return cache.put(laluan, resp);
                return null;
              })
              .catch(() => null)
          )
        )
      )
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (ev) => {
  ev.waitUntil(
    caches
      .keys()
      .then((kunci) => Promise.all(kunci.filter((k) => k !== VERSI).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (ev) => {
  const req = ev.request;
  if (req.method !== "GET") return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  // API dan WebSocket mesti sentiasa hidup: cache akan memulangkan data basi
  // yang menyamar sebagai keadaan sebenar.
  if (url.pathname.startsWith("/api") || url.pathname.startsWith("/ws")) return;

  ev.respondWith(
    (async () => {
      try {
        const resp = await fetch(req);
        if (resp && resp.ok && resp.type === "basic" && sepadan(req, resp)) {
          const cache = await caches.open(VERSI);
          cache.put(req, resp.clone());
        }
        return resp;
      } catch (e) {
        const tersimpan = await caches.match(req);
        if (tersimpan) return tersimpan;
        if (req.mode === "navigate") {
          const shell = await caches.match("/index.html");
          if (shell) return shell;
        }
        return new Response("TUAH tidak bersambung. Semak pelayan dan token.", {
          status: 503,
          headers: { "Content-Type": "text/plain; charset=utf-8" },
        });
      }
    })()
  );
});
