// Hauswacht – Einstellungsseite, Stufe 5: System, PIN-Regeln, Aktions-Codes, Bedienteile (ADR 0011).
//
// Seitenblatt <hauswacht-system-editor> mit den Arten restart, silence, network, homecoming,
// area, page, pinrules, actioncode, learn. Gespeichert wird über
// hauswacht/settings/apply – dieselben Regeln wie im Dialog.

// Texte (Deutsch/Englisch) in eigener Datei
const { ST } = await import(`./hauswacht-panel-system-texts.js${new URL(import.meta.url).search}`);

const HELP = {
  restart: "restart",
  silence: "silence",
  network: "network",
  homecoming: "homecoming",
  person: "homecoming",
  measure: "measurements",
  area: "areas",
  page: "settingsPage",
  pinrules: "pinRules",
  actioncode: "actionCodes",
  learn: "cards",
  helper: "helper",
};

// Gemeinsam mit den anderen Dateien (hauswacht-shared.js)
const { esc: se, tr, errBox, SHEET_STYLE, saveBar, picker, pickValue, wirePickers } = await import(`./hauswacht-shared.js${new URL(import.meta.url).search}`);

// Befunde der gemeinsamen Prüfung, die zum Seitenblatt „Anwesenheit“ gehören
const PRESENCE_CODES = ["presence_unused", "away_never", "return_never", "weak_not_needed", "approach_without_direction", "location_frozen", "values_inverted", "way_unset"];

class HauswachtSystemEditor extends HTMLElement {
  // open({hass, settings, kind, item}) – item: ID (Bereich, Aktions-Code, Bedienteil) oder null
  open(options) {
    Object.assign(this, options);
    const sys = this.settings.system;
    this._errors = {};
    this._details = {};
    this._busy = false;
    this._sure = false;
    const copy = (v) => JSON.parse(JSON.stringify(v));
    const kind = this.kind;
    if (kind === "restart") this._draft = copy(sys.restart);
    else if (kind === "silence") this._draft = copy(sys.silence);
    else if (kind === "network") this._draft = copy(sys.network);
    else if (kind === "homecoming" || kind === "person") {
      this._draft = copy(sys.homecoming);
      this._person = kind === "person" ? this.item || null : null;
      this._whatif = null;
      this._wiDirty = false;
    }
    else if (kind === "measure") this._draft = { ...copy(sys.measure), was: sys.measure.enabled, confirm: false };
    else if (kind === "page") this._draft = { enabled: sys.settings_page };
    else if (kind === "pinrules") this._draft = { ...copy(sys.pin_rules), master_pin: "", remove_master_pin: false };
    else if (kind === "learn") this._draft = { minutes: sys.controls.learn_minutes };
    else if (kind === "helper") this._draft = { source: "", name: "", upper: "", lower: "", hysteresis: 0, type: "technical", target: "__always__" };
    else if (kind === "area") this._draft = copy(sys.areas.find((a) => a.id === this.item) || { name: "", icon: "mdi:home-outline", profiles: [] });
    else if (kind === "actioncode") {
      this._draft = copy(
        sys.action_codes.codes.find((c) => c.id === this.item) || {
          name: "", code: "", key: "arm_day_zones", keypad: sys.action_codes.all_keypads, action: "event", profile: null,
        }
      );
    }
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this._render();
  }

  get _lang() {
    return (this.hass?.language || "en").startsWith("de") ? "de" : "en";
  }

  _t(key) {
    return tr(ST, this._lang, key);
  }

  _err(key) {
    return errBox(this._t("errors"), this._errors[key], (text) => text.replace("{c}", this._details.conflict || ""));
  }

  // --- „weg“ nur mit Beleg (ADR 0015) ---------------------------------------------

  // Beschriftung mit ⓘ (0.62)
  _lab(key, label) {
    return `<label>${se(label)}${this._info(key, "", true)}</label>`;
  }

  // „So verhält sich das:“
  _howLine(text) {
    return text ? `<div class="how"><b>${se(this._t("howLabel"))}</b> ${se(text)}</div>` : "";
  }

  _info(key, suffix = "", optional = false) {
    // ⓘ: Mauszeiger drauf zeigt den Text, Tippen klappt ihn auf
    const text = this._t("proofInfo")[key] || this._t("fieldInfo")[key] || "";
    if (optional && !text) return "";
    const id = suffix ? `${key}:${suffix}` : key;
    return ` <button type="button" class="info" data-info="${se(id)}" title="${se(text)}" aria-label="${se(this._t("infoLabel"))}">ⓘ</button><span class="tip" data-tip="${se(id)}" hidden>${se(text)}</span>`;
  }

  _pinHow(d) {
    const h = this._t("how");
    const parts = [d.pin_users.length || d.master ? h.pinOn : h.pinOff];
    if (d.pin_users.length || d.master) {
      parts.push(d.code_arm_required ? h.armPin : h.armNoPin);
      parts.push(d.buttons_without_pin ? h.buttonsFree : d.end_alarm_without_pin ? h.endFree : h.buttonsPin);
    }
    return parts.join(" ");
  }

  _helperHow(d) {
    const h = this._t("how");
    const parts = [];
    if (d.upper !== "" && d.upper !== null) parts.push(h.upper.replace("{v}", d.upper).replace("{b}", Number(d.upper) - Number(d.hysteresis || 0)));
    if (d.lower !== "" && d.lower !== null) parts.push(h.lower.replace("{v}", d.lower).replace("{b}", Number(d.lower) + Number(d.hysteresis || 0)));
    return parts.length ? parts.join(" ") : h.helperEmpty;
  }

  _proofRecommend(d) {
    // Aus der Messung „Weggehen“: längste Zeit Tür → weg, plus 5 Minuten Puffer
    const longest = Math.max(0, ...((d.measurements?.persons || []).map((p) => p.longest_left || 0)));
    if (!longest) return { minutes: 15, measured: null };
    return { minutes: Math.min(d.proof_max_window, Math.max(15, Math.ceil(longest / 60) + 5)), measured: Math.ceil(longest / 60) };
  }

  _presRule(person, d) {
    d.presence = d.presence || {};
    const way = d.default_way || "all";
    d.presence[person] = d.presence[person] || {
      arrive_off: [], leave_off: [], leave_on: [], mode: way, door: true,
      trigger: way === "ha" ? person : null, trigger_away: [], trigger_home: [], trigger_attr: null, trigger_unknown: false, trigger_min: 60,
    };
    const r = d.presence[person];
    r.leave_on = r.leave_on || [];
    r.trigger_away = Array.isArray(r.trigger_away) ? r.trigger_away : r.trigger_away ? [r.trigger_away] : [];
    r.trigger_home = r.trigger_home || [];
    if (r.trigger_min === undefined || r.trigger_min === null) r.trigger_min = 60;
    return r;
  }

