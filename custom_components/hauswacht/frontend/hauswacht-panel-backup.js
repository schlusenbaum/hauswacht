// Hauswacht – Einstellungsseite: Sichern und wiederherstellen (ADR 0024).
//
// Seitenblatt <hauswacht-backup-editor> mit zwei Arten:
// - export: Abschnitte wählen, PINs und Karten nur mit Passwort, Datei herunterladen
// - import: vier Schritte – Datei wählen, Auswahl, Zuordnen, Vorschau und übernehmen
// Geschrieben wird nur über hauswacht/backup/apply (mit Vorschau vorher). Es wird nichts geschaltet.

// Gemeinsam mit den anderen Dateien (hauswacht-shared.js)
const { esc: be, SHEET_STYLE, picker, pickValue, wirePickers } = await import(`./hauswacht-shared.js${new URL(import.meta.url).search}`);

const BT = {
  de: {
    exportTitle: "Sicherung erstellen",
    exportText: "Speichert deine Einstellungen in einer Datei – zum Sichern vor Experimenten, für den Umzug auf eine neue Installation oder als Vorlage für andere. Messwerte und der aktuelle Zustand (scharf/unscharf) sind nicht dabei.",
    exportWarn: "Die Datei enthält Namen, Entitäts-IDs und eure Abläufe. Gib sie nur Menschen, denen du das zeigen willst. Für ein Beispiel an andere: PINs und Karten nicht mitnehmen.",
    sectionsTitle: "Was soll in die Datei?",
    secrets: "PINs, Karten und Aktions-Codes mitnehmen (verschlüsselt)",
    secretsWarn: "Nur mit Passwort: Ohne das Passwort kann niemand die PINs und Karten aus der Datei lesen – auch du nicht. Gut merken!",
    password: "Passwort (mindestens 8 Zeichen)",
    password2: "Passwort wiederholen",
    download: "Datei herunterladen",
    importTitle: "Sicherung einspielen",
    step: "Schritt {n} von 4",
    s1: "Datei wählen",
    s1Text: "Wähle eine Sicherungsdatei (hauswacht-sicherung-….json). Hauswacht prüft sie zuerst – geändert wird erst im letzten Schritt.",
    pick: "Datei wählen …",
    fileInfo: "Sicherung vom {d}, Hauswacht {v}",
    same: "Von diesem System – Entitäten und Geräte passen meist ohne Zuordnen.",
    other: "Von einem anderen System – fehlende Entitäten ordnest du im nächsten Schritt zu.",
    hasSecrets: "Enthält verschlüsselte PINs und Karten.",
    s2: "Auswählen",
    s2Text: "Was soll übernommen werden? „Ersetzen“ tauscht den Abschnitt aus. „Hinzufügen“ (bei Meldergruppen, Profilen und Regeln) behält deine und fügt die aus der Datei dazu – gleiche Namen bekommen „(importiert)“.",
    replace: "ersetzen",
    add: "hinzufügen",
    profilesPick: "Welche Profile?",
    secretsPassword: "Passwort der Sicherung (für PINs und Karten)",
    secretsSkip: "Ohne Passwort: PINs und Karten der Benutzer, die es hier schon gibt, bleiben erhalten; neue Benutzer haben keinen PIN.",
    s3: "Zuordnen",
    s3Text: "Diese Entitäten, Geräte oder Konten gibt es hier nicht. Wähle jeweils eine vorhandene oder „überspringen“ – dann fällt der Eintrag weg.",
    s3None: "Alles da – nichts zuzuordnen.",
    skip: "überspringen",
    keep: "wie gesichert lassen",
    kinds: { entity: "Entität", notify: "Benachrichtigung", device: "Gerät", user: "Home-Assistant-Konto" },
    s4: "Vorschau",
    s4Text: "Das ändert sich. Erst „Übernehmen“ schreibt – vorher legt Hauswacht den jetzigen Stand ab, damit du den Import rückgängig machen kannst.",
    changed: "Geändert",
    nothing: "Nichts ändert sich.",
    addedL: "Neu hinzugefügt",
    addedKinds: { zones: "Meldergruppen", profiles: "Profile", rules: "Regeln" },
    notesL: "Hinweise",
    findingsL: "Der Check-up hätte danach diese neuen Hinweise",
    apply: "Übernehmen",
    next: "Weiter",
    back: "Zurück",
    cancel: "Abbrechen",
    close: "Schließen",
    busy: "Einen Moment …",
    sections: {
      sensors: "Meldergruppen und Melder",
      profiles: "Profile",
      rules: "Auslöseregeln",
      always_active: "Immer aktiv",
      sirens: "Sirenen (ohne Freigabe der echten Sirenen)",
      notifications: "Benachrichtigungen und Sprachausgabe",
      users: "Benutzer und Rechte",
      controls: "Bedienfelder und Aktions-Codes",
      presence: "Anwesenheit und Einstellungen der Messwerte",
      areas: "Bereiche",
      system: "System",
    },
    notes: {
      missing_group: "„{profile}“: {count} Meldergruppe(n) fehlen und fallen weg.",
      missing_rule: "„{profile}“: {count} Regel(n) fehlen und fallen weg.",
      missing_area: "„{profile}“: Der Bereich fehlt – das Profil kommt in den Hauptbereich.",
      missing_reminder_profile: "Das Profil der Erinnerung fehlt – die Erinnerung schaltet kein Profil.",
      missing_code_profile: "Aktions-Code „{code}“: Das Profil fehlt – der Code fällt weg.",
      code_without_digits: "Aktions-Code „{code}“ hat keinen Code (nicht mitgesichert) – bitte neu vergeben.",
    },
    errors: {
      not_a_backup: "Das ist keine Hauswacht-Sicherung.",
      too_new: "Die Sicherung stammt aus einer neueren Hauswacht-Version. Bitte erst Hauswacht aktualisieren.",
      wrong_password: "Das Passwort passt nicht.",
      password_short: "Das Passwort ist zu kurz (mindestens 8 Zeichen).",
      password_mismatch: "Die Passwörter sind nicht gleich.",
      disarm_first: "Bitte erst alle Bereiche unscharf schalten.",
      changed_elsewhere: "Die Einstellungen wurden inzwischen geändert. Bitte die Vorschau neu laden.",
      invalid: "Die Sicherung lässt sich nicht übernehmen (Aufbau fehlerhaft).",
      unreadable: "Die Datei lässt sich nicht lesen (kein gültiges JSON).",
      no_section: "Bitte mindestens einen Abschnitt wählen.",
    },
  },
  en: {
    exportTitle: "Create backup",
    exportText: "Saves your settings to a file – as a backup before experiments, for moving to a new installation or as a template for others. Measurements and the current state (armed/disarmed) are not included.",
    exportWarn: "The file contains names, entity IDs and your routines. Only give it to people you want to show this to. For an example for others: do not include PINs and cards.",
    sectionsTitle: "What should go into the file?",
    secrets: "Include PINs, cards and action codes (encrypted)",
    secretsWarn: "Only with a password: without it nobody can read the PINs and cards from the file – not even you. Remember it well!",
    password: "Password (at least 8 characters)",
    password2: "Repeat password",
    download: "Download file",
    importTitle: "Restore backup",
    step: "Step {n} of 4",
    s1: "Choose file",
    s1Text: "Choose a backup file (hauswacht-sicherung-….json). Hauswacht checks it first – nothing is changed before the last step.",
    pick: "Choose file …",
    fileInfo: "Backup from {d}, Hauswacht {v}",
    same: "From this system – entities and devices usually match without mapping.",
    other: "From another system – you map missing entities in the next step.",
    hasSecrets: "Contains encrypted PINs and cards.",
    s2: "Select",
    s2Text: "What should be taken over? “Replace” swaps the section. “Add” (for sensor groups, profiles and rules) keeps yours and adds those from the file – equal names get “(imported)”.",
    replace: "replace",
    add: "add",
    profilesPick: "Which profiles?",
    secretsPassword: "Password of the backup (for PINs and cards)",
    secretsSkip: "Without the password: PINs and cards of users that already exist here are kept; new users have no PIN.",
    s3: "Map",
    s3Text: "These entities, devices or accounts do not exist here. Choose an existing one each or “skip” – then the entry is dropped.",
    s3None: "Everything is there – nothing to map.",
    skip: "skip",
    keep: "keep as saved",
    kinds: { entity: "Entity", notify: "Notification", device: "Device", user: "Home Assistant account" },
    s4: "Preview",
    s4Text: "This changes. Only “Apply” writes – before that Hauswacht saves the current state so you can undo the import.",
    changed: "Changed",
    nothing: "Nothing changes.",
    addedL: "Newly added",
    addedKinds: { zones: "Sensor groups", profiles: "Profiles", rules: "Rules" },
    notesL: "Notes",
    findingsL: "The check-up would then have these new hints",
    apply: "Apply",
    next: "Next",
    back: "Back",
    cancel: "Cancel",
    close: "Close",
    busy: "One moment …",
    sections: {
      sensors: "Sensor groups and sensors",
      profiles: "Profiles",
      rules: "Trigger rules",
      always_active: "Always active",
      sirens: "Sirens (without enabling the real sirens)",
      notifications: "Notifications and speech",
      users: "Users and rights",
      controls: "Control panels and action codes",
      presence: "Presence and measurement settings",
      areas: "Areas",
      system: "System",
    },
    notes: {
      missing_group: "“{profile}”: {count} sensor group(s) are missing and are dropped.",
      missing_rule: "“{profile}”: {count} rule(s) are missing and are dropped.",
      missing_area: "“{profile}”: the area is missing – the profile goes to the main area.",
      missing_reminder_profile: "The reminder profile is missing – the reminder arms no profile.",
      missing_code_profile: "Action code “{code}”: the profile is missing – the code is dropped.",
      code_without_digits: "Action code “{code}” has no code (not backed up) – please set it again.",
    },
    errors: {
      not_a_backup: "This is not a Hauswacht backup.",
      too_new: "The backup comes from a newer Hauswacht version. Please update Hauswacht first.",
      wrong_password: "The password does not match.",
      password_short: "The password is too short (at least 8 characters).",
      password_mismatch: "The passwords are not the same.",
      disarm_first: "Please disarm all areas first.",
      changed_elsewhere: "The settings were changed in the meantime. Please reload the preview.",
      invalid: "The backup cannot be applied (broken structure).",
      unreadable: "The file cannot be read (no valid JSON).",
      no_section: "Please choose at least one section.",
    },
  },
};

