// Hauswacht – Einstellungsseite, Stufe 3: Alarmprofile bearbeiten (ADR 0011).
//
// Seitenblatt <hauswacht-profile-editor> mit allen Einstellungen eines Profils, in Abschnitten
// wie im Dialog. Gespeichert wird über hauswacht/settings/apply (save_profile – dieselbe
// Prüfung wie im Dialog). Nur stabile Bausteine: eigene Elemente, Farben des Themas.

// Texte (Deutsch/Englisch) in eigener Datei
const { PT } = await import(`./hauswacht-panel-profile-texts.js${new URL(import.meta.url).search}`);

const PROFILE_STYLE = `
  .meas { font-size: .85rem; color: var(--secondary-text-color); margin: 4px 0; }
  .meas .b { padding: 2px 10px; font-size: .8rem; }
  .sec { font-weight: 500; margin: 18px 0 2px; padding-top: 10px; border-top: 1px solid var(--divider-color); }
  .two { display: grid; grid-template-columns: 1fr 1fr; gap: 0 12px; }
  .days { display: flex; gap: 10px; flex-wrap: wrap; }
  .days .chk { padding: 2px 0; }
  .tool { display: flex; gap: 8px; flex-wrap: wrap; }
  a.b { text-decoration: none; font-size: .9rem; padding: 6px 14px; }
  .way { margin-left: 8px; font-size: .85rem; color: var(--secondary-text-color); cursor: help; }
  .nofix { margin-left: 8px; font-size: .85rem; color: var(--warning-color, #ff9800); cursor: help; }
  .info { border: none; background: none; color: var(--primary-color); cursor: help; font-size: 1rem; padding: 0 2px; }
  .tip[hidden] { display: none; }
  .tip { display: block; font-weight: normal; font-size: .85rem; margin: 4px 0 6px; padding: 8px 10px; border-radius: 6px; background: var(--secondary-background-color); }
  .how { margin: 8px 0 4px; font-size: .9rem; }
  .warn { margin: 6px 0; padding: 8px 10px; border-radius: 6px; border-left: 3px solid var(--warning-color, #ff9800); background: var(--secondary-background-color); font-size: .9rem; }
  details.more { margin-top: 10px; }
  details.blk { margin-top: 12px; border-top: 1px solid var(--divider-color); padding-top: 6px; }
  details.blk > summary { cursor: pointer; list-style: none; display: flex; flex-wrap: wrap; gap: 4px 10px; align-items: baseline; }
  details.blk > summary::-webkit-details-marker { display: none; }
  details.blk > summary::before { content: "▸"; color: var(--secondary-text-color); }
  details.blk[open] > summary::before { content: "▾"; }
  details.blk > summary .t { font-weight: 500; }
  details.blk > summary .s { color: var(--secondary-text-color); font-size: .9rem; }
  details.blk > summary .w { color: var(--warning-color, #ff9800); }
  .flags { display: flex; flex-wrap: wrap; gap: 4px 18px; margin: 8px 0; }
  details.more summary { cursor: pointer; color: var(--primary-color); }
`;

// Gemeinsam mit den anderen Dateien (hauswacht-shared.js)
const { esc: pe, tr, errBox, SHEET_STYLE, saveBar, picker, pickValue, wirePickers } = await import(`./hauswacht-shared.js${new URL(import.meta.url).search}`);

class HauswachtProfileEditor extends HTMLElement {
  // open({hass, settings, profile}) – profile = null: neues Profil
  open(options) {
    Object.assign(this, options);
    const edit = this.settings.profile_edit;
    const base = this.profile ? edit.profiles.find((p) => p.id === this.profile) : null;
    this._draft = JSON.parse(JSON.stringify(base || edit.defaults));
    this._errors = {};
    this._busy = false;
    this._autoKind = null; // gewählte Art der Automatik (sonst aus dem Profil)
    this._awayTime = null; // „Nur in dieser Zeit“: always, window, schedule (sonst aus dem Profil)
    this._opened = new Set(); // offene „Mehr Einstellungen“ (nur noch mit „Alle Einstellungen“)
    // Aufgeklappte Blöcke (ADR 0023): gemerkt im Browser; ein neues Profil startet mit allen offen
    this._blocks = this.profile ? this._loadBlocks() : new Set(["watch", "alarm", "inout", "auto", "general"]);
    this._all = this._loadFlag("hauswacht.profileAll");
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this._render();
    // Stand nach dem ersten Zeichnen: für „System → Anwesenheit öffnen“ (ungespeichert?)
    this._collect();
    this._start = JSON.stringify(this._draft);
  }

  get _lang() {
    return (this.hass?.language || "en").startsWith("de") ? "de" : "en";
  }

  _loadBlocks() {
    try {
      const raw = JSON.parse(window.localStorage.getItem("hauswacht.profileBlocks") || "null");
      return new Set(Array.isArray(raw) ? raw : ["watch"]);
    } catch (_err) {
      return new Set(["watch"]);
    }
  }

  _saveBlocks() {
    try {
      window.localStorage.setItem("hauswacht.profileBlocks", JSON.stringify([...this._blocks]));
      window.localStorage.setItem("hauswacht.profileAll", this._all ? "1" : "0");
    } catch (_err) {
      /* ohne Speicher im Browser: nur für diese Sitzung */
    }
  }

  _loadFlag(key) {
    try {
      return window.localStorage.getItem(key) === "1";
    } catch (_err) {
      return false;
    }
  }

  _block(id, title, summary, body) {
    const warn = body.includes('class="warn"') || body.includes('class="err"');
    return `<details class="blk" data-blk="${pe(id)}" ${this._blocks.has(id) ? "open" : ""}><summary><span class="t">${pe(title)}</span><span class="s">${pe(summary)}</span>${warn ? '<span class="w">⚠</span>' : ""}</summary>${body}</details>`;
  }

  _summary(id, members) {
    const d = this._draft;
    const m = this._t("sum");
    const a = d.automation;
    if (id === "watch") return m.watch.replace("{g}", d.zones.length).replace("{n}", members.length);
    if (id === "alarm") {
      const sirens = d.sirens.length ? m.sirens.replace("{n}", d.sirens.length) : m.noSirens;
      const reaction = m.reaction.replace("{m}", Math.round((Number(d.reaction_time) || 0) / 6) / 10).replace("{c}", d.max_alarm_cycles);
      return [sirens, d.silent ? m.silent : null, reaction].filter(Boolean).join(", ");
    }
    if (id === "inout") {
      return [m.exit.replace("{s}", d.exit_delay), m.entry.replace("{s}", d.entry_delay), d.passage?.enabled ? m.passage : null, d.exit_detect?.enabled ? m.exitDetect : null].filter(Boolean).join(", ");
    }
    if (id === "auto") {
      if (d.enabled === false) return m.off;
      if (d.auto_enabled === false) return m.autoOff;
      const parts = [
        a.auto_arm_time ? m.arm.replace("{t}", a.auto_arm_time.slice(0, 5)) : null,
        a.auto_disarm_time ? m.disarm.replace("{t}", a.auto_disarm_time.slice(0, 5)) : null,
        a.auto_schedule ? m.schedule : null,
        a.auto_away_entity ? m.awayEntity : a.auto_away_persons.length ? m.away.replace("{n}", a.auto_away_persons.length) : null,
        d.return && d.return.mode !== "off" ? `${this._t("secReturn")}: ${(this._t("returnModes") || {})[d.return.mode] || d.return.mode}` : null,
        d.arm_on_close?.enabled ? m.close : null,
      ].filter(Boolean);
      return parts.length ? parts.join(", ") : m.nothing;
    }
    if (id === "general") return [d.name, (this._t("modes") || {})[d.panel_mode] || d.panel_mode].filter(Boolean).join(", ");
    return "";
  }