  _presenceTable(person, d, withWay = true) {
    // Anwesenheit je Person (ADR 0021): je Signal Ankommen/Weggehen, Weggehen-Regel, Klartext
    const rule = this._presRule(person, d);
    const pname = (d.person_choices.find((c) => c.id === person) || { name: person }).name;
    const sname = (id) => (id === person ? this._t("presPersonRow").replace("{name}", pname) : (d.signal_choices.find((c) => c.id === id) || { name: id }).name);
    const rows = [person, ...(d.signals[person] || [])];
    const nowText = (id) => {
      const v = (d.signal_now || {})[id];
      const vals = this._t("presNowVals");
      return v === true ? vals.home : v === false ? vals.away : v === "direction" ? vals.direction : vals.unknown;
    };
    const key = (id) => se(`${person}|${id}`);
    const body = rows
      .map((id) => `<tr><td title="${se(id)}">${se(sname(id))}<div class="wm" data-wm="${key(id)}"></div></td>
        <td class="c"><input type="checkbox" data-pa="${key(id)}" ${rule.arrive_off.includes(id) ? "" : "checked"} aria-label="${se(this._t("presArrive"))}"></td>
        <td class="c">${(d.directions || []).includes(id)
          ? `<input type="checkbox" data-plon="${key(id)}" ${rule.leave_on.includes(id) ? "checked" : ""} aria-label="${se(this._t("presLeave"))}" title="${se(this._t("haDirNote"))}">`
          : `<input type="checkbox" data-pl="${key(id)}" ${rule.leave_off.includes(id) ? "" : "checked"} aria-label="${se(this._t("presLeave"))}">`}</td>
        <td>${se(nowText(id))}</td></tr>`)
      .join("");
    const one = rule.mode === "one";
    const ways = this._t("ways");
    const waySelect = `<label>${se(this._t("wayLabel").replaceAll("{name}", pname))} ${this._info("presMode", person)}</label>
      <select data-pmode="${se(person)}">${["ha", "all", "one"].map((m) => `<option value="${m}" ${rule.mode === m ? "selected" : ""}>${se(ways[m])}</option>`).join("")}</select>
      <div class="muted">${se(this._t("wayHint")[rule.mode] || "")}</div>`;
    const way = withWay ? waySelect : "";
    if (rule.mode === "ha") {
      return `${this._presenceUses(person, pname, d)}<div class="pres">${way}${this._haBlock(person, pname, rule, d)}${this._distanceBlock(person, d)}</div>`;
    }
    return `${this._presenceUses(person, pname, d)}<div class="pres">${way}<b>${se(this._t("presTitle"))}</b>${this._info("presence", person)}
      <div class="ptwrap"><table class="pt"><thead><tr><th>${se(this._t("presSignal"))}</th><th>${se(this._t("presArrive"))}</th><th>${se(this._t("presLeave"))}</th><th>${se(this._t("presNow"))}</th></tr></thead><tbody>${body}</tbody></table></div>
      ${one ? `<div class="chk"><input type="checkbox" data-pdoor="${se(person)}" ${rule.door ? "checked" : ""}><span>${se(this._t("presDoor"))}${this._info("presDoor", person)}</span></div>` : ""}
      ${one && !rule.door ? `<div class="warn">${se(this._t("presNoDoorWarn").replaceAll("{name}", pname))}</div>` : ""}
      ${this._presenceWarn(person, pname, rows, rule)}
      <div class="how"><b>${se(this._t("howLabel"))}</b> ${se(this._presenceHow(person, pname, rows, rule, sname, d))}</div>
      <div class="wi" data-wi="${se(person)}"></div>${this._distanceBlock(person, d)}</div>`;
  }

  // Entfernung für die Annäherung (ADR 0028): automatisch oder eigener Sensor
  _distanceBlock(person, d) {
    const info = (d.distance || {})[person] || {};
    const choices = d.distance_choices || [];
    const auto = info.auto === "gps" ? this._t("distAutoGps") : info.auto ? this._t("distAutoSensor").replace("{s}", info.auto_name || info.auto) : this._t("distAutoNone");
    return `<label>${se(this._t("distLabel"))}${this._info("distance", person)}</label>
      ${picker({ attrs: `data-pdist="${se(person)}"`, value: info.manual || "", choices, lang: this._lang, placeholder: this._t("distAuto") })}
      <div class="muted">${se(info.manual ? this._t("distManual") : auto)}</div>`;
  }

  _haKind(entity) {
    const domain = String(entity || "").split(".")[0];
    if (["person", "device_tracker"].includes(domain)) return "tracker";
    if (["binary_sensor", "input_boolean", "switch"].includes(domain)) return "onoff";
    return "none";
  }

  _haValue(raw, rule) {
    // Wie ha_value im Kern (core/presence_rules.py) – für „Jetzt“ und die Vorschau
    const unknown = ["unknown", "unavailable", ""];
    const items = Array.isArray(raw) ? raw.map(String) : null;
    if (!items && (raw === null || raw === undefined || unknown.includes(String(raw)))) return rule.trigger_unknown ? false : null;
    const match = (vals) => (items ? items.some((i) => vals.includes(i)) : vals.includes(String(raw)));
    const home = rule.trigger_home || [];
    const away = rule.trigger_away || [];
    if (home.length) return match(home) ? true : !away.length || match(away) ? false : null;
    if (away.length) return !match(away);
    const kind = this._haKind(rule.trigger);
    if (kind === "tracker") return match(["home"]);
    if (kind === "onoff") return match(["on"]) ? true : match(["off"]) ? false : null;
    return null;
  }

  _haBlock(person, pname, rule, d) {
    // „Home Assistant entscheidet“ (ADR 0022): eine Entität, Werte für „weg“, Mindestdauer
    const choices = d.trigger_choices || [];
    const entity = rule.trigger || person;
    const shown = choices.find((c) => c.id === entity)?.name || entity;
    const kind = this._haKind(entity);
    const state = this.hass?.states?.[entity];
    const raw = state ? (rule.trigger_attr ? state.attributes?.[rule.trigger_attr] : state.state) : null;
    const value = this._haValue(raw, rule);
    const vals = this._t("haVals");
    const vtext = value === true ? vals.home : value === false ? vals.away : vals.unknown;
    const rawText = Array.isArray(raw) ? raw.join(", ") : raw ?? "–";
    const list = (a) => (a || []).join(", ");
    const minText = this._duration(rule.trigger_min);
    const away = rule.trigger_away.length
      ? this._t("haHowAway").replace("{v}", list(rule.trigger_away))
      : kind === "onoff" ? this._t("haHowAwayOff") : this._t("haHowAwayDefault");
    const home = rule.trigger_home.length
      ? this._t("haHowHomeOwn").replaceAll("{name}", pname).replace("{v}", list(rule.trigger_home))
      : this._t("haHowHome").replaceAll("{name}", pname);
    const how = this._t("haHow")
      .replaceAll("{name}", pname)
      .replace("{e}", shown)
      .replace("{attr}", rule.trigger_attr ? this._t("haHowAttr").replace("{a}", rule.trigger_attr) : "")
      .replace("{away}", away)
      .replace("{min}", minText)
      .replace("{home}", home) + (rule.trigger_unknown ? this._t("haHowUnknown") : "");
    // „Werte umkehren (an = weg)“ (Nachtrag 0.68): dieselbe Speicherung wie „weg“ = on
    const inverted = rule.trigger_away.length === 1 && rule.trigger_away[0] === "on" && !rule.trigger_home.length;
    const expertOpen = rule.trigger_attr || rule.trigger_home.length || rule.trigger_unknown;
    return `<label>${se(this._t("haEntity"))}</label>
      ${picker({ attrs: `data-ptrig="${se(person)}"`, value: entity, choices, lang: this._lang, placeholder: this._t("haPick") })}
      ${kind === "onoff" ? `<div class="chk"><input type="checkbox" data-ptinv="${se(person)}" ${inverted ? "checked" : ""}><span>${se(this._t("haInvert"))}</span></div>
      <div class="muted">${se(this._t(inverted ? "haInvertOn" : "haInvertOff").replaceAll("{name}", pname))}</div>` : ""}
      <label>${se(this._t("haAway"))}</label>
      <input data-ptaway="${se(person)}" value="${se(list(rule.trigger_away))}" placeholder="${se(this._t("haAwayDefault").replace("{d}", this._t("haDefaults")[kind]))}">
      ${kind === "none" && !rule.trigger_away.length && !rule.trigger_home.length ? `<div class="warn">${se(this._t("haNoValues").replaceAll("{name}", pname))}</div>` : ""}
      <label>${se(this._t("haMin"))}</label>
      <input class="small" type="number" min="0" max="1800" data-ptmin="${se(person)}" value="${se(rule.trigger_min)}">
      <details class="geo"${expertOpen ? " open" : ""}><summary>${se(this._t("haExpert"))}</summary>
        <label>${se(this._t("haAttr"))}</label>
        <input data-ptattr="${se(person)}" value="${se(rule.trigger_attr || "")}">
        <label>${se(this._t("haHome"))}</label>
        <input data-pthome="${se(person)}" value="${se(list(rule.trigger_home))}">
        <div class="chk"><input type="checkbox" data-ptunk="${se(person)}" ${rule.trigger_unknown ? "checked" : ""}><span>${se(this._t("haUnknown"))}</span></div>
        ${rule.trigger_unknown ? `<div class="warn">${se(this._t("haUnknownWarn").replaceAll("{name}", pname))}</div>` : ""}
      </details>
      <div class="muted">${se(this._t("haNow").replace("{raw}", rawText).replace("{v}", vtext))}</div>
      <div class="how"><b>${se(this._t("howLabel"))}</b> ${se(how)}</div>`;
  }