const SECTIONS = ["sensors", "profiles", "rules", "always_active", "sirens", "notifications", "users", "controls", "presence", "areas", "system"];
const ADDABLE = ["sensors", "profiles", "rules"];

const BACKUP_STYLE = `
  .warn { border: 1px solid var(--warning-color, #ff9800); border-radius: 8px; padding: 8px 10px; margin: 8px 0; font-size: .9rem; }
  .err { color: var(--error-color, #db4437); margin: 8px 0; }
  .row { display: flex; align-items: center; gap: 8px; margin: 4px 0; min-height: 36px; }
  .row input[type="checkbox"] { width: auto; flex: none; margin: 0; }
  .row select { width: auto; flex: none; margin: 0; }
  .row .n { flex: 1; text-align: left; }
  .map { border-bottom: 1px solid var(--divider-color); padding: 6px 0; }
  .map code { font-size: .85rem; word-break: break-all; }
  ul { margin: 4px 0 8px 18px; padding: 0; }
  .stepno { color: var(--secondary-text-color); font-size: .85rem; }
`;

class HauswachtBackupEditor extends HTMLElement {
  // open({hass, kind: "export"|"import", lang, save(name, text)})
  open(options) {
    Object.assign(this, options);
    this._error = null;
    this._busy = false;
    this._step = 1;
    this._sections = new Set(SECTIONS);
    this._secrets = false;
    this._modes = {};
    this._profiles = null;
    this._mapping = {};
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this._render();
  }