  _t(key) {
    return tr(PT, this._lang, key);
  }

  _name(id) {
    const x = (this.settings.entities || []).find((y) => y.id === id);
    return x ? x.name : id;
  }

  // --- Bausteine ---------------------------------------------------------------

  // Beschriftung mit ⓘ, wenn es zu diesem Feld eine Erklärung gibt (0.62)
  _label(key, label) {
    return `<label>${pe(label)}${this._info(key, true)}</label>`;
  }

  _text(key, value, label) {
    return `${this._label(key, label)}<input data-k="${pe(key)}" value="${pe(value ?? "")}">${this._err(key)}`;
  }

  _num(key, value, label, min, max) {
    return `<div>${this._label(key, label)}<input type="number" min="${min}" max="${max}" data-k="${pe(key)}" data-num="1" value="${pe(value)}"></div>`;
  }

  _select(key, value, label, options) {
    return `${this._label(key, label)}<select data-k="${pe(key)}">${options.map(([v, l]) => `<option value="${pe(v)}" ${v === value ? "selected" : ""}>${pe(l)}</option>`).join("")}</select>${this._err(key)}`;
  }

  _check(key, value, label) {
    return `<div class="chk"><input type="checkbox" data-k="${pe(key)}" data-bool="1" ${value ? "checked" : ""}><span>${pe(label)}${this._info(key, true)}</span></div>`;
  }

  _multi(key, chosen, items, label, empty) {
    const body = items.length
      ? items.map(([v, l]) => `<div class="chk"><input type="checkbox" data-m="${pe(key)}" value="${pe(v)}" ${chosen.includes(v) ? "checked" : ""}><span>${pe(l)}</span></div>`).join("")
      : `<div class="muted">${pe(empty || this._t("none"))}</div>`;
    return `${this._label(key, label)}${body}${this._err(key)}`;
  }

  // „Mehr Einstellungen“ zum Aufklappen; bleibt beim Neuzeichnen offen
  // Eigener Auslöser für „alle weg“: Liste zum Durchblättern UND Suchen in einem.
  // Klick ins Feld zeigt alle (nach Art sortiert), Tippen filtert nach Name oder Entitäts-ID.
  _awayEntityPick(c, a) {
    const chosen = a.auto_away_entity
      ? `<div class="muted">${pe(this._t("awayEntityChosen"))} ${pe(a.auto_away_entity)} <button type="button" class="b" data-act="away-entity-clear">${pe(this._t("awayEntityClear"))}</button></div>`
      : `<div class="muted">${pe(this._t("awayEntityNone"))}</div>`;
    return picker({ attrs: "data-awayent", value: a.auto_away_entity || "", choices: c.away_entities || [], kinds: this._t("awayEntityKinds"), lang: this._lang, placeholder: this._t("awayEntitySearch") }) + chosen;
  }


  _more(id, body) {
    // Seltenere Einstellungen: nur mit „Alle Einstellungen zeigen“ (ADR 0023)
    return this._all ? `<div class="more" data-more="${pe(id)}">${body}</div>` : "";
  }

  // „So verhält sich das:“ – ein Satz, der sich mit den Werten sofort ändert
  _how(id) {
    const text = this._howText(id);
    return text ? `<div class="how"><b>${pe(this._t("howLabel"))}</b> <span data-how="${pe(id)}">${pe(text)}</span></div>` : "";
  }

  _howText(id) {
    const d = this._draft;
    const h = this._t("how") || {};
    const fill = (text, values) => Object.entries(values).reduce((acc, [k, v]) => acc.replaceAll(`{${k}}`, String(v)), text || "");
    if (id === "return") return this._returnHow(d.return);
    if (id === "times") {
      return fill(h.times, { exit: d.exit_delay, entry: d.entry_delay, reaction: d.reaction_time, cycles: d.max_alarm_cycles });
    }
    if (id === "arming") {
      return [h.open?.[d.open_policy], h.unavailable?.[d.unavailable_policy], d.tamper_triggers_alarm ? h.tamperOn : h.tamperOff].filter(Boolean).join(" ");
    }
    if (id === "reaction") {
      const sirens = d.silent || !d.sirens.length ? h.noSirens : fill(h.sirens, { n: d.sirens.length });
      const notify = d.notify.length ? fill(h.notify, { n: d.notify.length }) : h.noNotify;
      return `${d.silent ? h.silent : sirens} ${notify}`;
    }
    if (id === "auto") {
      const a = d.automation;
      const parts = [];
      if (a.auto_schedule) parts.push(h.autoSchedule);
      else if (a.auto_arm_time || a.auto_disarm_time) {
        const days = a.auto_weekdays.length ? a.auto_weekdays.map((w) => (this._t("days") || {})[w] || w).join(", ") : h.daily;
        if (a.auto_arm_time) parts.push(fill(h.autoArm, { t: a.auto_arm_time, days }));
        if (a.auto_disarm_time) parts.push(fill(h.autoDisarm, { t: a.auto_disarm_time, days }));
      }
      if (a.auto_away_entity) parts.push(fill(h.autoEntity, { e: this._name(a.auto_away_entity), s: a.auto_away_entity_state || "on", min: a.auto_away_entity_min ?? 60 }));
      else if (a.auto_away_persons.length) {
        const proof = this._proofPersons(this.settings.profile_edit.choices, a);
        parts.push(fill(proof.length ? h.autoAway : h.autoAwayHa, { n: a.auto_away_persons.length, m: a.auto_away_delay, names: proof.map((x) => x.name).join(", ") }));
      }
      if (a.auto_away_entity || a.auto_away_persons.length) {
        if (a.auto_away_schedule) parts.push(h.awaySchedule);
        else if (a.auto_away_from && a.auto_away_until) {
          const days = (a.auto_away_days || []).length ? a.auto_away_days.map((w) => (this._t("days") || {})[w] || w).join(", ") : h.daily;
          parts.push(fill(h.awayWindow, { from: a.auto_away_from, until: a.auto_away_until, days }));
        }
      }
      return parts.length ? parts.join(" ") : h.autoOff;
    }
    if (id === "close") {
      const c = d.arm_on_close;
      if (!c.enabled) return h.closeOff;
      return c.doors.length ? fill(h.closeOn, { s: c.settle, exit: d.exit_delay }) : h.closeNoDoors;
    }
    if (id === "exit") {
      const x = d.exit_detect || {};
      if (!x.enabled) return h.exitOff;
      if ((x.inside || []).length) return fill(h.exitInsideOn, { p: (d.passage || {}).duration || 5 });
      return fill(h.exitOn, { w: x.wait });
    }
    if (id === "passage") {
      const p = d.passage;
      if (!p.enabled) return h.passageOff;
      return fill(h.passageOn, { m: p.duration, which: (h.passageWhich || {})[p.out_doors] || "", end: (h.passageEnd || {})[p.out_end] || "", n: p.path.length, after: p.path_after });
    }
    return "";
  }