  _duration(seconds) {
    const sec = Number(seconds) || 0;
    if (this._lang === "en") return sec < 60 ? `${sec} s` : `${Math.round((sec / 60) * 10) / 10} min`;
    return sec < 60 ? `${sec} s` : `${String(Math.round((sec / 60) * 10) / 10).replace(".", ",")} min`;
  }

  _presenceUses(person, pname, d) {
    // Wofür die Anwesenheit dieser Person zählt – und wo sie wegen eines eigenen Auslösers nicht zählt
    const uses = (d.uses || {})[person];
    if (!uses) return "";
    const kinds = this._t("presUseKinds");
    const used = uses.filter((u) => u.kind !== "away_ignored").map((u) => kinds[u.kind].replace("{p}", u.profile || ""));
    const ignored = uses.filter((u) => u.kind === "away_ignored").map((u) => `<div class="muted">${se(this._t("presUseIgnored").replace("{p}", u.profile).replace("{name}", pname))}</div>`).join("");
    const line = used.length
      ? `<div class="uses"><b>${se(this._t("presUses"))}</b> ${se(used.join(" · "))}</div>`
      : `<div class="warn">${se(this._t("presUseNone").replaceAll("{name}", pname))}</div>`;
    return line + ignored;
  }

  // --- „Was wäre wenn“ (ADR 0021): Messwerte, Empfehlung, Haus – live mit dem Entwurf ----------

  _dur(sec) {
    if (sec === null || sec === undefined) return "–";
    return sec < 90 ? `~${Math.round(sec)} s` : `~${Math.round(sec / 60)} min`;
  }

  _wiFill() {
    const root = this.shadowRoot;
    const d = this._draft;
    if (!root || !d || this.kind !== "homecoming") return;
    const wi = this._whatif || d.whatif || { enabled: false };
    const persons = wi.persons || {};
    const pname = (p) => (d.person_choices.find((c) => c.id === p) || { name: p }).name;
    root.querySelectorAll("[data-wm]").forEach((el) => {
      const raw = el.dataset.wm;
      const cut = raw.indexOf("|");
      const info = (persons[raw.slice(0, cut)]?.signals || []).find((x) => x.id === raw.slice(cut + 1));
      el.textContent = info ? this._wmText(info) : "";
    });
    root.querySelectorAll("[data-wi]").forEach((el) => {
      const p = el.dataset.wi;
      el.innerHTML = this._wiPerson(p, pname(p), wi, persons[p]);
    });
    root.querySelectorAll('[data-act="wi-apply"]').forEach((btn) =>
      btn.addEventListener("click", () => {
        this._collect();
        const p = btn.dataset.person;
        const adv = ((this._whatif || d.whatif || {}).persons || {})[p]?.advice;
        if (!adv) return;
        const rule = this._presRule(p, d);
        rule.mode = adv.mode;
        rule.door = true;
        rule.leave_off = [...(adv.leave_off || [])];
        this._render();
      })
    );
    const house = root.querySelector("[data-wihouse]");
    if (house) {
      const rows = Object.values(wi.enabled ? wi.profiles || {} : {});
      house.hidden = !wi.enabled;
      house.innerHTML = !wi.enabled
        ? ""
        : rows.length
          ? `<b>${se(this._t("wiHouseTitle"))}</b>${rows.map((r) => this._wiHouse(r, wi)).join("")}<div class="muted">${se(this._t("wiHouseHint"))}</div>`
          : `<b>${se(this._t("wiHouseTitle"))}</b><div class="muted">${se(this._t("wiHouseNone"))}</div>`;
    }
  }

  _wmText(info) {
    if (!info.trips) return this._t("wmNone");
    const parts = [];
    if (info.seen >= Math.max(1, Math.round(info.trips * 0.5))) parts.push(this._t("wmSeen").replace("{t}", this._dur(info.median)));
    else parts.push(this._t("wmNever").replace("{seen}", info.seen).replace("{n}", info.trips));
    let mist = info.mistakes === 1 ? this._t("wmMistake1") : this._t("wmMistakes").replace("{n}", info.mistakes);
    if (info.mistakes && info.longest_mistake) mist += this._t("wmLongest").replace("{t}", this._dur(info.longest_mistake));
    parts.push(mist);
    return parts.join(" · ");
  }

  _wiPerson(p, name, wi, info) {
    if (!wi.enabled) return `<div class="muted">${se(this._t("wiOff"))}</div>`;
    if (this._presRule(p, this._draft).mode === "ha") return `<div class="muted">${se(this._t("wiTrigger"))}</div>`;
    if (!info) return `<div class="muted">${se(this._t("wiNotObserved").replaceAll("{name}", name))}</div>`;
    const d = this._draft;
    const modes = this._t("presModes");
    const adv = info.advice;
    const rule = this._presRule(p, d);
    const sname = (id) => (id === p ? name : (d.signal_choices.find((c) => c.id === id) || { name: id }).name);
    const advOff = adv.leave_off || [];
    const sameSet = advOff.length === rule.leave_off.length && advOff.every((x) => rule.leave_off.includes(x));
    const same = rule.mode === adv.mode && (adv.mode === "all" || rule.door) && sameSet;
    const cell = (o, key) => {
      if (key === "median") return o.detected ? this._dur(o.median) : this._t("wiMissed");
      return o.mistakes === null ? this._t("wiProtected") : this._t("wiTimes").replace("{n}", o.mistakes);
    };
    const missed = (o) => (o.detected < o.trips ? ` (${o.trips - o.detected}× ${this._t("wiMissed").toLowerCase()})` : "");
    const night = info.no_door.night ? this._t("wiNight").replace("{n}", info.no_door.night) : "";
    const title = info.enough
      ? this._t("wiTitle").replace("{name}", name).replace("{mode}", modes[adv.mode])
      : this._t("wiPrelim").replace("{name}", name).replace("{n}", info.trips).replace("{m}", info.min_trips).replace("{d}", wi.days);
    const untick = advOff.filter((x) => !rule.leave_off.includes(x)).map(sname);
    const tick = rule.leave_off.filter((x) => !advOff.includes(x)).map(sname);
    const changes = [
      untick.length ? this._t("wiUntick").replace("{list}", untick.join(", ")) : "",
      tick.length ? this._t("wiTick").replace("{list}", tick.join(", ")) : "",
    ].filter(Boolean).join(" ");
    let why = "";
    const one = info.best_one;
    if (adv.mode === "all" && one && one.trips) {
      const list = one.leave.map(sname).join(", ");
      const need = Math.max(1, Math.round(one.trips * 0.8));
      why = (one.mistakes || 0) > info.max_mistakes
        ? this._t("wiWhyNot").replace("{list}", list).replace("{t}", this._dur(one.median)).replace("{n}", one.mistakes).replace("{max}", info.max_mistakes)
        : one.detected < need
          ? this._t("wiWhyNotFew").replace("{list}", list).replace("{d}", one.detected).replace("{n}", one.trips)
          : "";
    }
    return `<div class="wibox"><b>${se(title)}</b>
      ${changes ? `<div>${se(changes)}</div>` : ""}
      <table class="wt"><thead><tr><th></th><th>${se(this._t("wiNow"))}</th><th>${se(info.enough ? this._t("wiWith") : this._t("wiPrelimCol"))}</th></tr></thead><tbody>
      <tr><td>${se(this._t("wiDetected"))}</td><td>${se(cell(info.current, "median") + missed(info.current))}</td><td>${se(cell(adv, "median") + missed(adv))}</td></tr>
      <tr><td>${se(this._t("wiMistakes"))}</td><td>${se(cell(info.current, "m"))}</td><td>${se(cell(adv, "m"))}</td></tr></tbody></table>
      ${why ? `<div class="muted">${se(why)}</div>` : ""}
      <div class="muted">${se(this._t("wiWait").replace("{w}", info.wait).replace("{src}", (info.wait_profile_name ? this._t("wiWaitProfile").replace("{p}", info.wait_profile_name) : this._t("wiWaitDefault")).replace("{w}", info.wait)))}</div>
      <div class="muted">${se(this._t("wiBasis").replace("{n}", info.trips).replace("{d}", wi.days))}</div>
      <div class="muted">${se(this._t("wiNoDoor").replace("{n}", info.no_door.mistakes).replace("{night}", night))}</div>
      ${rule.mode === "all" || adv.mode === "all" ? `<div class="muted">${se(this._t("wiAllNote"))}</div>` : ""}
      ${!info.enough ? "" : same ? `<div class="muted">${se(this._t("wiSame"))}</div>` : `<button type="button" class="b" data-act="wi-apply" data-person="${se(p)}">${se(this._t("wiApply"))}</button>`}</div>`;
  }

