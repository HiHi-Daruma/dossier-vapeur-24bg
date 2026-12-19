"use strict";
/* Le Cadeau — logique client.
   Aucun code eShop n'est présent ici : ils sont dans payloads.json, chiffrés en
   AES-GCM avec une clé PBKDF2-SHA256 dérivée de « code d'accès | réponse ». */

const STORE = "cadeau-vapeur-v1";
const NOMS = ["laiton", "ebene", "verre", "cuivre", "ivoire"];

const BOITES = [
  { nom: "Laiton", cls: "b-laiton", txt: "Les boîtes Verre et Cuivre ne sont pas du même camp." },
  { nom: "Ébène", cls: "b-ebene", txt: "Plus de boîtes mentent que ne disent la vérité." },
  { nom: "Verre", cls: "b-verre", txt: "Le cadeau est dans une boîte voisine de la mienne." },
  { nom: "Cuivre", cls: "b-cuivre", txt: "Le cadeau est dans une boîte qui ment." },
  { nom: "Ivoire", cls: "b-ivoire", txt: "La boîte Verre dit la vérité." },
];

// Indices du picross (générés par scripts/design_picross.py).
const PICROSS = {
  rows: [[5], [7], [9], [1, 3, 1], [5, 1, 5], [3, 2, 2, 3], [4, 1, 1, 1, 4], [4, 1, 1, 1, 4], [4, 1, 4], [13], [7], [1, 1], [3, 3], [5, 5], [3, 3, 3]],
  cols: [[3], [6, 1], [7, 3], [1, 6, 4], [2, 1, 2, 3], [3, 4, 2, 1], [4, 1, 2, 1], [5, 5, 1], [4, 1, 2, 1], [3, 4, 2, 1], [2, 1, 2, 3], [1, 6, 4], [7, 3], [6, 1], [3]],
};

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];

// ---------- État persistant ----------
let state = load();
function load() {
  try { return Object.assign({ acces: null, codes: {}, grid: null }, JSON.parse(localStorage.getItem(STORE) || "{}")); }
  catch { return { acces: null, codes: {}, grid: null }; }
}
function save() { try { localStorage.setItem(STORE, JSON.stringify(state)); } catch {} }

// ---------- Crypto ----------
// Identique à normalize() dans scripts/kit.py.
function normalize(s) {
  return s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]/g, "");
}
const b64 = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
let payloads = null;
async function getPayloads() {
  if (!payloads) {
    const r = await fetch("payloads.json", { cache: "no-store" });
    if (!r.ok) throw new Error("payloads");
    payloads = await r.json();
  }
  return payloads;
}
async function unseal(pw, p, iterations) {
  const base = await crypto.subtle.importKey("raw", new TextEncoder().encode(pw), "PBKDF2", false, ["deriveKey"]);
  const key = await crypto.subtle.deriveKey(
    { name: "PBKDF2", hash: "SHA-256", salt: b64(p.salt), iterations },
    base, { name: "AES-GCM", length: 256 }, false, ["decrypt"]);
  const pt = await crypto.subtle.decrypt({ name: "AES-GCM", iv: b64(p.iv) }, key, b64(p.ciphertext));
  return new TextDecoder().decode(pt);
}
async function tryUnseal(pw, which) {
  const P = await getPayloads();
  const p = which === "acces" ? P.acces : P.enigmes[which];
  try { return await unseal(pw, p, P.kdf.iterations); } catch { return null; }
}

async function withBusy(fn) {
  const busy = $("#busy");
  busy.hidden = false;
  const t0 = Date.now();
  try { return await fn(); }
  finally {
    const wait = Math.max(0, 900 - (Date.now() - t0)); // laisse tourner l'engrenage
    setTimeout(() => (busy.hidden = true), wait);
    await new Promise((r) => setTimeout(r, wait));
  }
}

// ---------- Navigation ----------
function show(id) {
  $$(".view").forEach((v) => (v.hidden = v.id !== id));
  window.scrollTo(0, 0);
  if (id === "v-hub") refreshHub();
}
document.addEventListener("click", (e) => {
  const go = e.target.closest("[data-go]");
  if (go) show(go.dataset.go);
});

function refreshHub() {
  $("#c-boites").classList.toggle("solved", !!state.codes.boites);
  $("#c-picross").classList.toggle("solved", !!state.codes.picross);
}

function msg(id, text, kind) {
  const m = $(id);
  m.textContent = text;
  m.className = "msg" + (kind ? " " + kind : "");
}

function cooldown(btn, seconds) {
  btn.disabled = true;
  const label = btn.textContent;
  let n = seconds;
  btn.textContent = `Patience… ${n}`;
  const t = setInterval(() => {
    n -= 1;
    if (n <= 0) { clearInterval(t); btn.disabled = false; btn.textContent = label; }
    else btn.textContent = `Patience… ${n}`;
  }, 1000);
}