  _err(key) {
    return errBox(this._t("errors"), this._errors[key]);
  }

  _members(zones) {
    const s = this.settings;
    const ids = new Set();
    for (const g of s.groups) {
      if (!zones.includes(g.id)) continue;
      for (const id of g.entities || []) ids.add(id);
      for (const id of s.label_members?.[g.id] || []) ids.add(id);
    }
    return [...ids].sort((a, b) => this._name(a).localeCompare(this._name(b)));
  }

  // --- Formular ----------------------------------------------------------------

  _form() {
    const d = this._draft;
    const c = this.settings.profile_edit.choices;
    const lim = this.settings.profile_edit.limits;
    const a = d.automation;
    const close = d.arm_on_close;
    const pass = d.passage;
    const members = this._members(d.zones);
    const doors = members.filter((id) => (this.settings.sensor_types[id] || "") === "door");
    const t = (group, v) => (this._t(group) || {})[v] || v;
    const areas = c.areas.length > 1 ? this._select("area", d.area, this._t("area"), c.areas.map((x) => [x.id, x.name])) : "";
    const inf = (key) => this._info(key, true);
    const flags = `<div class="flags"><div class="chk"><input type="checkbox" data-k="enabled" data-bool="1" ${d.enabled === false ? "" : "checked"}><span><b>${pe(this._t("profileOn"))}</b>${inf("profile_enabled")}</span></div>
      <div class="chk"><input type="checkbox" data-k="auto_enabled" data-bool="1" ${d.auto_enabled === false ? "" : "checked"} ${d.enabled === false ? "disabled" : ""}><span><b>${pe(this._t("autoOn"))}</b>${inf("auto_enabled")}</span></div>
      <div class="chk"><input type="checkbox" data-all="1" ${this._all ? "checked" : ""}><span>${pe(this._t("showAll"))}</span></div></div>
      ${d.enabled === false ? `<div class="muted">${pe(this._t("profileOnHint"))}</div>` : d.auto_enabled === false ? `<div class="muted">${pe(this._t("autoOnHint"))}</div>` : ""}`;
    const generalBody = `${this._text("name", d.name, this._t("name"))}
      ${this._select("panel_mode", d.panel_mode, this._t("button"), c.panel_modes.map((m) => [m, t("modes", m)]))}
      ${areas}
      ${this._more("general", this._text("icon", d.icon, this._t("icon")))}`;
    const watchBody = `      ${this._multi("zones", d.zones, this.settings.groups.map((g) => [g.id, g.name]), this._t("zones"))}
      ${this._multi("excluded", d.excluded, members.map((id) => [id, this._name(id)]), this._t("excluded"), this._t("noMembers"))}
      ${c.rules.length ? this._multi("rules", d.rules, c.rules.map((r) => [r.id, r.name]), this._t("rules")) : ""}
      ${c.tilt ? this._check("tilt_allowed", d.tilt_allowed, this._t("tilt")) : ""}
      <div class="sec">${pe(this._t("secArming"))}</div>
      ${this._select("open_policy", d.open_policy, this._t("openPolicy"), c.open_policies.map((p) => [p, t("policy", p)]))}
      ${this._how("arming")}
      ${this._more("arming", `${this._select("unavailable_policy", d.unavailable_policy, this._t("unavailablePolicy"), c.unavailable_policies.map((p) => [p, t("policy", p) + (p === "bypass_auto" ? this._t("experts") : "")]))}
      ${this._check("tamper_triggers_alarm", d.tamper_triggers_alarm, this._t("tamper"))}`)}
`;
    const alarmBody = `      ${this._multi("sirens", d.sirens, c.sirens.map((x) => [x.id, x.name]), this._t("sirens"), this._t("noSirens"))}
      ${this._check("silent", d.silent, this._t("silent"))}
      ${this._multi("notify", d.notify, c.notify.map((x) => [x.id, x.name]), this._t("notify"))}
      ${this._how("reaction")}
      ${this._more("reaction", `<div class="two"><div>${this._select("siren_tone", d.siren_tone, this._t("tone"), c.tones.map((x) => [x, t("tones", x)]))}</div>
      <div>${this._select("siren_volume", d.siren_volume, this._t("volume"), c.volumes.map((x) => [x, t("volumes", x)]))}</div></div>
      ${this._multi("speakers", d.speakers, c.speakers.map((x) => [x.id, x.name]), this._t("speakers"))}`)}
      ${this._more("times", `<div class="two">${this._num("reaction_time", d.reaction_time, this._t("reaction"), 1, lim.reaction)}${this._num("max_alarm_cycles", d.max_alarm_cycles, this._t("cycles"), 1, lim.cycles)}</div>`)}
`;
    const inoutBody = `      <div class="two">${this._num("exit_delay", d.exit_delay, this._t("exit"), 0, lim.delay)}${this._num("entry_delay", d.entry_delay, this._t("entry"), 0, lim.delay)}</div>
      ${this._measEntry(d)}
      ${this._how("times")}
      <div class="sec">${pe(this._t("secPassage"))}</div>
      <div class="chk"><input type="checkbox" data-p="enabled" ${pass.enabled ? "checked" : ""}><span>${pe(this._t("passageOn"))}${inf("passage_enabled")}</span></div>
      <div class="muted">${pe(this._t("passageHint"))}</div>
      ${pass.enabled ? `<div class="two"><div><label>${pe(this._t("passageDuration"))}${inf("passage_duration")}</label><input type="number" min="1" max="${lim.passage_duration}" data-p="duration" data-num="1" value="${pe(pass.duration)}"></div>
      <div><label>${pe(this._t("passagePathAfter"))}${inf("passage_path_after")}</label><input type="number" min="0" max="${lim.passage_after}" data-p="path_after" data-num="1" value="${pe(pass.path_after)}"></div></div>
      <label>${pe(this._t("passagePath"))}${inf("passage_path")}</label>${members.map((id) => `<div class="chk"><input type="checkbox" data-pm="path" value="${pe(id)}" ${pass.path.includes(id) ? "checked" : ""}><span>${pe(this._name(id))}</span></div>`).join("") || `<div class="muted">${pe(this._t("noMembers"))}</div>`}` : ""}
      ${this._how("passage")}
      ${pass.enabled ? this._more("passage", `<label>${pe(this._t("passageOutDoors"))}${inf("passage_out_doors")}</label><select data-p="out_doors">${["first", "all"].map((v) => `<option value="${v}" ${v === pass.out_doors ? "selected" : ""}>${pe(t("outDoors", v))}</option>`).join("")}</select>
      <label>${pe(this._t("passageOutEnd"))}${inf("passage_out_end")}</label><select data-p="out_end">${["time", "returned"].map((v) => `<option value="${v}" ${v === pass.out_end ? "selected" : ""}>${pe(t("outEnd", v))}</option>`).join("")}</select>`) : ""}
      <div class="muted">${pe(this._t("passagePhoneMoved"))}</div>
      ${this._exitSection(c, d, lim, inf)}
`;
    // Automatisch scharf: entweder nach Uhrzeit/Zeitplan oder wenn alle weg sind (ADR 0022, Nachtrag 0.68)
    const kind = this._autoKind ?? this._kindOf(a);
    const kinds = ["none", "time", "away", ...(kind === "both" ? ["both"] : [])];
    const timeBody = `      <div class="two"><div><label>${pe(this._t("armTime"))}${inf("auto_arm_time")}</label><input type="time" data-a="auto_arm_time" value="${pe(a.auto_arm_time || "")}"></div>
      <div><label>${pe(this._t("disarmTime"))}${inf("auto_disarm_time")}</label><input type="time" data-a="auto_disarm_time" value="${pe(a.auto_disarm_time || "")}"></div></div>
      <label>${pe(this._t("weekdays"))}${inf("auto_weekdays")}</label><div class="days">${c.weekdays.map((w) => `<div class="chk"><input type="checkbox" data-am="auto_weekdays" value="${w}" ${a.auto_weekdays.includes(w) ? "checked" : ""}><span>${pe(t("days", w))}</span></div>`).join("")}</div>
      ${this._more("autoTime", `<label>${pe(this._t("schedule"))}${inf("auto_schedule")}</label>${picker({ attrs: "data-asched", value: a.auto_schedule || "", choices: c.schedules, free: false, lang: this._lang, placeholder: this._t("noSchedule") })}
      <div class="tool" style="margin-top:6px"><a class="b" href="/config/helpers" target="_blank" rel="noopener">${pe(this._t("scheduleCreate"))}</a><button class="b" data-act="refresh">${pe(this._t("refreshLists"))}</button></div>
      <div class="muted">${pe(this._t("scheduleHint"))}</div>`)}`;
    const awayBody = `      <label>${pe(this._t("persons"))}${inf("auto_away_persons")}</label>${c.persons.map((x) => `<div class="chk"><input type="checkbox" data-am="auto_away_persons" value="${pe(x.id)}" ${a.auto_away_persons.includes(x.id) ? "checked" : ""}><span>${pe(x.name)}</span>${this._way(x)}${this._noFix(x)}</div>`).join("") || `<div class="muted">${pe(this._t("none"))}</div>`}
      ${c.persons.length && !a.auto_away_entity ? `<div class="tool" style="margin-top:6px"><button class="b" data-act="presence">${pe(this._t("presenceLink"))}</button></div>` : ""}
      ${a.auto_away_entity ? `<div class="warn">${pe(this._t("awayEntityPersons"))}</div>` : ""}
      ${this._windowField(c, a, lim, inf)}
      ${this._awayTimeField(c, a, inf, t)}
      ${this._more("auto", `<label>${pe(this._t("awayEntity"))}</label>${this._awayEntityPick(c, a)}
      ${a.auto_away_entity ? `<label>${pe(this._t("awayEntityState"))}</label><select data-a="auto_away_entity_state">${Object.entries(this._t("awayEntityStates")).map(([v, l]) => `<option value="${v}" ${v === (a.auto_away_entity_state || "on") ? "selected" : ""}>${pe(l)}</option>`).join("")}</select><div class="warn">${pe(this._t("awayEntityWarn"))}</div>
      <label>${pe(this._t("entityMin"))}</label><input class="small" type="number" min="0" max="1800" data-a="auto_away_entity_min" data-num="1" value="${pe(a.auto_away_entity_min ?? 60)}">` : ""}`)}`;
    const autoBody = `      <label>${pe(this._t("autoKind"))}</label><select data-autokind>${kinds.map((k) => `<option value="${k}" ${k === kind ? "selected" : ""} ${k === "both" ? "disabled" : ""}>${pe(t("autoKinds", k))}</option>`).join("")}</select>
      <div class="muted">${pe(this._t("autoKindHint"))}</div>
      ${kind === "both" ? `<div class="warn">${pe(this._t("autoKindBoth"))}</div>${timeBody}${awayBody}` : kind === "time" ? timeBody : kind === "away" ? awayBody : ""}
      ${this._err("automation")}
      ${kind !== "none" ? this._how("auto") : ""}
${this._returnSection(c, lim, t)}
      <div class="sec">${pe(this._t("secClose"))}</div>
      <div class="chk"><input type="checkbox" data-c="enabled" ${close.enabled ? "checked" : ""}><span>${pe(this._t("closeOn"))}${inf("close_enabled")}</span></div>
      ${close.enabled ? `<label>${pe(this._t("doors"))}${inf("close_doors")}</label>${doors.map((id) => `<div class="chk"><input type="checkbox" data-cm="doors" value="${pe(id)}" ${close.doors.includes(id) ? "checked" : ""}><span>${pe(this._name(id))}</span></div>`).join("") || `<div class="muted">${pe(this._t("noDoors"))}</div>`}` : ""}
      ${this._how("close")}
      ${close.enabled ? this._more("close", `<label>${pe(this._t("settle"))}${inf("close_settle")}</label><input class="small" type="number" min="1" max="${lim.settle}" data-c="settle" data-num="1" value="${pe(close.settle)}">`) : ""}
`;
    return `
      <h2>${pe(this.profile ? this._t("titleEdit") : this._t("titleNew"))}</h2>
      ${flags}
      ${this._block("watch", this._t("blkWatch"), this._summary("watch", members), watchBody)}
      ${this._block("alarm", this._t("blkAlarm"), this._summary("alarm", members), alarmBody)}
      ${this._block("inout", this._t("blkInOut"), this._summary("inout", members), inoutBody)}
      ${this._block("auto", this._t("blkAuto"), this._summary("auto", members), autoBody)}
      ${this._block("general", this._t("blkGeneral"), this._summary("general", members), generalBody)}
      ${this._err("base")}`;
  }