  _wiHouse(r, wi) {
    if (r.trigger) return `<div class="muted">${se(this._t("wiHouseTrigger").replace("{p}", r.name || ""))}</div>`;
    if (!r.observed) return `<div class="muted">${se(this._t("wiHouseNot").replace("{p}", r.name || ""))}</div>`;
    const line = (label, res, wait) =>
      this._t("wiHouse")
        .replace("{p}", r.name)
        .replace("{w}", wait)
        .replace("{d}", wi.days)
        .replace("{label}", label)
        .replace("{n}", res.armed)
        .replace("{after}", res.after !== null ? this._t("wiAfter").replace("{m}", String(res.after).replace(".", this._lang === "de" ? "," : ".")) : "")
        .replace("{wrong}", res.wrong ? this._t("wiWrong").replace("{n}", res.wrong) : "")
        .replace("{short}", res.short ? this._t("wiShort").replace("{n}", res.short) : "");
    const out = [line(this._t("wiHouseNow"), r.current, r.delay), line(this._t("wiHouseAdv"), r.advised, r.delay)];
    return out.map((t) => `<div class="wih">${se(t)}</div>`).join("");
  }

  _scheduleWhatif() {
    if (this.kind !== "homecoming") return;
    clearTimeout(this._wiTimer);
    this._wiTimer = setTimeout(() => this._fetchWhatif(), 400);
  }

  async _fetchWhatif() {
    if (!this.isConnected || !this.hass) return;
    this._collect();
    const seq = (this._wiSeq = (this._wiSeq || 0) + 1);
    const [, data] = this._payload();
    try {
      const result = await this.hass.callWS({ type: "hauswacht/presence/whatif", data });
      if (seq !== this._wiSeq) return;
      this._whatif = result;
      this._wiFill();
    } catch (err) {
      // Nur Anzeige – bei einem Fehler bleibt der letzte Stand stehen
    }
  }

  _presenceWarn(person, pname, rows, rule) {
    const out = [];
    if (!rows.some((id) => !rule.arrive_off.includes(id))) out.push(this._t("presNoArrive"));
    if (!rows.some((id) => !rule.leave_off.includes(id))) out.push(this._t("presNoLeave"));
    return out.map((t) => `<div class="warn">${se(t.replaceAll("{name}", pname))}</div>`).join("");
  }

  _presenceHow(person, pname, rows, rule, sname, d) {
    const arrive = rows.filter((id) => !rule.arrive_off.includes(id)).map(sname);
    const leave = rows.filter((id) => !rule.leave_off.includes(id)).map(sname);
    const parts = [];
    if (arrive.length) parts.push(this._t("presHowArrive").replace("{list}", arrive.join(this._t("presOr"))));
    if (leave.length) {
      if (rule.mode === "one") {
        const text = rule.door ? this._t("presHowOne") : this._t("presHowOneNoDoor");
        parts.push(text.replace("{list}", leave.join(this._t("presOr"))).replace("{w}", String(d.proof_weak_window)));
        parts.push(this._t("presHowAlso"));
      } else {
        parts.push(this._t("presHowAll").replace("{list}", leave.join(this._t("presAnd"))));
      }
    }
    if (rows.some((id) => !rule.arrive_off.includes(id) && rule.leave_off.includes(id))) parts.push(this._t("presHowStale"));
    return parts.join(" ").replaceAll("{name}", pname);
  }

  _weakPick(person, d) {
    // Beleg für „weg“ je Person: nur Ortung (sicher) oder auch Tür + Signal (unsicher)
    const weak = d.proof_weak.includes(person);
    const opts = [["fix", this._t("proofKinds").fix], ["weak", this._t("proofKinds").weak]];
    return `<label>${se(this._t("proofKind"))} ${this._info("weak", person)}</label>
      <select data-weak="${se(person)}">${opts.map(([v, l]) => `<option value="${v}" ${(v === "weak") === weak ? "selected" : ""}>${se(l)}</option>`).join("")}</select>
      ${weak ? `<div class="warn">${se(this._t("proofWeakWarn"))}</div>` : ""}`;
  }

  _geofencePick(person, d) {
    // Signale/Tracker ohne Koordinaten, die als Ortung zählen sollen (ADR 0018)
    const known = (d.geofence_choices || {})[person] || [];
    const extra = (d.signals[person] || []).filter((id) => !known.some((c) => c.id === id)).map((id) => ({ id, name: (d.signal_choices.find((c) => c.id === id) || { name: id }).name }));
    const items = [...known, ...extra];
    const geo = d.proof_geofence || [];
    const rows = items.length
      ? items.map((x) => `<div class="chk"><input type="checkbox" data-geo="${se(x.id)}" ${geo.includes(x.id) ? "checked" : ""}><span>${se(x.name)}</span></div>`).join("")
      : `<div class="muted">${se(this._t("geofenceNone"))}</div>`;
    return `<details class="geo"${items.some((x) => geo.includes(x.id)) ? " open" : ""}><summary>${se(this._t("geofence"))}</summary><div class="muted">${se(this._t("geofenceHint"))}</div>${rows}</details>`;
  }

  _weakRecommend(d) {
    // Längste Zeit „Tür auf“ → ein einzelnes Signal „weg“ bei den Personen mit Tür + Signal, plus 2 min
    const rows = (d.measurements?.persons || []).filter((p) => d.proof_weak.includes(p.id));
    const longest = Math.max(0, ...rows.map((p) => p.longest_signal_left || 0));
    if (!longest) return { minutes: 5, measured: null };
    return { minutes: Math.min(d.proof_weak_max, Math.max(3, Math.ceil(longest / 60) + 2)), measured: Math.ceil(longest / 60) };
  }

  _proofHow(d) {
    const text = this._t("proofHow")[d.proof_accuracy] || "";
    return text.replaceAll("{w}", String(d.proof_window));
  }

