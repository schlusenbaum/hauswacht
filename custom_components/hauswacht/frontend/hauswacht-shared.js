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
`;

/**
 * Knopfleiste unten im Seitenblatt: Speichern, Abbrechen und – wenn `del` einen Text hat – Löschen.
 * `t` holt die Texte (saving, save, cancel). `attr` ist das Daten-Attribut der Knöpfe.
 */
export const saveBar = (t, { busy = false, save = true, del = "", attr = "data-act" } = {}) =>
  `<div class="bar">${save ? `<button class="b p" ${attr}="save" ${busy ? "disabled" : ""}>${esc(busy ? t("saving") : t("save"))}</button>` : ""}
      <button class="b" ${attr}="cancel">${esc(t("cancel"))}</button>
      ${del ? `<button class="b d" ${attr}="delete">${esc(del)}</button>` : ""}</div>`;