  // --- Ausgangserkennung (ADR 0014) -------------------------------------------------

  _exitSection(c, d, lim, inf) {
    d.exit_detect = d.exit_detect || { enabled: false, wait: 3, expert: false, inside: [] };
    const x = d.exit_detect;
    const max = x.expert ? lim.exit_wait_expert : lim.exit_wait;
    const unknown = x.inside.filter((id) => this.hass && !this.hass.states[id]);
    // Name und darunter die Entitäts-ID – gleich benannte Melder lassen sich so unterscheiden
    const pick = `${picker({ attrs: "data-xin", value: x.inside, choices: c.inside || [], multi: true, lang: this._lang, empty: this._t("exitInsideNone") })}
      ${unknown.map((id) => `<div class="muted">${pe(this._t("exitInsideUnknown").replace("{id}", id))}</div>`).join("")}`;
    return `<div class="chk" style="margin-top:12px"><input type="checkbox" data-x="enabled" ${x.enabled ? "checked" : ""}><span><b>${pe(this._t("exitOn"))}</b>${inf("exit_enabled")}</span></div>
      ${x.enabled && !Number(d.entry_delay) ? `<div class="warn">${pe(this._t("exitNoDelay"))}</div>` : ""}
      ${x.enabled ? `${x.inside.length ? "" : `<label>${pe(this._t("exitWait"))}${inf("exit_wait")}</label><input class="small" type="number" min="1" max="${max}" data-x="wait" data-num="1" value="${pe(Math.min(x.wait, max))}"> <span class="muted">${pe(this._t("exitWaitMax").replace("{m}", max))}</span>${this._measExit(x, max)}
      ${this._more("exit", `<div class="chk"><input type="checkbox" data-x="expert" ${x.expert ? "checked" : ""}><span>${pe(this._t("exitExpert"))}</span></div>${x.expert ? `<div class="warn">${pe(this._t("exitExpertWarn"))}</div>` : ""}`)}`}
      <label>${pe(this._t("exitInside"))}${inf("exit_inside")}</label>${pick}
      ${x.inside.length ? "" : `<div class="warn">${pe(this._t("exitNoInside"))}</div>`}` : ""}
      ${this._how("exit")}
`;
  }