  _proofForm(d) {
    const rec = this._proofRecommend(d);
    const recText = rec.measured === null ? this._t("proofRecDefault") : this._t("proofRecMeasured").replace("{m}", rec.measured).replace("{r}", rec.minutes);
    const noFix = d.no_fix.length ? `<div class="warn">${se(this._t("proofNoFix").replace("{names}", d.no_fix.join(", ")))}</div>` : "";
    return `<div class="box"><b>${se(this._t("proofTitle"))}</b>
        <div class="muted">${se(this._t("proofIntro"))}</div>
        <label>${se(this._t("proofAccuracy"))} ${this._info("accuracy")}</label>${this._select("proof_accuracy", d.proof_accuracy, d.proof_accuracies.map((x) => [x, this._t("proofAccuracies")[x] || x]))}
        <div class="how"><b>${se(this._t("howLabel"))}</b> <span data-how>${se(this._proofHow(d))}</span></div>
        ${noFix}
        <details class="more" ${this._moreOpen ? "open" : ""}><summary>${se(this._t("moreSettings"))}</summary>
          <label>${se(this._t("proofWindow"))} ${this._info("window")}</label>
          <input class="small" type="number" min="1" max="${d.proof_max_window}" data-f="proof_window" value="${se(d.proof_window)}">
          <div class="muted">${se(recText)} ${Number(d.proof_window) === rec.minutes ? "" : `<button type="button" class="b" data-act="proof-rec" data-field="proof_window" data-value="${rec.minutes}">${se(this._t("apply"))}</button>`}</div>
          ${d.proof_weak.length || Object.values(d.presence || {}).some((r) => r.mode === "one") ? this._weakWindow(d) : ""}
        </details></div>
      <div class="box"><b>${se(this._t("conflictTitle"))}</b>
        <div class="muted">${se(this._t("conflictIntro"))}</div>
        <label>${se(this._t("conflictMinutes"))}</label>
        <input class="small" type="number" min="1" max="120" data-f="conflict_minutes" value="${se(d.conflict_minutes ?? 10)}">
        ${this._chk("conflict_notify", d.conflict_notify, this._t("conflictNotify"))}
        <div class="how"><b>${se(this._t("howLabel"))}</b> ${se(this._t("conflictHow").replaceAll("{m}", String(d.conflict_minutes ?? 10)).replace("{msg}", d.conflict_notify ? this._t("conflictHowBoth") : this._t("conflictHowB")))}</div></div>
      <div class="box"><b>${se(this._t("refreshTitle"))}</b>
        ${this._chk("refresh_on_door", d.refresh_on_door, this._t("refreshOn"))}
        <div class="how"><b>${se(this._t("howLabel"))}</b> ${se(this._t("refreshHow"))}</div></div>`;
  }

  _weakWindow(d) {
    const rec = this._weakRecommend(d);
    const recText = rec.measured === null ? this._t("weakRecDefault") : this._t("weakRecMeasured").replace("{m}", rec.measured).replace("{r}", rec.minutes);
    return `<label>${se(this._t("weakWindow"))} ${this._info("weakWindow")}</label>
          <input class="small" type="number" min="1" max="${d.proof_weak_max}" data-f="proof_weak_window" value="${se(d.proof_weak_window)}">
          <div class="muted">${se(recText)} ${Number(d.proof_weak_window) === rec.minutes ? "" : `<button type="button" class="b" data-act="proof-rec" data-field="proof_weak_window" data-value="${rec.minutes}">${se(this._t("apply"))}</button>`}</div>`;
  }

  _chk(field, checked, label) {
    return `<div class="chk"><input type="checkbox" data-b="${se(field)}" ${checked ? "checked" : ""}><span>${se(label)}${this._info(field, "", true)}</span></div>`;
  }

  _select(field, value, entries) {
    return `<select data-f="${se(field)}">${entries.map(([v, l]) => `<option value="${se(v)}" ${v === value ? "selected" : ""}>${se(l)}</option>`).join("")}</select>`;
  }

  // Mehrere Entitäten wählen (Suchfeld mit Häkchen-Liste) – nur aus der Liste
  _entityList(where, list, choices) {
    return picker({ attrs: `data-hwl="${se(where)}"`, value: list, choices, multi: true, free: false, lang: this._lang });
  }

  // Eine Entität wählen: Suchfeld mit Liste; eine passende Entitäts-ID geht auch von Hand
  _entityPick(field, value, choices) {
    return picker({ attrs: `data-pick="${se(field)}"`, value: value || "", choices, lang: this._lang });
  }