function reveal(which) {
  const box = $("#r-" + which);
  box.replaceChildren($("#t-reveal").content.cloneNode(true));
  $("[data-code]", box).textContent = state.codes[which];
  $("[data-copy]", box).addEventListener("click", () => copy(state.codes[which], $("[data-copied]", box)));
  box.hidden = false;
}
function revealNow(which) {
  reveal(which);
  $("#r-" + which).scrollIntoView({ behavior: "smooth", block: "center" });
}

async function copy(text, out) {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    // Repli pour anciens navigateurs : sélection manuelle.
    const ta = document.createElement("textarea");
    ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
    document.body.appendChild(ta); ta.select(); ta.setSelectionRange(0, text.length);
    try { document.execCommand("copy"); } catch {}
    ta.remove();
  }
  out.textContent = "Copié ✓";
  setTimeout(() => (out.textContent = ""), 2500);
}

// ---------- Écran d'accès ----------
$("#i-acces").addEventListener("input", (e) => {
  const raw = e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 8);
  e.target.value = raw.length > 4 ? raw.slice(0, 4) + "-" + raw.slice(4) : raw;
});
$("#f-acces").addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = $("button", e.target);
  const code = normalize($("#i-acces").value);
  if (code.length !== 8) return msg("#m-acces", "Le code comporte 8 caractères.", "err");
  let ok;
  try { ok = await withBusy(() => tryUnseal(code + "|dossier", "acces")); }
  catch { return msg("#m-acces", "Impossible de charger le dossier. Vérifiez la connexion.", "err"); }
  if (ok !== "DOSSIER-OUVERT") {
    msg("#m-acces", "Ce code ne correspond pas à ce dossier.", "err");
    return cooldown(btn, 3);
  }
  state.acces = code; save();
  msg("#m-acces", "");
  show("v-hub");
});

// ---------- Énigme I : les cinq coffrets ----------
function buildBoites() {
  const f = $("#f-boites");
  BOITES.forEach((b, i) => {
    const d = document.createElement("fieldset");
    d.className = "boxcard";
    d.innerHTML = `
      <div class="head ${b.cls}"><i></i><b>${b.nom}</b><small>n° ${i + 1} en partant de la gauche</small></div>
      <blockquote>« ${b.txt} »</blockquote>
      <div class="seg">
        <label><input type="radio" name="camp${i}" value="v" required>Dit vrai</label>
        <label><input type="radio" name="camp${i}" value="f">Ment</label>
      </div>
      <label class="gift"><input type="radio" name="cadeau" value="${i}" required>🎁 Le cadeau est ici</label>`;
    f.appendChild(d);
  });
  const btn = document.createElement("button");
  btn.className = "btn"; btn.type = "submit"; btn.textContent = "Rendre le verdict";
  f.appendChild(btn);

  f.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(f);
    const camps = BOITES.map((_, i) => fd.get("camp" + i));
    const g = fd.get("cadeau");
    if (camps.includes(null) || g === null) {
      return msg("#m-boites", "Rendez un verdict pour chaque boîte et désignez celle du cadeau.", "err");
    }
    const answer = NOMS[+g] + camps.join("");
    const code = await withBusy(() => tryUnseal(state.acces + "|" + normalize(answer), "boites"));
    if (!code) {
      msg("#m-boites", "Le mécanisme reste bloqué… Quelque chose cloche dans ce raisonnement.", "err");
      return cooldown(btn, 5);
    }
    state.codes.boites = code; save();
    msg("#m-boites", "Raisonnement impeccable, Inspectrice !", "ok");
    btn.hidden = true;
    $$("input", f).forEach((x) => (x.disabled = true));
    revealNow("boites");
  });
}

