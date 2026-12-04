// Hauswacht – gemeinsame Bausteine für Einstellungsseite und Karten (Optimierung, Plan Punkt 2).
//
// Laden (behält die Versionsnummer ?v=… der ladenden Datei, damit nach einem Update nie eine
// alte Fassung aus dem Browser-Speicher kommt):
//   const { esc } = await import(`./hauswacht-shared.js${new URL(import.meta.url).search}`);

/** Text sicher in HTML einsetzen (auch in Attributen mit "…" oder '…'). */
export const esc = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