  _form() {
    const d = this._draft;
    const sys = this.settings.system;
    const k = this.kind;
    if (k === "restart") {
      const areas = sys.areas.filter((a) => sys.profiles.some((p) => p.area === a.id));
      const perArea = d.behavior === "armed"
        ? areas.map((a) => {
            const entries = [["", this._t("none")], ...sys.profiles.filter((p) => p.area === a.id).map((p) => [p.id, p.name])];
            return `<label>${se(this._t("restartProfile"))}${areas.length > 1 ? ` – ${se(a.name)}` : ""}${this._info("restart_profile", a.id, true)}</label><select data-rp="${se(a.id)}">${entries.map(([v, l]) => `<option value="${se(v)}" ${v === (d.profiles[a.id] || "") ? "selected" : ""}>${se(l)}</option>`).join("")}</select>`;
          }).join("")
        : "";
      return `<h2>${se(this._t("restart"))}</h2>
        ${this._lab("behavior", this._t("behavior"))}${this._select("behavior", d.behavior, d.behaviors.map((b) => [b, this._t("behaviors")[b]]))}
        ${this._howLine(this._t("behaviorHint")[d.behavior] || "")}${perArea}${this._err("base")}
        ${d.behavior === "restore" ? `${this._chk("continue_alarm", d.continue_alarm, this._t("continueAlarm"))}<div class="muted">${se(this._t("continueHint"))}</div>` : ""}`;
    }
    if (k === "silence") {
      return `<h2>${se(this._t("silence"))}</h2>
        ${this._lab("hours", this._t("hours"))}<input class="small" type="number" min="0" max="${d.max}" data-f="hours" value="${se(d.hours)}">
        ${this._howLine(Number(d.hours) > 0 ? this._t("how").silence.replace("{h}", d.hours) : this._t("how").silenceOff)}
        <div class="muted">${se(this._t("silenceHint"))}</div>
        ${d.observation ? `<label>${se(this._t("observation"))}</label><div class="muted">${se(d.observation)}</div>` : ""}`;
    }
    if (k === "network") {
      return `<h2>${se(this._t("network"))}${this._info("network", "", true)}</h2><div class="muted">${se(this._t("networkHint"))}</div>
        ${this._entityList("net", d.entities, d.choices)}`;
    }
    if (k === "homecoming") {
      // Anwesenheit – allgemein (ADR 0025): Personen und was für alle gilt
      return `<h2>${se(this._t("homecoming"))}</h2><div class="muted">${se(this._t("homecomingIntro"))}</div>
        ${this._lab("persons", this._t("persons"))}${this._entityList("per", d.persons, d.person_choices)}
        ${this._proofForm(d)}`;
    }
    if (k === "person") {
      // Eine Person (ADR 0025): erst der Weg, dann nur dessen Felder
      const person = this._person;
      if (!person) {
        const free = d.person_choices.filter((c) => !d.persons.includes(c.id) && !(d.signal_persons || []).includes(c.id));
        return `<h2>${se(this._t("personNew"))}</h2>
          <label>${se(this._t("personPick"))}</label>
          ${picker({ attrs: "data-newperson", value: "", choices: free, free: false, lang: this._lang })}
          <div class="muted">${se(this._t("personPickHint"))}</div>`;
      }
      const pname = (d.person_choices.find((c) => c.id === person) || { name: person }).name;
      const rule = this._presRule(person, d);
      const cards = ["ha", "all", "one"]
        .map((m) => {
          const [title, text] = this._t("wayCards")[m];
          return `<label class="way${rule.mode === m ? " on" : ""}"><input type="radio" name="way" data-pway="${se(person)}" value="${m}" ${rule.mode === m ? "checked" : ""}>
            <span><b>${se(title)}</b><br><span class="muted">${se(text)}</span></span></label>`;
        })
        .join("");
      const index = this._persons(d).indexOf(person);
      const extra = rule.mode === "ha"
        ? ""
        : `${this._lab("signals", this._t("signals"))}${this._entityList(`sig:${index}`, d.signals[person] || [], d.signal_choices)}
          ${this._lab("ssids", this._t("ssids"))}<input data-f="ssids" value="${se((Array.isArray(d.ssids) ? d.ssids : [d.ssids]).join(", "))}">`;
      return `<h2>${se(pname)}</h2>
        <label>${se(this._t("wayQuestion").replace("{name}", pname))}</label><div class="ways">${cards}</div>
        ${extra}${this._presenceTable(person, d, false)}
        ${rule.mode === "all" ? this._weakPick(person, d) + this._geofencePick(person, d) : ""}`;
    }
    if (k === "measure") {
      const off = d.was && !d.enabled;
      return `<h2>${se(this._t("measureTitle"))}</h2><div class="muted">${se(this._t("measureIntro"))}</div>
        ${this._chk("enabled", d.enabled, this._t("measureOn"))}
        ${d.enabled ? `<label>${se(this._t("measureDays"))}</label>${this._select("days", String(d.days), d.choices.map((n) => [String(n), this._t("measureDaysN").replace("{d}", n)]))}` : ""}
        <div class="muted">${se(this._t("measurePrivacy"))}</div>
        ${off ? `<div class="warn">${se(this._t("measureOffWarn"))}</div>${this._chk("confirm", d.confirm, this._t("measureOffConfirm"))}${this._err("confirm")}` : ""}`;
    }
    if (k === "area") {
      return `<h2>${se(this.item ? this._t("area") : this._t("areaNew"))}</h2>
        ${this._lab("area_name", this._t("name"))}<input data-f="name" value="${se(d.name)}">${this._err("name")}
        ${this._lab("area_icon", this._t("icon"))}<input data-f="icon" value="${se(d.icon)}">
        ${this.item ? `<label>${se(this._t("areaProfiles"))}</label><div class="muted">${se(d.profiles.join(", ") || this._t("none"))}</div>` : ""}${this._err("base")}`;
    }
    if (k === "page") {
      return `<h2>${se(this._t("page"))}</h2><div class="muted">${se(this._t("pageHint"))}</div>${this._chk("enabled", d.enabled, this._t("pageShow"))}
        ${d.enabled ? "" : `<div class="warn">${se(this._t("pageWarn"))}</div>`}`;
    }
    if (k === "pinrules") {
      return `<h2>${se(this._t("pinrules"))}</h2>
        <div class="muted">${se(this._t("pinUsers"))}: ${se(d.pin_users.join(", ") || this._t("none"))}</div>
        <div class="warn">${se(this._t("pinWarn"))}</div>
        ${this._chk("code_arm_required", d.code_arm_required, this._t("codeArm"))}
        ${this._chk("end_alarm_without_pin", d.end_alarm_without_pin, this._t("endNoPin"))}
        ${this._chk("buttons_without_pin", d.buttons_without_pin, this._t("buttonsNoPin"))}
        ${this._chk("card_pin_unlinked", d.card_pin_unlinked, this._t("cardPinUnlinked"))}
        ${this._howLine(this._pinHow(d))}
        <div class="box"><b>${se(this._t("master"))}</b> <span class="muted">${se(d.master ? this._t("masterSet") : this._t("masterNone"))}</span>
          <div class="muted">${se(this._t("masterHint"))}</div>
          ${this._lab("master_pin", this._t("masterNew"))}<input type="password" inputmode="numeric" autocomplete="new-password" data-f="master_pin" value="${se(d.master_pin)}">${this._err("master_pin")}
          ${d.master ? this._chk("remove_master_pin", d.remove_master_pin, this._t("masterRemove")) : ""}</div>`;
    }
    if (k === "actioncode") {
      const ac = sys.action_codes;
      const keypads = [[ac.all_keypads, this._t("allKeypads")], ...ac.keypads.map((x) => [x.id, x.name])];
      return `<h2>${se(this.item ? this._t("actioncode") : this._t("actioncodeNew"))}</h2>
        <div class="muted">${se(this._t("codeHint"))}</div>
        ${this._lab("ac_name", this._t("name"))}<input data-f="name" value="${se(d.name)}">${this._err("name")}
        ${this._lab("ac_code", this._t("code"))}<input class="small" inputmode="numeric" data-f="code" value="${se(d.code)}">${this._err("code")}
        ${this._lab("ac_key", this._t("key"))}${this._select("key", d.key, ac.keys.map((x) => [x, this._t("keys")[x] || x]))}
        ${this._lab("ac_keypad", this._t("keypad"))}${this._select("keypad", d.keypad, keypads)}
        ${this._lab("ac_action", this._t("action"))}${this._select("action", d.action, ac.actions.map((x) => [x, this._t("actions")[x] || x]))}
        ${this._howLine((this._t("how").action || {})[d.action] || "")}
        ${d.action === "arm" ? `<label>${se(this._t("profile"))}</label>${this._select("profile", d.profile || "", [["", this._t("none")], ...sys.profiles.map((p) => [p.id, p.name])])}${this._err("profile")}` : ""}`;
    }
    if (k === "helper") {
      const sensors = this.settings.entities.filter((e) => e.domain === "sensor").map((e) => ({ id: e.id, name: `${e.name} (${e.state})` }));
      const types = this.settings.types.map((t) => [t, this.typeLabel ? this.typeLabel(t) : t]);
      const targets = [["__always__", this._t("targetAlways")], ...this.settings.groups.map((g) => [g.id, g.name])];
      return `<h2>${se(this._t("helper"))}</h2><div class="muted">${se(this._t("helperInfo"))}</div>
        ${this._lab("source", this._t("source"))}${this._entityPick("source", d.source, sensors)}${this._err("source")}
        <label>${se(this._t("helperName"))}</label><input data-f="name" value="${se(d.name)}">${this._err("name")}
        <div class="inline"><div>${this._lab("upper", this._t("upper"))}<input class="small" type="number" step="any" data-f="upper" value="${se(d.upper)}"></div>
        <div>${this._lab("lower", this._t("lower"))}<input class="small" type="number" step="any" data-f="lower" value="${se(d.lower)}"></div></div>
        ${this._lab("hysteresis", this._t("hysteresis"))}<input class="small" type="number" step="any" min="0" data-f="hysteresis" value="${se(d.hysteresis)}">
        ${this._howLine(this._helperHow(d))}
        ${this._lab("type", this._t("type"))}${this._select("type", d.type, types)}
        ${this._lab("target", this._t("target"))}${this._select("target", d.target, targets)}`;
    }
    return `<h2>${se(this._t("learn"))}</h2>
      ${this._lab("minutes", this._t("minutes"))}<input class="small" type="number" min="0" max="${this.settings.system.controls.learn_max}" data-f="minutes" value="${se(d.minutes)}">
      ${this._howLine(Number(d.minutes) > 0 ? this._t("how").learn.replace("{m}", d.minutes) : this._t("how").learnOff)}
      <div class="muted">${se(this._t("learnHint"))}</div>`;
  }