  // --- Bei Rückkehr (ADR 0015) ----------------------------------------------------

  _info(key, optional = false) {
    // ⓘ: Mauszeiger drauf zeigt den Text, Tippen klappt ihn auf
    const text = this._t("info")[key] || "";
    if (optional && !text) return "";
    return ` <button type="button" class="info" data-info="${pe(key)}" title="${pe(text)}" aria-label="${pe(this._t("infoLabel"))}">ⓘ</button><span class="tip" data-tip="${pe(key)}" hidden>${pe(text)}</span>`;
  }

  // Wie System → Anwesenheit über die Person entscheidet (ADR 0022) – nur Anzeige, geändert wird dort
  _way(person) {
    const ways = this._t("ways");
    if (!person.way || !ways[person.way]) return "";
    const text = person.way === "ha"
      ? this._t("wayHa").replace("{e}", person.trigger === person.id ? this._t("wayHaPerson") : person.trigger_name || person.trigger).replace("{s}", person.min ?? 60)
      : ways[person.way];
    return `<span class="way" title="${pe(this._t("wayHint"))}">${pe(text)}</span>`;
  }

  // Wer bei „alle weg“ einen Beleg braucht – nur für sie gilt das Bestätigungsfenster (ADR 0022)
  _proofPersons(c, a) {
    if (a.auto_away_entity) return [];
    return c.persons.filter((x) => a.auto_away_persons.includes(x.id) && x.way !== "ha");
  }

  // Bestätigungsfenster nur, wenn jemand einen Beleg braucht; sonst bleibt der Wert gespeichert
  _windowField(c, a, lim, inf) {
    const field = `<input class="small" type="number" min="1" max="${lim.away_delay}" data-a="auto_away_delay" data-num="1" value="${pe(a.auto_away_delay)}">`;
    if (!a.auto_away_persons.length && !a.auto_away_entity) return `<label>${pe(this._t("awayDelay"))}${inf("auto_away_delay")}</label>${field}`;
    const proof = this._proofPersons(c, a);
    if (!proof.length) {
      return `<input type="hidden" data-a="auto_away_delay" data-num="1" value="${pe(a.auto_away_delay)}"><div class="muted" style="margin-top:8px">${pe(this._t("windowNone"))}</div>`;
    }
    const names = proof.map((x) => x.name).join(", ");
    return `<label>${pe(this._t("awayDelay"))}${inf("auto_away_delay")}</label>${field}<div class="muted">${pe(this._t("windowFor").replace("{names}", names))}</div>${this._measLeave(proof)}`;
  }

  // --- Messwerte am Feld (ADR 0025) -------------------------------------------------

  _measured() {
    return this.settings.profile_edit.measured || {};
  }

  _measLine(text, field, value, current) {
    const apply = field && value !== null && value !== undefined && Number(current) !== Number(value)
      ? ` <button type="button" class="b" data-measapply="${pe(field)}" data-value="${pe(value)}">${pe(this._t("measApply"))}</button>`
      : "";
    return `<div class="meas">📏 ${pe(text)}${apply}</div>`;
  }

  _measEntry(d) {
    const doors = Object.values(this._measured().entry || {}).filter((x) => x.in_time);
    if (!doors.length) return "";
    const n = doors.reduce((sum, x) => sum + x.in_time, 0);
    const typical = Math.max(...doors.map((x) => x.median_seconds || 0));
    const longest = Math.max(...doors.map((x) => x.max_seconds || 0));
    const rec = Math.max(...doors.map((x) => x.recommended_entry_delay || 0));
    const text = this._t("measEntry").replace("{t}", typical).replace("{l}", longest).replace("{n}", n).replace("{r}", rec);
    return this._measLine(text, "entry_delay", rec, d.entry_delay);
  }

  _measArrive(back) {
    const arrive = this._measured().arrive || {};
    const names = Object.fromEntries((this.settings.profile_edit.choices.persons || []).map((x) => [x.id, x.name]));
    const rows = back.persons
      .filter((p) => arrive[p])
      .map((p) => this._measLine(this._t("measArrive").replace("{name}", names[p] || p).replace("{s}", arrive[p].longest_after_door).replace("{n}", arrive[p].with_door)));
    return rows.join("");
  }

  _measLeave(proof) {
    const leave = this._measured().leave || {};
    return proof
      .filter((x) => leave[x.id] && leave[x.id].longest_seconds)
      .map((x) => this._measLine(this._t("measLeave").replace("{name}", x.name).replace("{m}", Math.ceil(leave[x.id].longest_seconds / 60)).replace("{n}", leave[x.id].with_door)))
      .join("");
  }

  _measExit(x, max) {
    const ok = Object.values(this._measured().leave || {}).filter((v) => v.status === "ok" && v.wait_minutes);
    if (!ok.length) return "";
    const rec = Math.min(max, Math.max(...ok.map((v) => v.wait_minutes)));
    return this._measLine(this._t("measExit").replace("{r}", rec), "exit.wait", rec, x.wait);
  }

  _noFix(person) {
    // Ohne Ortung gilt die Person nie als weg („weg“ nur mit Beleg, ADR 0015)
    return person.locatable === false ? `<span class="nofix" title="${pe(this._t("noFixHint"))}">${pe(this._t("noFix"))}</span>` : "";
  }

  _returnHow(back) {
    let text = ((this._t("returnHow") || {})[back.mode] || "").replace("{w}", String(back.window)).replace("{a}", String(back.min_away));
    const normal = Number(this._draft.entry_delay) || 0;
    if (["door", "passage"].includes(back.mode) && back.approach_delay > normal) {
      text += " " + this._t("approachHow").replace("{v}", String(back.approach_valid)).replace("{s}", String(back.approach_delay)).replaceAll("{n}", String(normal));
    }
    return text;
  }

  _approachRec(back) {
    // Empfehlungen aus den Messwerten für die Personen der Liste
    const advice = this.settings.profile_edit.return_advice || {};
    const rows = back.persons.map((p) => advice[p]).filter(Boolean);
    const delays = rows.map((r) => r.entry_delay).filter((v) => v);
    const valid = rows.map((r) => r.approach_minutes).filter((v) => v);
    return {
      delay: delays.length ? Math.max(...delays) : null,
      valid: valid.length ? Math.min(Math.max(...valid), this.settings.profile_edit.limits.approach_valid) : null,
    };
  }

  _recLine(field, value, current, textMeasured, textDefault) {
    const text = value === null ? textDefault : textMeasured.replace("{r}", String(value));
    const button = value !== null && Number(current) !== value ? ` <button type="button" class="b" data-rec="${pe(field)}" data-value="${value}">${pe(this._t("apply"))}</button>` : "";
    return `<div class="muted">${pe(text)}${button}</div>`;
  }