  _t(key) {
    const lang = (this.lang || "de").startsWith("de") ? "de" : "en";
    return BT[lang][key] ?? BT.de[key];
  }

  _render() {
    const body = this.kind === "export" ? this._exportForm() : this._importForm();
    const top = this.shadowRoot.querySelector(".sheet")?.scrollTop || 0;
    this.shadowRoot.innerHTML = `<style>${SHEET_STYLE + BACKUP_STYLE}</style><div class="sheet">${body}
      ${this._error ? `<div class="err">${be(this._t("errors")[this._error] || this._error)}</div>` : ""}
      <div class="bar">${this._buttons()}</div></div>`;
    this.shadowRoot.querySelector(".sheet").scrollTop = top;
    window.HauswachtDocs?.decorate(this.shadowRoot, "backup", this.lang);
    this.onclick = (ev) => {
      if (ev.composedPath()[0] === this) this._close();
    };
    this._wire();
  }

  _buttons() {
    const b = (act, label, primary) => `<button class="b${primary ? " p" : ""}" data-act="${act}" ${this._busy ? "disabled" : ""}>${be(this._busy && primary ? this._t("busy") : label)}</button>`;
    if (this.kind === "export") return b("download", this._t("download"), true) + b("cancel", this._t("cancel"));
    const back = this._step > 1 ? b("back", this._t("back")) : "";
    if (this._step === 1) return b("cancel", this._t("cancel"));
    if (this._step === 4) return b("apply", this._t("apply"), true) + back + b("cancel", this._t("cancel"));
    return b("next", this._t("next"), true) + back + b("cancel", this._t("cancel"));
  }