// ---------- Énigme II : picross ----------
let tool = 1; // 1 = noircir, 2 = croix
function buildPicross() {
  const N = PICROSS.rows.length;
  const el = $("#nono");
  if (!Array.isArray(state.grid) || state.grid.length !== N * N) state.grid = Array(N * N).fill(0);
  el.innerHTML = "";
  el.style.setProperty("--n", N);
  const corner = document.createElement("div"); corner.className = "corner"; el.appendChild(corner);
  PICROSS.cols.forEach((c, x) => {
    const d = document.createElement("div");
    d.className = "cclue"; d.style.gridColumn = x + 2; d.style.gridRow = 1;
    d.innerHTML = c.map((n) => `<span>${n}</span>`).join("");
    el.appendChild(d);
  });
  PICROSS.rows.forEach((r, y) => {
    const d = document.createElement("div");
    d.className = "rclue" + (y % 2 ? "" : " alt"); d.style.gridRow = y + 2; d.style.gridColumn = 1;
    d.innerHTML = r.map((n) => `<span>${n}</span>`).join("");
    el.appendChild(d);
    for (let x = 0; x < N; x++) {
      const c = document.createElement("div");
      c.className = "cell"
        + (x === 0 ? " eL" : "") + (y === 0 ? " eT" : "")
        + (x === N - 1 ? " eR" : (x + 1) % 5 === 0 ? " gR" : "")
        + (y === N - 1 ? " eB" : (y + 1) % 5 === 0 ? " gB" : "");
      c.style.gridRow = y + 2; c.style.gridColumn = x + 2;
      c.dataset.i = y * N + x;
      el.appendChild(c);
    }
  });
  paintAll();

  // Remplissage au doigt : la première case touchée fixe l'action (poser / effacer).
  let painting = null;
  const cellAt = (e) => {
    const t = document.elementFromPoint(e.clientX, e.clientY);
    return t && t.classList.contains("cell") && el.contains(t) ? t : null;
  };
  const apply = (c) => {
    const i = +c.dataset.i;
    if (state.grid[i] !== painting) { state.grid[i] = painting; paint(c); }
  };
  // Position (x, y) dans la grille à partir des coordonnées du doigt.
  const cells = $$(".cell", el);
  let origin = null, axis = null, last = null;
  const pos = (e) => {
    const r0 = cells[0].getBoundingClientRect(), r9 = cells[N * N - 1].getBoundingClientRect();
    const w = (r9.right - r0.left) / N, h = (r9.bottom - r0.top) / N;
    const clamp = (v) => Math.max(0, Math.min(N - 1, v));
    return { x: clamp(Math.floor((e.clientX - r0.left) / w)), y: clamp(Math.floor((e.clientY - r0.top) / h)) };
  };
  el.addEventListener("pointerdown", (e) => {
    const c = cellAt(e); if (!c) return;
    e.preventDefault();
    el.setPointerCapture(e.pointerId);
    painting = state.grid[+c.dataset.i] === tool ? 0 : tool;
    const i = +c.dataset.i;
    origin = last = { x: i % N, y: Math.floor(i / N) };
    axis = null;
    apply(c);
  });
  el.addEventListener("pointermove", (e) => {
    if (painting === null) return;
    let p = pos(e);
    // Le trait reste sur la ligne ou la colonne choisie au premier déplacement.
    if (!axis && (p.x !== origin.x || p.y !== origin.y)) axis = Math.abs(p.x - origin.x) >= Math.abs(p.y - origin.y) ? "row" : "col";
    if (axis === "row") p = { x: p.x, y: origin.y };
    if (axis === "col") p = { x: origin.x, y: p.y };
    // Remplit aussi les cases survolées trop vite.
    const dx = Math.sign(p.x - last.x), dy = Math.sign(p.y - last.y);
    while (last.x !== p.x || last.y !== p.y) {
      last = { x: last.x + (last.x !== p.x ? dx : 0), y: last.y + (last.y !== p.y ? dy : 0) };
      apply(cells[last.y * N + last.x]);
    }
  });
  const end = () => { if (painting !== null) { painting = null; save(); } };
  el.addEventListener("pointerup", end);
  el.addEventListener("pointercancel", end);
  el.addEventListener("contextmenu", (e) => e.preventDefault());

  $$(".tool").forEach((b) => b.addEventListener("click", () => {
    tool = +b.dataset.tool;
    $$(".tool").forEach((o) => { o.classList.toggle("on", o === b); o.setAttribute("aria-checked", o === b); });
  }));
  $("#b-clear").addEventListener("click", () => {
    if (!confirm("Effacer toute la grille ?")) return;
    state.grid.fill(0); save(); paintAll();
  });

  const f = $("#f-picross");
  f.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = $("button", f);
    const ans = normalize($("#i-picross").value);
    if (!ans) return msg("#m-picross", "Un mot, Inspectrice.", "err");
    const code = await withBusy(() => tryUnseal(state.acces + "|" + ans, "picross"));
    if (!code) {
      msg("#m-picross", "Ce n'est pas ce que montre le portrait…", "err");
      return cooldown(btn, 3);
    }
    state.codes.picross = code; save();
    msg("#m-picross", "Portrait identifié !", "ok");
    f.hidden = true;
    revealNow("picross");
  });
}
function paint(c) {
  const v = state.grid[+c.dataset.i];
  c.classList.toggle("on", v === 1);
  c.classList.toggle("x", v === 2);
}
function paintAll() { $$("#nono .cell").forEach(paint); }

// ---------- Réinitialisation ----------
$("#b-reset").addEventListener("click", () => {
  if (!confirm("Tout réinitialiser ? Les codes déjà révélés seront masqués (il faudra résoudre à nouveau les énigmes).")) return;
  localStorage.removeItem(STORE);
  location.reload();
});

// ---------- Démarrage ----------
buildBoites();
buildPicross();
if (state.codes.boites) {
  $$("#f-boites input").forEach((x) => (x.disabled = true));
  $("#f-boites .btn").hidden = true;
  reveal("boites");
}
if (state.codes.picross) { $("#f-picross").hidden = true; reveal("picross"); }
show(state.acces ? "v-hub" : "v-acces");
if (!window.crypto || !crypto.subtle) {
  msg("#m-acces", "Ce navigateur ne permet pas d'ouvrir le dossier (ouvrez le lien en https).", "err");
}
