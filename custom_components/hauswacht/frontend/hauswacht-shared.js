// Hauswacht – gemeinsame Bausteine für Einstellungsseite und Karten (Optimierung, Plan Punkt 2).
//
// Laden (behält die Versionsnummer ?v=… der ladenden Datei, damit nach einem Update nie eine
// alte Fassung aus dem Browser-Speicher kommt):
//   const { esc } = await import(`./hauswacht-shared.js${new URL(import.meta.url).search}`);

/** Text sicher in HTML einsetzen (auch in Attributen mit "…" oder '…'). */
export const esc = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

/**
 * Text aus einer Tabelle { de: {…}, en: {…} } holen: erst die Sprache, dann Englisch,
 * sonst der Schlüssel selbst (so fällt ein fehlender Text sofort auf).
 */
export const tr = (table, lang, key) => table[lang]?.[key] ?? table.en[key] ?? key;

/**
 * Fehlerkasten unter einem Feld. `errors` ist die Fehlertext-Tabelle, `code` der Fehlercode
 * (leer = kein Kasten). `fill(text, code)` ergänzt bei Bedarf Einzelheiten.
 */
export const errBox = (errors, code, fill = (text) => text) =>
  code ? `<div class="err">${esc(fill(errors[code] || code, code))}</div>` : "";

/** Grundgerüst der Seitenblätter: Fenster rechts, Felder, Listen, Knopfleiste (früher in hauswacht-panel-edit.js). */
export const SHEET_STYLE = `
  :host { position: fixed; inset: 0; z-index: 10; display: flex; justify-content: flex-end; background: rgba(0,0,0,.35); }
  .sheet { width: min(560px, 100%); height: 100%; overflow-y: auto; box-sizing: border-box; padding: 16px 18px 80px;
    background: var(--card-background-color, #fff); color: var(--primary-text-color); box-shadow: -2px 0 8px rgba(0,0,0,.2); }
  h2 { margin: 4px 0 12px; font-size: 1.2rem; font-weight: 500; }
  label { display: block; font-size: .85rem; color: var(--secondary-text-color); margin: 12px 0 4px; }
  input, select { font: inherit; box-sizing: border-box; width: 100%; padding: 7px 10px; border-radius: 6px;
    border: 1px solid var(--divider-color); background: var(--card-background-color); color: var(--primary-text-color); }
  input.small { width: 110px; }
  .row { display: flex; gap: 8px; align-items: center; padding: 6px 0; border-bottom: 1px solid var(--divider-color); }
  .row .n { flex: 1; min-width: 0; }
  .row .n small { display: block; color: var(--secondary-text-color); overflow: hidden; text-overflow: ellipsis; }
  .row select { width: 160px; }
  .x { background: none; border: none; cursor: pointer; color: var(--secondary-text-color); font-size: 1.2rem; padding: 2px 6px; }
  .results { max-height: 240px; overflow-y: auto; border: 1px solid var(--divider-color); border-radius: 6px; margin-top: 4px; }
  .results div { padding: 6px 10px; cursor: pointer; border-bottom: 1px solid var(--divider-color); }
  .results div:hover { background: var(--secondary-background-color); }
  .results small { color: var(--secondary-text-color); }
  .box { border: 1px solid var(--divider-color); border-radius: 8px; padding: 10px 12px; margin-top: 14px; }
  .muted { color: var(--secondary-text-color); font-size: .85rem; }
  .err { color: var(--error-color, #db4437); font-size: .9rem; margin-top: 6px; }
  .bar { position: sticky; bottom: -80px; display: flex; gap: 8px; padding: 14px 0; background: var(--card-background-color); }
  button.b { font: inherit; padding: 8px 16px; border-radius: 18px; cursor: pointer; border: 1px solid var(--divider-color);
    background: var(--card-background-color); color: var(--primary-text-color); }
  button.p { background: var(--primary-color); border-color: var(--primary-color); color: var(--text-primary-color, #fff); }
  button.d { margin-left: auto; color: var(--error-color, #db4437); }
  .inline { display: flex; gap: 10px; align-items: flex-end; flex-wrap: wrap; }
  .inline > div { flex: none; }
  .chk { display: flex; gap: 8px; align-items: center; padding: 4px 0; }
  .chk input { width: auto; }
  .hwp-list { max-height: 260px; overflow-y: auto; border: 1px solid var(--divider-color); border-radius: 8px; margin-top: 4px; background: var(--card-background-color); }
  .hwp-list[hidden] { display: none; }
  .hwp-i { display: flex; gap: 10px; align-items: flex-start; width: 100%; box-sizing: border-box; text-align: left; border: 0; background: none;
    padding: 6px 10px; font: inherit; color: var(--primary-text-color); cursor: pointer; }
  .hwp-i:hover, .hwp-i:focus { background: var(--secondary-background-color); }
  .hwp-i.on { font-weight: 500; }
  .hwp-i input { width: auto; margin: 3px 0 0; flex: none; }
  .hwp-i small { display: block; font-weight: normal; color: var(--secondary-text-color); font-size: .8rem; word-break: break-all; }
  .hwp-head { position: sticky; top: 0; font-size: .78rem; padding: 4px 10px; background: var(--secondary-background-color); color: var(--secondary-text-color); }
  .hwp-note { padding: 6px 10px; color: var(--secondary-text-color); font-size: .85rem; }
`;