  _sectionBoxes(available, withMode) {
    return available
      .map((s) => {
        const on = this._sections.has(s);
        const mode = withMode && ADDABLE.includes(s)
          ? `<select data-mode="${s}"><option value="replace" ${this._modes[s] !== "add" ? "selected" : ""}>${be(this._t("replace"))}</option><option value="add" ${this._modes[s] === "add" ? "selected" : ""}>${be(this._t("add"))}</option></select>`
          : withMode ? `<span class="muted">${be(this._t("replace"))}</span>` : "";
        return `<div class="row"><input type="checkbox" data-sec="${s}" ${on ? "checked" : ""}><span class="n">${be(this._t("sections")[s])}</span>${mode}</div>`;
      })
      .join("");
  }

  // --- Export ---------------------------------------------------------------

  _exportForm() {
    return `<h2>${be(this._t("exportTitle"))}</h2>
      <div class="muted">${be(this._t("exportText"))}</div>
      <div class="warn">${be(this._t("exportWarn"))}</div>
      <label>${be(this._t("sectionsTitle"))}</label>${this._sectionBoxes(SECTIONS, false)}
      <div class="row" style="margin-top:12px"><input type="checkbox" data-secrets ${this._secrets ? "checked" : ""}><span class="n">${be(this._t("secrets"))}</span></div>
      ${this._secrets ? `<div class="warn">${be(this._t("secretsWarn"))}</div>
        <label>${be(this._t("password"))}</label><input type="password" data-pw autocomplete="new-password">
        <label>${be(this._t("password2"))}</label><input type="password" data-pw2 autocomplete="new-password">` : ""}`;
  }

  async _download() {
    const sections = SECTIONS.filter((s) => this._sections.has(s));
    if (!sections.length) return this._fail("no_section");
    let password = null;
    if (this._secrets) {
      password = this.shadowRoot.querySelector("[data-pw]")?.value || "";
      const again = this.shadowRoot.querySelector("[data-pw2]")?.value || "";
      if (password.length < 8) return this._fail("password_short");
      if (password !== again) return this._fail("password_mismatch");
    }
    await this._call({ type: "hauswacht/backup/export", sections, password }, (r) => {
      this.save(r.filename, JSON.stringify(r.backup, null, 2));
      this._close();
    });
  }

  // --- Import ---------------------------------------------------------------

  _importForm() {
    const head = `<h2>${be(this._t("importTitle"))}</h2><div class="stepno">${be(this._t("step").replace("{n}", this._step))} – ${be(this._t(`s${this._step}`))}</div>`;
    return head + [null, () => this._step1(), () => this._step2(), () => this._step3(), () => this._step4()][this._step]();
  }

  _infoHtml() {
    const i = this._info;
    if (!i) return "";
    const date = i.created ? new Date(i.created).toLocaleString(this.lang || undefined) : "–";
    return `<div class="warn">${be(this._t("fileInfo").replace("{d}", date).replace("{v}", i.version || "–"))}<br>
      ${be(this._t(i.same_system ? "same" : "other"))}${i.has_secrets ? `<br>${be(this._t("hasSecrets"))}` : ""}</div>`;
  }