  _approachFields(back, lim) {
    // Ohne bekannte Entfernung zählt eine Annäherung nie (ADR 0028) – dann nicht anbieten
    const persons = this.settings.profile_edit.choices.persons || [];
    const chosen = persons.filter((p) => back.persons.includes(p.id));
    const withDistance = chosen.filter((p) => p.distance);
    if (!withDistance.length && !(back.approach_delay > 0)) return `<div class="muted">${pe(this._t("approachNoDistance"))}</div>`;
    const missing = chosen.filter((p) => !p.distance).map((p) => p.name);
    const rec = this._approachRec(back);
    const normal = Number(this._draft.entry_delay) || 0;
    const weak = back.approach_delay > 0 && back.approach_delay <= normal;
    const km = (Number(back.approach_max ?? 2000) / 1000).toString();
    return `
        <label>${pe(this._t("approachDelay"))} ${this._info("approachDelay")}</label>
        <input class="small" type="number" min="0" max="${lim.approach_delay}" data-r="approach_delay" data-num="1" value="${pe(back.approach_delay)}">
        ${this._recLine("approach_delay", rec.delay, back.approach_delay, this._t("approachDelayRec"), this._t("approachDelayRecDefault"))}
        ${weak ? `<div class="warn">${pe(this._t("approachTooShort").replace("{n}", String(normal)))}</div>` : ""}
        ${back.approach_delay > 0 ? `<label>${pe(this._t("approachMax"))} ${this._info("approachMax")}</label>
        <input class="small" type="number" min="0" max="${(lim.approach_max || 50000) / 1000}" step="0.1" data-rkm="approach_max" value="${pe(km)}">
        <div class="muted">${pe(Number(back.approach_max) === 0 ? this._t("approachMaxOff") : this._t("approachMaxHow").replace("{km}", km))}</div>
        ${missing.length ? `<div class="warn">${pe(this._t("approachMissing").replace("{names}", missing.join(", ")))}</div>` : ""}
        <label>${pe(this._t("approachValid"))} ${this._info("approachValid")}</label>
        <input class="small" type="number" min="1" max="${lim.approach_valid}" data-r="approach_valid" data-num="1" value="${pe(back.approach_valid)}">
        ${this._recLine("approach_valid", rec.valid, back.approach_valid, this._t("approachValidRec"), this._t("approachValidRecDefault"))}` : ""}`;
  }

  _returnSection(c, lim, t) {
    const back = this._draft.return;
    const persons = c.persons.map((x) => `<div class="chk"><input type="checkbox" data-rm="persons" value="${pe(x.id)}" ${back.persons.includes(x.id) ? "checked" : ""}><span>${pe(x.name)}</span>${this._noFix(x)}</div>`).join("") || `<div class="muted">${pe(this._t("none"))}</div>`;
    const usesWindow = ["door", "passage"].includes(back.mode);
    return `
      <div class="sec">${pe(this._t("secReturn"))}</div>
      <div class="muted">${pe(this._t("returnIntro"))}</div>
      <label>${pe(this._t("returnMode"))} ${this._info("mode")}</label>
      <select data-r="mode">${c.return_modes.map((m) => `<option value="${m}" ${m === back.mode ? "selected" : ""}>${pe(t("returnModes", m))}</option>`).join("")}</select>
      ${this._how("return")}
      ${back.mode === "always" ? `<div class="warn">${pe(this._t("returnAlwaysWarn"))}</div>` : ""}
      ${back.mode === "off" ? "" : `<label>${pe(this._t("returnPersons"))} ${this._info("persons")}</label>${persons}`}
      ${usesWindow ? this._measArrive(back) : ""}
      ${this._err("return")}
      ${["always", "passage"].includes(back.mode) ? `
        <label>${pe(this._t("returnMinAway"))} ${this._info("minAway")}</label>
        <input class="small" type="number" min="0" max="${lim.min_away}" data-r="min_away" data-num="1" value="${pe(back.min_away)}">
        <div class="muted">${pe(this._t("returnMinAwayRec"))}</div>
        ${back.min_away < 2 ? `<div class="warn">${pe(this._t("returnMinAwayLow"))}</div>` : ""}` : ""}
      ${usesWindow ? this._more("return", `
        <label>${pe(this._t("returnWindow"))} ${this._info("window")}</label>
        <input class="small" type="number" min="1" max="${lim.return_window}" data-r="window" data-num="1" value="${pe(back.window)}">
        <div class="muted">${pe(this._t("returnWindowRec"))}</div>
        ${this._approachFields(back, lim)}`) : ""}`;
  }

  // „Nur in dieser Zeit“ für „alle weg“ (ADR 0022, Nachtrag 0.75)
  _awayTimeKind(a) {
    if (a.auto_away_schedule) return "schedule";
    return a.auto_away_from || a.auto_away_until || (a.auto_away_days || []).length ? "window" : "always";
  }

  _awayTimeField(c, a, inf, t) {
    const mode = this._awayTime ?? this._awayTimeKind(a);
    const days = a.auto_away_days || [];
    let body = "";
    if (mode === "window") {
      body = `<div class="two"><div><label>${pe(this._t("awayFrom"))}</label><input type="time" data-a="auto_away_from" value="${pe(a.auto_away_from || "")}"></div>
      <div><label>${pe(this._t("awayUntil"))}</label><input type="time" data-a="auto_away_until" value="${pe(a.auto_away_until || "")}"></div></div>
      <label>${pe(this._t("awayDays"))}</label><div class="days">${c.weekdays.map((w) => `<div class="chk"><input type="checkbox" data-am="auto_away_days" value="${w}" ${days.includes(w) ? "checked" : ""}><span>${pe(t("days", w))}</span></div>`).join("")}</div>`;
    } else if (mode === "schedule") {
      body = `${picker({ attrs: "data-awaysched", value: a.auto_away_schedule || "", choices: c.schedules, free: false, lang: this._lang, placeholder: this._t("noSchedule") })}
      <div class="tool" style="margin-top:6px"><a class="b" href="/config/helpers" target="_blank" rel="noopener">${pe(this._t("scheduleCreate"))}</a><button class="b" data-act="refresh">${pe(this._t("refreshLists"))}</button></div>`;
    }
    return `<label>${pe(this._t("awayTime"))}${inf("auto_away_time")}</label><select data-awaytime>${["always", "window", "schedule"].map((k) => `<option value="${k}" ${k === mode ? "selected" : ""}>${pe(t("awayTimes", k))}</option>`).join("")}</select>
      ${body}${mode !== "always" ? `<div class="muted">${pe(this._t("awayTimeHint"))}</div>` : ""}`;
  }

  // Art der Automatik: none, time, away – oder both (ältere Profile, Nachtrag 0.68)
  _kindOf(a) {
    const timed = Boolean(a.auto_arm_time || a.auto_disarm_time || a.auto_schedule);
    const away = Boolean((a.auto_away_persons || []).length || a.auto_away_entity);
    return timed && away ? "both" : timed ? "time" : away ? "away" : "none";
  }