  _collect() {
    const root = this.shadowRoot;
    const d = this._draft;
    root.querySelectorAll("[data-f]").forEach((el) => (d[el.dataset.f] = el.value));
    root.querySelectorAll("[data-b]").forEach((el) => (d[el.dataset.b] = el.checked));
    root.querySelectorAll("[data-pick]").forEach((el) => (d[el.dataset.pick] = pickValue(el)));
    root.querySelectorAll("[data-hwl]").forEach((el) => {
      const list = this._list(el.dataset.hwl);
      list.splice(0, list.length, ...pickValue(el));
    });
    root.querySelectorAll("[data-rp]").forEach((el) => {
      if (el.value) d.profiles[el.dataset.rp] = el.value;
      else delete d.profiles[el.dataset.rp];
    });
    const presence = this.kind === "homecoming" || this.kind === "person";
    if (presence && typeof d.ssids === "string") {
      d.ssids = d.ssids.split(",").map((s) => s.trim()).filter(Boolean);
    }
    if (this.kind === "measure") {
      d.days = Number(d.days) || 30;
    }
    if (presence) {
      d.proof_window = Number(d.proof_window) || 15;
      d.proof_weak_window = Number(d.proof_weak_window) || 5;
      root.querySelectorAll("[data-weak]").forEach((el) => {
        const p = el.dataset.weak;
        d.proof_weak = d.proof_weak.filter((x) => x !== p);
        if (el.value === "weak") d.proof_weak.push(p);
      });
      const geo = [...root.querySelectorAll("[data-geo]")];
      if (geo.length) {
        const shown = new Set(geo.map((el) => el.dataset.geo));
        d.proof_geofence = [...(d.proof_geofence || []).filter((id) => !shown.has(id)), ...geo.filter((el) => el.checked).map((el) => el.dataset.geo)];
      }
      const more = root.querySelector("details.more");
      if (more) this._moreOpen = more.open;
      // Anwesenheit je Person (ADR 0021)
      const flip = (attr, field) =>
        root.querySelectorAll(`[${attr}]`).forEach((el) => {
          const raw = el.getAttribute(attr);
          const cut = raw.indexOf("|");
          const rule = this._presRule(raw.slice(0, cut), d);
          const id = raw.slice(cut + 1);
          rule[field] = rule[field].filter((x) => x !== id);
          if (!el.checked) rule[field].push(id);
        });
      flip("data-pa", "arrive_off");
      flip("data-pl", "leave_off");
      // Richtungssensoren: Haken heißt „zählt auch fürs Weggehen“ (ADR 0022)
      root.querySelectorAll("[data-plon]").forEach((el) => {
        const raw = el.getAttribute("data-plon");
        const cut = raw.indexOf("|");
        const rule = this._presRule(raw.slice(0, cut), d);
        const id = raw.slice(cut + 1);
        rule.leave_on = rule.leave_on.filter((x) => x !== id);
        if (el.checked) rule.leave_on.push(id);
      });
      root.querySelectorAll("[data-pway]:checked").forEach((el) => {
        const rule = this._presRule(el.dataset.pway, d);
        rule.mode = el.value;
        if (rule.mode === "ha" && !rule.trigger) rule.trigger = el.dataset.pway;
      });
      root.querySelectorAll("[data-pmode]").forEach((el) => {
        const rule = this._presRule(el.dataset.pmode, d);
        rule.mode = el.value;
        if (rule.mode === "ha" && !rule.trigger) rule.trigger = el.dataset.pmode;
      });
      root.querySelectorAll("[data-pdoor]").forEach((el) => (this._presRule(el.dataset.pdoor, d).door = el.checked));
      const values = (text) => [...new Set(String(text || "").split(",").map((v) => v.trim()).filter(Boolean))];
      root.querySelectorAll("[data-ptrig]").forEach((el) => {
        this._presRule(el.dataset.ptrig, d).trigger = pickValue(el) || el.dataset.ptrig;
      });
      root.querySelectorAll("[data-ptaway]").forEach((el) => (this._presRule(el.dataset.ptaway, d).trigger_away = values(el.value)));
      root.querySelectorAll("[data-ptinv]").forEach((el) => {
        const rule = this._presRule(el.dataset.ptinv, d);
        const isOn = rule.trigger_away.length === 1 && rule.trigger_away[0] === "on";
        if (el.checked) rule.trigger_away = ["on"];
        else if (isOn) rule.trigger_away = [];
      });
      root.querySelectorAll("[data-pthome]").forEach((el) => (this._presRule(el.dataset.pthome, d).trigger_home = values(el.value)));
      root.querySelectorAll("[data-ptattr]").forEach((el) => (this._presRule(el.dataset.ptattr, d).trigger_attr = el.value.trim() || null));
      root.querySelectorAll("[data-ptunk]").forEach((el) => (this._presRule(el.dataset.ptunk, d).trigger_unknown = el.checked));
      root.querySelectorAll("[data-pdist]").forEach((el) => {
        d.distance = d.distance || {};
        d.distance[el.dataset.pdist] = { ...(d.distance[el.dataset.pdist] || {}), manual: pickValue(el) || null };
      });
      root.querySelectorAll("[data-ptmin]").forEach((el) => {
        const n = Math.round(Number(el.value));
        this._presRule(el.dataset.ptmin, d).trigger_min = Number.isFinite(n) ? Math.max(0, Math.min(1800, n)) : 60;
      });
    }
  }

  _persons(d) {
    return [...new Set([...d.persons, ...(d.signal_persons || [])])];
  }

  _list(where) {
    const d = this._draft;
    const [kind, index] = where.split(":");
    if (kind === "net") return d.entities;
    if (kind === "per") return d.persons;
    const person = this._persons(d)[Number(index)];
    d.signals[person] = d.signals[person] || [];
    return d.signals[person];
  }


  _payload() {
    const d = this._draft;
    switch (this.kind) {
      case "restart":
        return ["restart_save", { behavior: d.behavior, continue_alarm: d.continue_alarm, profiles: d.profiles }];
      case "silence":
        return ["silence_save", { hours: Number(d.hours) }];
      case "network":
        return ["network_save", { entities: d.entities }];
      case "measure":
        return ["measure_save", { enabled: !!d.enabled, days: Number(d.days) || 30, confirm: !!d.confirm }];
      case "person":
        if (!this._person) return null;
      // eslint-disable-next-line no-fallthrough
      case "homecoming":
        return ["homecoming_save", { persons: d.persons, ssids: d.ssids, signals: d.signals, proof_window: d.proof_window, proof_accuracy: d.proof_accuracy, proof_weak: d.proof_weak, proof_weak_window: d.proof_weak_window, proof_geofence: d.proof_geofence || [], presence: d.presence || {}, conflict_minutes: Number(d.conflict_minutes) || 10, conflict_notify: !!d.conflict_notify, refresh_on_door: !!d.refresh_on_door, distance: Object.fromEntries(Object.entries(d.distance || {}).map(([p, v]) => [p, (v && v.manual) || null])) }];
      case "area":
        return ["area_save", { id: this.item, name: d.name, icon: d.icon }];
      case "page":
        return ["settings_page_save", { enabled: d.enabled }];
      case "pinrules":
        return ["pin_rules_save", d];
      case "actioncode":
        return ["action_code_save", { ...d, id: this.item }];
      case "learn":
        return ["learn_save", { minutes: Number(d.minutes) }];
      case "helper":
        return ["helper_create", { ...d, upper: d.upper === "" ? null : Number(d.upper), lower: d.lower === "" ? null : Number(d.lower), hysteresis: Number(d.hysteresis || 0) }];
      default:
        return null;
    }
  }

  get _canDelete() {
    return (this.kind === "area" && this.item && this.item !== "main") || (this.kind === "actioncode" && this.item);
  }

  async _apply(action, data) {
    this._busy = true;
    this._render();
    let result;
    try {
      result = await this.hass.callWS({ type: "hauswacht/settings/apply", revision: this.settings.revision, action, data });
    } catch (_err) {
      result = { ok: false, errors: { base: "failed" } };
    }
    this._busy = false;
    if (result.ok) {
      this.dispatchEvent(new CustomEvent("hw-saved", { bubbles: true, composed: true, detail: { revision: result.revision } }));
      return;
    }
    this._errors = result.errors || { base: "failed" };
    this._details = result.details || {};
    if (this._errors.base === "changed_elsewhere") this.dispatchEvent(new CustomEvent("hw-stale", { bubbles: true, composed: true }));
    this._render();
    window.HauswachtRevealError?.(this.shadowRoot); // Fehlermeldung ins Bild holen
  }