/**
 * Knopfleiste unten im Seitenblatt: Speichern, Abbrechen und – wenn `del` einen Text hat – Löschen.
 * `t` holt die Texte (saving, save, cancel). `attr` ist das Daten-Attribut der Knöpfe.
 */
export const saveBar = (t, { busy = false, save = true, del = "", attr = "data-act" } = {}) =>
  `<div class="bar">${save ? `<button class="b p" ${attr}="save" ${busy ? "disabled" : ""}>${esc(busy ? t("saving") : t("save"))}</button>` : ""}
      <button class="b" ${attr}="cancel">${esc(t("cancel"))}</button>
      ${del ? `<button class="b d" ${attr}="delete">${esc(del)}</button>` : ""}</div>`;

// --- Entitätsauswahl (Plan Punkt 3) -----------------------------------------------------
// Überall gleich: Suchfeld, darunter eine Liste mit Name und – kleiner darunter – Entitäts-ID.
// Mehrfachauswahl mit Häkchen, Einzelauswahl per Klick. Eine Entitäts-ID, die nicht in der
// Liste steht, lässt sich (wo erlaubt) über den Eintrag „„x.y“ übernehmen“ eintragen.
//
//   html: picker({ attrs: 'data-pick="source"', value, choices, multi, free, kinds, lang, placeholder, empty })
//   nach dem Zeichnen: wirePickers(shadowRoot)
//   lesen: pickValue(element mit den attrs) → ID (einzeln, "" = nichts) oder Liste von IDs
//   Jede Änderung löst am Element ein "change"-Ereignis aus.

const PICK_TEXT = {
  de: { search: "Suchen (Name oder Entitäts-ID)", none: "Nichts gefunden.", more: "Weitere Treffer – bitte genauer suchen.", take: "„{id}“ übernehmen", empty: "Keine Einträge vorhanden." },
  en: { search: "Search (name or entity ID)", none: "Nothing found.", more: "More matches – please search more precisely.", take: "Use “{id}”", empty: "No entries available." },
};
const PICK_LIMIT = 200;
const ENTITY_ID = /^[a-z0-9_]+\.[a-z0-9_]+$/;
const pickData = new Map();
let pickCount = 0;

const pickName = (choices, id) => (choices.find((c) => c.id === id) || { name: id || "" }).name;