  _collect() {
    const root = this.shadowRoot;
    const d = this._draft;
    const val = (el) => (el.dataset.bool ? el.checked : el.dataset.num ? Number(el.value) : el.value);
    root.querySelectorAll("[data-k]").forEach((el) => (d[el.dataset.k] = val(el)));
    const multi = {};
    root.querySelectorAll("[data-m]").forEach((el) => {
      multi[el.dataset.m] = multi[el.dataset.m] || [];
      if (el.checked) multi[el.dataset.m].push(el.value);
    });
    for (const key of ["zones", "excluded", "rules", "sirens", "notify", "speakers"]) {
      if (key in multi) d[key] = multi[key];
      else if (["excluded", "rules"].includes(key) && !root.querySelector(`[data-m="${key}"]`)) d[key] = key === "excluded" ? [] : d[key];
    }
    root.querySelectorAll("[data-a]").forEach((el) => (d.automation[el.dataset.a] = el.dataset.num ? Number(el.value) : el.value || null));
    const sched = root.querySelector("[data-asched]");
    if (sched) d.automation.auto_schedule = pickValue(sched) || null;
    const awaySched = root.querySelector("[data-awaysched]");
    if (awaySched) d.automation.auto_away_schedule = pickValue(awaySched) || null;
    const awayEnt = root.querySelector("[data-awayent]");
    if (awayEnt) d.automation.auto_away_entity = pickValue(awayEnt) || null;
    const am = {};
    root.querySelectorAll("[data-am]").forEach((el) => {
      am[el.dataset.am] = am[el.dataset.am] || [];
      if (el.checked) am[el.dataset.am].push(el.value);
    });
    if (root.querySelector('[data-am="auto_weekdays"]')) d.automation.auto_weekdays = am.auto_weekdays || [];
    if (root.querySelector('[data-am="auto_away_persons"]')) d.automation.auto_away_persons = am.auto_away_persons || [];
    if (root.querySelector('[data-am="auto_away_days"]')) d.automation.auto_away_days = am.auto_away_days || [];
    // „Nur in dieser Zeit“: nur die gewählte Art bleibt (Nachtrag 0.75)
    const awayTime = root.querySelector("[data-awaytime]");
    const timeMode = awayTime ? awayTime.value : this._awayTime ?? this._awayTimeKind(d.automation);
    if (timeMode !== "window") Object.assign(d.automation, { auto_away_from: null, auto_away_until: null, auto_away_days: [] });
    if (timeMode !== "schedule") d.automation.auto_away_schedule = null;
    // Entweder Uhrzeit oder Anwesenheit: die andere Art wird entfernt (Nachtrag 0.68)
    const kind = this._autoKind ?? this._kindOf(d.automation);
    if (kind === "none" || kind === "away") Object.assign(d.automation, { auto_arm_time: null, auto_disarm_time: null, auto_weekdays: [], auto_schedule: null });
    if (kind === "none" || kind === "time") Object.assign(d.automation, { auto_away_persons: [], auto_away_entity: null, auto_away_from: null, auto_away_until: null, auto_away_days: [], auto_away_schedule: null });
    root.querySelectorAll("[data-c]").forEach((el) => {
      d.arm_on_close[el.dataset.c] = el.type === "checkbox" ? el.checked : Number(el.value);
    });
    const doors = [...root.querySelectorAll('[data-cm="doors"]')];
    d.arm_on_close.doors = doors.filter((el) => el.checked).map((el) => el.value);
    root.querySelectorAll("[data-p]").forEach((el) => {
      d.passage[el.dataset.p] = el.type === "checkbox" ? el.checked : el.dataset.num ? Number(el.value) : el.value;
    });
    d.passage.path = [...root.querySelectorAll('[data-pm="path"]')].filter((el) => el.checked).map((el) => el.value);
    if (d.exit_detect) {
      root.querySelectorAll("[data-x]").forEach((el) => {
        d.exit_detect[el.dataset.x] = el.type === "checkbox" ? el.checked : Number(el.value) || 1;
      });
      const inside = root.querySelector("[data-xin]");
      if (inside) d.exit_detect.inside = pickValue(inside);
    }
    root.querySelectorAll("[data-r]").forEach((el) => (d.return[el.dataset.r] = el.dataset.num ? Number(el.value) : el.value));
    root.querySelectorAll("[data-rkm]").forEach((el) => {
      const km = Number(String(el.value).replace(",", "."));
      d.return[el.dataset.rkm] = Number.isFinite(km) ? Math.max(0, Math.min(50000, Math.round(km * 1000))) : 2000;
    });
    if (root.querySelector('[data-rm="persons"]')) {
      d.return.persons = [...root.querySelectorAll('[data-rm="persons"]')].filter((el) => el.checked).map((el) => el.value);
    }
    root.querySelectorAll("details[data-more]").forEach((el) => (el.open ? this._opened.add(el.dataset.more) : this._opened.delete(el.dataset.more)));
    // Ausgenommene nur aus den gewählten Gruppen
    const members = this._members(d.zones);
    d.excluded = d.excluded.filter((id) => members.includes(id));
  }

  async _apply(action, data) {
    this._busy = true;
    this._render();
    let result;
    try {
      result = await this.hass.callWS({ type: "hauswacht/settings/apply", revision: this.settings.revision, action, data });
    } catch (err) {
      result = { ok: false, errors: { base: "failed" } };
    }
    this._busy = false;
    if (result.ok) {
      this.dispatchEvent(new CustomEvent("hw-saved", { bubbles: true, composed: true, detail: { revision: result.revision } }));
      return;
    }
    this._errors = result.errors || { base: "failed" };
    if (this._errors.base === "changed_elsewhere") {
      this.dispatchEvent(new CustomEvent("hw-stale", { bubbles: true, composed: true }));
    }
    this._render();
    window.HauswachtRevealError?.(this.shadowRoot); // Fehlermeldung ins Bild holen
  }

  _payload() {
    const d = { ...this._draft };
    if (this.settings.profile_edit.choices.areas.length <= 1) delete d.area;
    d.id = this.profile;
    return d;
  }