  _step1() {
    return `<div class="muted">${be(this._t("s1Text"))}</div>
      <div class="tool"><input type="file" accept=".json,application/json" data-file></div>${this._infoHtml()}`;
  }

  _step2() {
    const i = this._info;
    const profiles = i.sections.includes("profiles") && this._sections.has("profiles") && i.profiles.length
      ? `<label>${be(this._t("profilesPick"))}</label>${i.profiles
          .map((p) => `<div class="row"><input type="checkbox" data-prof="${be(p.id)}" ${!this._profiles || this._profiles.has(p.id) ? "checked" : ""}><span class="n">${be(p.name)}</span></div>`)
          .join("")}`
      : "";
    const secrets = i.has_secrets && (this._sections.has("users") || this._sections.has("controls"))
      ? `<label>${be(this._t("secretsPassword"))}</label><input type="password" data-ipw value="${be(this._password || "")}" autocomplete="off"><div class="muted">${be(this._t("secretsSkip"))}</div>`
      : "";
    return `${this._infoHtml()}<div class="muted">${be(this._t("s2Text"))}</div>
      ${this._sectionBoxes(i.sections, true)}${profiles}${secrets}`;
  }

  _step3() {
    const missing = this._missing || [];
    if (!missing.length) return `<div class="muted">${be(this._t("s3None"))}</div>`;
    return `<div class="muted">${be(this._t("s3Text"))}</div>${missing
      .map((m, n) => {
        const current = m.value in this._mapping ? this._mapping[m.value] : m.suggestion ?? null;
        // „Überspringen“ und „Behalten“ stehen oben in der Liste, dann die passenden Entitäten
        const choices = [{ id: "__skip", name: this._t("skip") }, { id: "__keep", name: this._t("keep") }, ...m.choices];
        const value = current === null ? "__skip" : current === m.value ? "__keep" : current;
        return `<div class="map"><div><b>${be(this._t("kinds")[m.kind] || m.kind)}</b> <code>${be(m.value)}</code></div>
          ${picker({ attrs: `data-map="${n}"`, value, choices, free: false, lang: (this.lang || "de").startsWith("de") ? "de" : "en" })}</div>`;
      })
      .join("")}`;
  }

  _step4() {
    const p = this._preview || {};
    const sec = this._t("sections");
    const changed = Object.keys(p.changed || {});
    const added = Object.entries(p.added || {}).filter(([, ids]) => ids.length);
    const notes = (p.notes || []).map((n) => {
      let text = this._t("notes")[n.code] || n.code;
      for (const [k, v] of Object.entries(n)) text = text.replaceAll(`{${k}}`, v);
      return text;
    });
    return `<div class="muted">${be(this._t("s4Text"))}</div>
      <label>${be(this._t("changed"))}</label>${changed.length ? `<ul>${changed.map((s) => `<li>${be(sec[s] || s)}</li>`).join("")}</ul>` : `<div class="muted">${be(this._t("nothing"))}</div>`}
      ${added.length ? `<label>${be(this._t("addedL"))}</label><ul>${added.map(([k, ids]) => `<li>${be(this._t("addedKinds")[k] || k)}: ${be(ids.join(", "))}</li>`).join("")}</ul>` : ""}
      ${notes.length ? `<label>${be(this._t("notesL"))}</label><ul>${notes.map((n) => `<li>${be(n)}</li>`).join("")}</ul>` : ""}
      ${(p.findings || []).length ? `<label>${be(this._t("findingsL"))}</label><ul>${p.findings.map((f) => `<li>${be(f.text)}</li>`).join("")}</ul>` : ""}`;
  }

  _selection() {
    const sections = {};
    for (const s of this._info.sections) if (this._sections.has(s)) sections[s] = this._modes[s] === "add" ? "add" : "replace";
    const sel = { sections };
    if (this._profiles && sections.profiles) sel.profiles = [...this._profiles];
    return sel;
  }

  _mappingFinal() {
    const result = {};
    for (const m of this._missing || []) {
      const value = m.value in this._mapping ? this._mapping[m.value] : m.suggestion ?? null;
      if (value !== m.value) result[m.value] = value;
    }
    return result;
  }