/** HTML einer Entitätsauswahl. `choices`: [{ id, name }]. `kinds`: Überschriften je Bereich (Domäne). */
export const picker = ({ attrs = "", value, choices = [], multi = false, free = true, kinds = null, lang = "en", placeholder = "", empty = "" }) => {
  const key = String(++pickCount);
  const texts = { ...(PICK_TEXT[lang] || PICK_TEXT.en), ...(empty ? { empty } : {}) };
  pickData.set(key, { choices, multi, free, kinds, texts });
  if (pickData.size > 300) pickData.delete(pickData.keys().next().value);
  const sel = multi ? [...new Set(value || [])] : value || "";
  const list = multi ? pickItems(pickData.get(key), sel, "") : "";
  return `<div class="hwp" ${attrs} data-hwp="${key}" data-sel="${esc(JSON.stringify(sel))}">
    <input class="hwp-q" type="search" autocomplete="off" value="${esc(multi ? "" : pickName(choices, sel))}" placeholder="${esc(placeholder || texts.search)}">
    <div class="hwp-list"${multi ? "" : " hidden"}>${list}</div></div>`;
};

// Getipptes auswerten: leer = nichts, sonst genau passender Name oder ID, sonst (wo erlaubt) eine
// gültige Entitäts-ID, sonst bleibt die bisherige Auswahl
function typedValue(data, text, current) {
  const t = text.trim();
  if (!t) return "";
  const lower = t.toLowerCase();
  const hit = data.choices.find((c) => c.id === t) || data.choices.find((c) => c.name.toLowerCase() === lower);
  if (hit) return hit.id;
  if (data.free && ENTITY_ID.test(lower)) return lower;
  return current;
}

/**
 * Gewählter Wert: ID (Einzelauswahl, "" = nichts) oder Liste von IDs (Mehrfachauswahl).
 * Noch nicht übernommener getippter Text zählt schon – wer tippt und gleich „Speichern“ klickt,
 * bekommt das Getippte, nicht die alte Auswahl.
 */
export const pickValue = (el) => {
  const value = JSON.parse(el.dataset.sel || '""');
  const data = pickData.get(el.dataset.hwp);
  const input = el.querySelector?.(".hwp-q");
  if (!data || data.multi || !input?.dataset.typed) return value;
  return typedValue(data, input.value, value);
};

// Liste zeichnen: gewählte zuerst (Mehrfachauswahl), dann die Treffer
function pickItems(data, sel, filter) {
  const { choices, multi, free, kinds, texts } = data;
  const f = filter.trim().toLowerCase();
  const fits = (c) => !f || c.name.toLowerCase().includes(f) || c.id.toLowerCase().includes(f);
  const chosen = multi ? sel.map((id) => choices.find((c) => c.id === id) || { id, name: id }) : [];
  const rest = choices.filter((c) => (!multi || !sel.includes(c.id)) && fits(c));
  const shown = rest.slice(0, PICK_LIMIT);
  const row = (c) => {
    // Einträge wie „überspringen“ (ID mit „__“) sind keine Entitäten – ohne ID darunter
    const text = `${esc(c.name)}${c.name !== c.id && !c.id.startsWith("__") ? `<small>${esc(c.id)}</small>` : ""}`;
    return multi
      ? `<label class="hwp-i"><input type="checkbox" data-hwid="${esc(c.id)}" ${sel.includes(c.id) ? "checked" : ""}><span>${text}</span></label>`
      : `<button type="button" tabindex="-1" class="hwp-i${c.id === sel ? " on" : ""}" data-hwid="${esc(c.id)}"><span>${text}</span></button>`;
  };
  let last = null;
  const head = (c) => {
    if (!kinds) return "";
    const domain = c.id.split(".")[0];
    if (domain === last) return "";
    last = domain;
    return `<div class="hwp-head">${esc(kinds[domain] || domain)}</div>`;
  };
  const typed = filter.trim().toLowerCase();
  const take =
    free && ENTITY_ID.test(typed) && !choices.some((c) => c.id === typed) && !(multi ? sel.includes(typed) : sel === typed)
      ? `<button type="button"${multi ? "" : ' tabindex="-1"'} class="hwp-i" data-hwid="${esc(typed)}"><span>${esc(texts.take.replace("{id}", typed))}</span></button>`
      : "";
  const body = chosen.map(row).join("") + take + shown.map((c) => head(c) + row(c)).join("");
  const note = !choices.length && !chosen.length && !take ? texts.empty : !body ? texts.none : rest.length > shown.length ? texts.more : "";
  return body + (note ? `<div class="hwp-note">${esc(note)}</div>` : "");
}