  _render() {
    const top = this.shadowRoot.querySelector(".sheet")?.scrollTop || 0;
    const canSave = this._payload() !== null;
    const style = `.warn { border: 1px solid var(--warning-color, #ffa600); border-radius: 8px; padding: 8px 10px; margin: 8px 0; font-size: .9rem; }
      .info { border: none; background: none; color: var(--primary-color); cursor: help; font-size: 1rem; padding: 0 2px; }
      .tip[hidden] { display: none; }
      .tip { display: block; font-size: .85rem; margin: 4px 0 6px; padding: 8px 10px; border-radius: 6px; background: var(--secondary-background-color); font-weight: normal; }
      .how { margin: 8px 0 4px; font-size: .9rem; }
      details.more { margin-top: 10px; }
      .pres { margin: 10px 0; }
      .uses { margin: 8px 0 2px; font-size: .9rem; }
      .wm { font-size: .8rem; color: var(--secondary-text-color); }
      .wibox { margin: 8px 0; padding: 8px 10px; border-radius: 8px; background: var(--secondary-background-color); font-size: .9rem; }
      table.wt { width: 100%; border-collapse: collapse; margin: 6px 0; table-layout: fixed; }
      table.wt th, table.wt td { text-align: left; padding: 3px 4px; overflow-wrap: anywhere; }
      .wih { margin: 6px 0; font-size: .9rem; }
      [data-wihouse][hidden] { display: none; }
      .ptwrap { max-width: 100%; overflow-x: auto; }
      table.pt { width: 100%; table-layout: fixed; border-collapse: collapse; margin: 6px 0; font-size: .9rem; }
      table.pt th, table.pt td { text-align: left; padding: 4px 6px; border-bottom: 1px solid var(--divider-color); overflow-wrap: anywhere; vertical-align: middle; }
      table.pt th:nth-child(2), table.pt th:nth-child(3) { width: 6.2em; }
      table.pt th:nth-child(4) { width: 5.6em; }
      table.pt th:nth-child(2), table.pt th:nth-child(3), table.pt td.c { text-align: center; }
      table.pt th { overflow-wrap: normal; hyphens: auto; }
      details.more summary { cursor: pointer; color: var(--primary-color); }
      .ways { display: grid; gap: 8px; margin: 6px 0 10px; }
      label.way { display: flex; gap: 10px; align-items: flex-start; border: 1px solid var(--divider-color); border-radius: 10px; padding: 10px 12px; cursor: pointer; margin: 0; font-weight: normal; }
      label.way.on { border-color: var(--primary-color); box-shadow: 0 0 0 1px var(--primary-color) inset; }
      label.way input { width: auto; margin: 3px 0 0; flex: none; }`;
    this.shadowRoot.innerHTML = `<style>${SHEET_STYLE + style + (window.HauswachtAdvisor?.style || "")}</style><div class="sheet">${this._form()}
      ${this.kind === "homecoming" || this.kind === "person" ? `<div class="advice" data-advice></div>` : ""}
      ${["restart", "area"].includes(this.kind) ? "" : this._err("base")}
      ${this.kind === "helper" ? ["upper", "lower", "hysteresis", "type", "target"].map((k) => this._err(k)).join("") : ""}
      ${saveBar((k) => this._t(k), { busy: this._busy, save: canSave, del: this._canDelete ? this._t(this._sure ? "delSure" : "del") : "" })}</div>`;
    this.shadowRoot.querySelector(".sheet").scrollTop = top;
    window.HauswachtDocs?.decorate(this.shadowRoot, HELP[this.kind], this._lang);
    this._wire();
    if (this.kind === "homecoming" || this.kind === "person") {
      this._showAdvice();
      this._scheduleAdvice();
      this._wiFill();
      if (this._wiDirty) this._scheduleWhatif();
      this._wiDirty = true;
    }
  }

  // --- Hinweise des Assistenten (gemeinsame Prüfung, ADR 0017) ----------------------
  // Hier geht es um Personen: wer als weg erkannt werden kann, und „Tür + Signal“.

  _scheduleAdvice() {
    clearTimeout(this._adviceTimer);
    this._adviceTimer = setTimeout(() => this._advise(), 500);
  }

  async _advise() {
    const advisor = window.HauswachtAdvisor;
    if (!advisor || !this.isConnected || !this.shadowRoot.querySelector("[data-advice]")) return;
    this._collect();
    const payload = this._payload();
    if (!payload) return;
    const seq = (this._adviceSeq = (this._adviceSeq || 0) + 1);
    const [action, data] = payload;
    const result = await advisor.check(this.hass, action, data, this._lang);
    if (seq !== this._adviceSeq) return;
    this._advice = (result.findings || []).filter((f) => PRESENCE_CODES.includes(f.code));
    this._showAdvice();
  }

  _showAdvice() {
    const advisor = window.HauswachtAdvisor;
    const box = this.shadowRoot.querySelector("[data-advice]");
    if (!advisor || !box) return;
    // Hier lässt sich nur „Tür + Signal“ ändern; Profil-Vorschläge stehen nur als Text da
    box.innerHTML = advisor.render(this._advice || [], this._lang, (fix) => fix.path === "away_proof_weak");
    box.querySelectorAll("[data-advfix]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const [i, j] = btn.dataset.advfix.split(":").map(Number);
        const finding = this._advice[i];
        const fix = finding.fixes[j];
        if (!advisor.confirm(fix, finding, this._lang)) return;
        this._collect();
        advisor.apply(this._draft, "proof_weak", fix);
        this._render();
      })
    );
  }

  _wire() {
    wirePickers(this.shadowRoot);
    const root = this.shadowRoot;
    const redraw = () => {
      this._collect();
      this._render();
    };
    this.onclick = (ev) => {
      if (ev.composedPath()[0] === this) this._close();
    };
    root.querySelector('[data-act="cancel"]').addEventListener("click", () => this._close());
    const save = root.querySelector('[data-act="save"]');
    if (save) {
      save.addEventListener("click", () => {
        this._collect();
        const [action, data] = this._payload();
        this._apply(action, data);
      });
    }
    const del = root.querySelector('[data-act="delete"]');
    if (del) {
      del.addEventListener("click", () => {
        this._collect();
        if (!this._sure) {
          this._sure = true;
          this._render();
          return;
        }
        const action = { area: "area_delete", actioncode: "action_code_delete" }[this.kind];
        this._apply(action, { id: this.item });
      });
    }
    // ⓘ antippen klappt die Erklärung auf
    root.querySelectorAll("[data-info]").forEach((btn) =>
      btn.addEventListener("click", () => {
        const tip = root.querySelector(`[data-tip="${CSS.escape(btn.dataset.info)}"]`);
        if (tip) tip.hidden = !tip.hidden;
      })
    );
    // Empfehlung übernehmen; Erklärsatz zieht mit
    root.querySelectorAll('[data-act="proof-rec"]').forEach((btn) =>
      btn.addEventListener("click", (ev) => {
        this._collect();
        this._draft[ev.currentTarget.dataset.field] = Number(ev.currentTarget.dataset.value);
        this._render();
      })
    );
    root.querySelectorAll("[data-weak]").forEach((el) => el.addEventListener("change", redraw));
    root
      .querySelectorAll("[data-pa], [data-pl], [data-plon], [data-pmode], [data-pway], [data-pdoor], [data-ptrig], [data-ptaway], [data-ptinv], [data-pthome], [data-ptattr], [data-ptunk], [data-ptmin]")
      .forEach((el) => el.addEventListener("change", redraw));
    root.querySelectorAll("[data-geo]").forEach((el) => el.addEventListener("change", () => this._scheduleAdvice?.()));
    root.querySelector('[data-f="proof_window"]')?.addEventListener("input", (ev) => {
      const how = root.querySelector("[data-how]");
      if (how) how.textContent = this._proofHow({ ...this._draft, proof_window: Number(ev.target.value) || this._draft.proof_window });
    });
    root.querySelector('[data-f="proof_accuracy"]')?.addEventListener("change", redraw);
    // Neue Person (ADR 0025): auswählen, dann gleich ihr Blatt
    root.querySelector("[data-newperson]")?.addEventListener("change", (ev) => {
      const person = pickValue(ev.currentTarget);
      if (!person) return;
      this._collect();
      if (!this._draft.persons.includes(person)) this._draft.persons.push(person);
      this._person = person;
      this._render();
    });
    // Auswahl, die andere Felder ein- oder ausblendet
    root.querySelectorAll('[data-f="behavior"], [data-f="action"], [data-b="enabled"]').forEach((el) => el.addEventListener("change", redraw));
    // „So verhält sich das:“ nach jeder Änderung neu (0.62)
    if (["pinrules", "silence", "learn", "helper", "measure"].includes(this.kind)) {
      root.querySelectorAll("[data-b], [data-f]").forEach((el) => el.addEventListener("change", redraw));
    }
  }

  _close() {
    this.dispatchEvent(new CustomEvent("hw-close", { bubbles: true, composed: true }));
  }
}

if (!customElements.get("hauswacht-system-editor")) {
  customElements.define("hauswacht-system-editor", HauswachtSystemEditor);
}