  async _readFile(file) {
    let backup;
    try {
      backup = JSON.parse(await file.text());
    } catch (_err) {
      return this._fail("unreadable");
    }
    await this._call({ type: "hauswacht/backup/inspect", backup }, (r) => {
      this._backup = backup;
      this._info = r.info;
      if (r.info.newer) return this._fail("too_new");
      this._sections = new Set(r.info.sections);
      this._modes = {};
      this._profiles = null;
      this._mapping = {};
      this._step = 2;
    });
  }

  async _next() {
    if (this._step === 2) {
      const selection = this._selection();
      if (!Object.keys(selection.sections).length) return this._fail("no_section");
      const password = this._password || null;
      await this._call({ type: "hauswacht/backup/inspect", backup: this._backup, selection, password }, (r) => {
        this._missing = r.missing || [];
        this._step = 3;
      });
    } else if (this._step === 3) {
      await this._call(
        { type: "hauswacht/backup/apply", backup: this._backup, selection: this._selection(), mapping: this._mappingFinal(), password: this._password || null, dry_run: true },
        (r) => {
          this._preview = r;
          this._step = 4;
        }
      );
    }
  }

  async _apply() {
    await this._call(
      { type: "hauswacht/backup/apply", backup: this._backup, selection: this._selection(), mapping: this._mappingFinal(), password: this._password || null, revision: this._preview.revision, dry_run: false },
      (r) => this.dispatchEvent(new CustomEvent("hw-saved", { detail: { revision: r.revision }, bubbles: true, composed: true }))
    );
  }

  // --- Gemeinsam --------------------------------------------------------------

  async _call(msg, done) {
    this._busy = true;
    this._error = null;
    this._render();
    try {
      const r = await this.hass.callWS(msg);
      this._busy = false;
      if (r.ok === false) return this._fail(r.error);
      done(r);
    } catch (err) {
      this._busy = false;
      this._error = err?.message || String(err);
    }
    if (this.isConnected) this._render();
  }

  _fail(code) {
    this._busy = false;
    this._error = code;
    this._render();
  }

  _collect() {
    const root = this.shadowRoot;
    root.querySelectorAll("[data-sec]").forEach((el) => (el.checked ? this._sections.add(el.dataset.sec) : this._sections.delete(el.dataset.sec)));
    root.querySelectorAll("[data-mode]").forEach((el) => (this._modes[el.dataset.mode] = el.value));
    const profs = [...root.querySelectorAll("[data-prof]")];
    if (profs.length) this._profiles = new Set(profs.filter((el) => el.checked).map((el) => el.dataset.prof));
    const pw = root.querySelector("[data-ipw]");
    if (pw) this._password = pw.value;
    root.querySelectorAll("[data-map]").forEach((el) => {
      const m = this._missing[Number(el.dataset.map)];
      const value = pickValue(el);
      this._mapping[m.value] = !value || value === "__skip" ? null : value === "__keep" ? m.value : value;
    });
  }

  _wire() {
    const root = this.shadowRoot;
    wirePickers(root);
    const on = (sel, ev, fn) => root.querySelectorAll(sel).forEach((el) => el.addEventListener(ev, fn));
    on('[data-act="cancel"]', "click", () => this._close());
    on('[data-act="download"]', "click", () => {
      this._collect();
      this._download();
    });
    on('[data-act="next"]', "click", () => {
      this._collect();
      this._next();
    });
    on('[data-act="back"]', "click", () => {
      this._collect();
      this._error = null;
      this._step -= 1;
      this._render();
    });
    on('[data-act="apply"]', "click", () => this._apply());
    on("[data-secrets]", "change", (ev) => {
      this._collect();
      this._secrets = ev.target.checked;
      this._render();
    });
    on("[data-sec]", "change", () => {
      this._collect();
      this._render();
    });
    on("[data-file]", "change", (ev) => {
      const file = ev.target.files?.[0];
      if (file) this._readFile(file);
    });
  }

  _close() {
    this.dispatchEvent(new CustomEvent("hw-close", { bubbles: true, composed: true }));
  }
}

if (!customElements.get("hauswacht-backup-editor")) {
  customElements.define("hauswacht-backup-editor", HauswachtBackupEditor);
}