/** Alle Entitätsauswahlen in `root` bedienbar machen (nach jedem Zeichnen aufrufen). */
export function wirePickers(root) {
  root.querySelectorAll("[data-hwp]").forEach((box) => {
    const data = pickData.get(box.dataset.hwp);
    if (!data || box._hwpWired) return;
    box._hwpWired = true;
    const input = box.querySelector(".hwp-q");
    const list = box.querySelector(".hwp-list");
    const sel = () => JSON.parse(box.dataset.sel || '""');
    const set = (value) => {
      box.dataset.sel = JSON.stringify(value);
      box.dispatchEvent(new Event("change", { bubbles: true }));
    };
    const draw = () => (list.innerHTML = pickItems(data, sel(), data.multi || input.dataset.typed ? input.value : ""));
    // Eigene Eingaben im Suchfeld nicht als Änderung der Seite melden – die Auswahl meldet sich selbst
    input.addEventListener("change", (ev) => ev.stopPropagation());
    input.addEventListener("input", () => {
      input.dataset.typed = "1";
      draw();
      list.hidden = false;
    });
    if (data.multi) {
      // Das change der Häkchen nicht weitergeben – die Auswahl meldet sich selbst (sonst doppelt)
      list.addEventListener("change", (ev) => ev.stopPropagation());
      // click statt change: kommt vor den input-/change-Ereignissen, die die Seite selbst abhört
      list.addEventListener("click", (ev) => {
        const target = ev.target;
        if (target.matches?.('input[type="checkbox"][data-hwid]')) {
          const id = target.dataset.hwid;
          const now = sel().filter((x) => x !== id);
          set(target.checked ? [...now, id] : now);
          return;
        }
        const take = target.closest?.("button[data-hwid]");
        if (!take) return;
        set([...sel(), take.dataset.hwid]);
        input.value = "";
        draw();
      });
      return;
    }
    const choose = (id) => {
      input.value = pickName(data.choices, id);
      delete input.dataset.typed;
      list.hidden = true;
      if (id !== sel()) set(id);
    };
    // Getipptes übernehmen: leer = nichts, sonst genau passender Name oder ID, sonst eine gültige ID
    const resolve = () => {
      if (input.dataset.typed) choose(typedValue(data, input.value, sel()));
    };
    input.addEventListener("focus", () => {
      draw();
      list.hidden = false;
    });
    input.addEventListener("blur", () => setTimeout(() => {
      if (!box.isConnected) return;
      list.hidden = true;
      resolve();
    }, 150));
    input.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") list.hidden = true;
      if (ev.key === "Enter") {
        ev.preventDefault();
        const hits = list.querySelectorAll("button[data-hwid]");
        if (hits.length === 1) choose(hits[0].dataset.hwid);
        else resolve();
      }
    });
    // mousedown statt click: sonst schließt das Verlassen des Feldes die Liste vor dem Klick
    // (auch auf dem Rand oder Scrollbalken der Liste bleibt das Feld aktiv)
    list.addEventListener("mousedown", (ev) => {
      ev.preventDefault();
      const item = ev.target.closest("button[data-hwid]");
      if (item) choose(item.dataset.hwid);
    });
  });
}