  _render() {
    const style = SHEET_STYLE + PROFILE_STYLE + (window.HauswachtAdvisor?.style || "");
    this.shadowRoot.innerHTML = `<style>${style}</style><div class="sheet">${this._form()}
      <div class="advice" data-advice></div>
      ${saveBar((k) => this._t(k), { busy: this._busy, del: this.profile ? this._t("delete") : "" })}</div>`;
    window.HauswachtDocs?.decorate(this.shadowRoot, this.helpKey || "profiles", this._lang);
    this.onclick = (ev) => {
      if (ev.composedPath()[0] === this) this._close();
    };
    this.shadowRoot.querySelectorAll("[data-act]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const act = btn.dataset.act;
        if (act === "cancel") this._close();
        else if (act === "refresh") this._refreshChoices();
        else if (act === "presence") this._gotoPresence();
        else if (act === "save") {
          this._collect();
          this._apply("profile_save", this._payload());
        } else if (act === "delete" && window.confirm(this._t("deleteConfirm"))) {
          this._apply("profile_delete", { id: this.profile });
        }
      })
    );
    // ⓘ antippen klappt die Erklärung auf
    this.shadowRoot.querySelectorAll("[data-info]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const tip = this.shadowRoot.querySelector(`[data-tip="${CSS.escape(btn.dataset.info)}"]`);
        if (tip) tip.hidden = !tip.hidden;
      })
    );
    // „So verhält sich das:“ zieht bei jeder Eingabe sofort mit (0.62)
    const sheet = this.shadowRoot.querySelector(".sheet");
    const refreshHow = () => {
      this._collect();
      this.shadowRoot.querySelectorAll("[data-how]").forEach((el) => (el.textContent = this._howText(el.dataset.how)));
    };
    sheet.addEventListener("input", refreshHow);
    sheet.addEventListener("change", refreshHow);
    // Hinweise des Assistenten ziehen bei jeder Eingabe nach (ADR 0017)
    sheet.addEventListener("input", () => this._scheduleAdvice());
    sheet.addEventListener("change", () => this._scheduleAdvice());
    this._showAdvice();
    this._scheduleAdvice();
    // Verlängerung an/aus blendet die Gültigkeit ein; Empfehlung übernehmen
    const redraw = () => {
      const top = this.shadowRoot.querySelector(".sheet").scrollTop;
      this._collect();
      this._render();
      this.shadowRoot.querySelector(".sheet").scrollTop = top;
    };
    this.shadowRoot.querySelector('[data-r="approach_delay"]')?.addEventListener("change", redraw);
    this.shadowRoot.querySelector('[data-r="min_away"]')?.addEventListener("change", redraw);
    // Blöcke auf/zu merken; „Alle Einstellungen zeigen“; Profil/Automatik an/aus (ADR 0023)
    this.shadowRoot.querySelectorAll("details[data-blk]").forEach((el) =>
      el.addEventListener("toggle", () => {
        if (el.open) this._blocks.add(el.dataset.blk);
        else this._blocks.delete(el.dataset.blk);
        this._saveBlocks();
      })
    );
    this.shadowRoot.querySelector("[data-all]")?.addEventListener("change", (ev) => {
      this._all = ev.target.checked;
      this._saveBlocks();
      redraw();
    });
    this.shadowRoot.querySelectorAll('[data-k="enabled"], [data-k="auto_enabled"]').forEach((el) => el.addEventListener("change", redraw));
    this.shadowRoot.querySelector("[data-awayent]")?.addEventListener("change", redraw);
    this.shadowRoot.querySelectorAll("[data-measapply]").forEach((btn) =>
      btn.addEventListener("click", () => {
        this._collect();
        const value = Number(btn.dataset.value);
        if (btn.dataset.measapply === "exit.wait") this._draft.exit_detect.wait = value;
        else this._draft[btn.dataset.measapply] = value;
        this._render();
      })
    );
    this.shadowRoot.querySelector("[data-autokind]")?.addEventListener("change", (ev) => {
      const top = this.shadowRoot.querySelector(".sheet").scrollTop;
      this._collect();
      this._autoKind = ev.target.value;
      this._render();
      this.shadowRoot.querySelector(".sheet").scrollTop = top;
    });
    this.shadowRoot.querySelector("[data-awaytime]")?.addEventListener("change", (ev) => {
      const top = this.shadowRoot.querySelector(".sheet").scrollTop;
      this._collect();
      this._awayTime = ev.target.value;
      this._render();
      this.shadowRoot.querySelector(".sheet").scrollTop = top;
    });
    this.shadowRoot.querySelector("[data-xin]")?.addEventListener("change", (ev) => {
      if (!pickValue(ev.currentTarget).length !== !(this._draft.exit_detect?.inside || []).length) redraw();
    });
    // Personen bei „alle weg“: ob ein Bestätigungsfenster nötig ist, hängt davon ab (ADR 0022)
    this.shadowRoot.querySelectorAll('[data-am="auto_away_persons"]').forEach((el) => el.addEventListener("change", redraw));
    wirePickers(this.shadowRoot);
    this.shadowRoot.querySelector('[data-act="away-entity-clear"]')?.addEventListener("click", () => {
      this._collect();
      this._draft.automation.auto_away_entity = null;
      const top = this.shadowRoot.querySelector(".sheet").scrollTop;
      this._render();
      this.shadowRoot.querySelector(".sheet").scrollTop = top;
    });
    this.shadowRoot.querySelectorAll("[data-rec]").forEach((btn) =>
      btn.addEventListener("click", () => {
        this._collect();
        this._draft.return[btn.dataset.rec] = Number(btn.dataset.value);
        const top = this.shadowRoot.querySelector(".sheet").scrollTop;
        this._render();
        this.shadowRoot.querySelector(".sheet").scrollTop = top;
      })
    );
    // Gruppen ändern die Listen "Ausgenommen" und "Ausgangstüren", der Modus bei Rückkehr die Felder
    this.shadowRoot.querySelectorAll('[data-m="zones"], [data-r="mode"], [data-c="enabled"], [data-p="enabled"], [data-x="enabled"], [data-x="expert"]').forEach((el) =>
      el.addEventListener("change", () => {
        const top = this.shadowRoot.querySelector(".sheet").scrollTop;
        this._collect();
        this._render();
        this.shadowRoot.querySelector(".sheet").scrollTop = top;
      })
    );
  }

  // --- Hinweise des Assistenten (gemeinsame Prüfung, ADR 0017) ----------------------

  _scheduleAdvice() {
    clearTimeout(this._adviceTimer);
    this._adviceTimer = setTimeout(() => this._advise(), 500);
  }

  async _advise() {
    const advisor = window.HauswachtAdvisor;
    if (!advisor || !this.isConnected || !this.shadowRoot.querySelector("[data-advice]")) return;
    this._collect();
    const seq = (this._adviceSeq = (this._adviceSeq || 0) + 1);
    // Geprüft wird der Entwurf, wie er nach „Speichern“ wäre – gespeichert wird nichts
    const result = await advisor.check(this.hass, "profile_save", this._payload(), this._lang);
    if (seq !== this._adviceSeq) return; // inzwischen neuere Eingabe
    this._advice = (result.findings || []).filter((f) => f.profile && f.profile === result.item);
    this._showAdvice();
  }

  _showAdvice() {
    const advisor = window.HauswachtAdvisor;
    const box = this.shadowRoot.querySelector("[data-advice]");
    if (!advisor || !box) return;
    // Hier lässt sich nur das eigene Profil ändern; allgemeine Vorschläge stehen nur als Text da
    box.innerHTML = advisor.render(this._advice || [], this._lang, (fix) => fix.profile !== null);
    box.querySelectorAll("[data-advfix]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const [i, j] = btn.dataset.advfix.split(":").map(Number);
        const finding = this._advice[i];
        const fix = finding.fixes[j];
        if (!advisor.confirm(fix, finding, this._lang)) return;
        this._collect();
        advisor.apply(this._draft, fix.path, fix);
        const top = this.shadowRoot.querySelector(".sheet").scrollTop;
        this._render();
        this.shadowRoot.querySelector(".sheet").scrollTop = top;
      })
    );
  }

  async _refreshChoices() {
    // Auswahllisten neu holen (z. B. neuer Zeitplan) – Eingaben bleiben
    this._collect();
    try {
      const fresh = await this.hass.callWS({ type: "hauswacht/settings/get" });
      this.settings.profile_edit.choices = fresh.profile_edit.choices;
      this.settings.entities = fresh.entities;
    } catch (_err) {
      // bleibt bei der alten Liste
    }
    const top = this.shadowRoot.querySelector(".sheet").scrollTop;
    this._render();
    this.shadowRoot.querySelector(".sheet").scrollTop = top;
  }

  _gotoPresence() {
    // System → Anwesenheit öffnen; ungespeicherte Änderungen nur nach Rückfrage verwerfen
    this._collect();
    if (JSON.stringify(this._draft) !== this._start && !window.confirm(this._t("presenceUnsaved"))) return;
    this.dispatchEvent(new CustomEvent("hw-goto", { bubbles: true, composed: true, detail: "sys:homecoming" }));
  }

  _close() {
    this.dispatchEvent(new CustomEvent("hw-close", { bubbles: true, composed: true }));
  }
}

if (!customElements.get("hauswacht-profile-editor")) {
  customElements.define("hauswacht-profile-editor", HauswachtProfileEditor);
}
