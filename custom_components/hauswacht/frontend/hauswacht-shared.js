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
