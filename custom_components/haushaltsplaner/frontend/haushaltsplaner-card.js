/* Haushaltsplaner Card – wiederkehrende Haushaltsaufgaben */
(() => {
  if (customElements.get("haushaltsplaner-card")) return;

  const VERSION = "0.1.0";
  const UNIT = {
    days: ["Tag", "Tage", "täglich"],
    weeks: ["Woche", "Wochen", "wöchentlich"],
    months: ["Monat", "Monate", "monatlich"],
    years: ["Jahr", "Jahre", "jährlich"],
  };
  const MONTHS = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"];
  const WEEKDAYS = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];
  const QUICK_ICONS = [
    "mdi:filter-outline", "mdi:water-outline", "mdi:shower-head", "mdi:dishwasher", "mdi:washing-machine",
    "mdi:fan", "mdi:radiator", "mdi:robot-vacuum", "mdi:smoke-detector-variant", "mdi:fridge-outline",
    "mdi:coffee-maker-outline", "mdi:broom", "mdi:spray-bottle", "mdi:bed-outline", "mdi:car-wrench",
    "mdi:flower-outline", "mdi:tools", "mdi:checkbox-marked-circle-outline",
  ];
  const SNOOZE = [[1, "Morgen"], [3, "3 Tage"], [7, "1 Woche"], [14, "2 Wochen"]];

  const esc = (v) =>
    String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const parseDate = (s) => (s ? new Date(`${s}T12:00:00`) : null);
  const isoDate = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const fmtDate = (s) => {
    const d = parseDate(s);
    return d ? `${WEEKDAYS[d.getDay()]}, ${d.getDate()}. ${MONTHS[d.getMonth()]}` : "";
  };
  const fmtShort = (s) => {
    const d = parseDate(s);
    return d ? `${d.getDate()}.${d.getMonth() + 1}.${d.getFullYear()}` : "";
  };
  const initials = (name) =>
    String(name || "?").split(/\s+/).map((p) => p[0]).join("").slice(0, 2).toUpperCase();

  function intervalText(t) {
    if (t.trigger === "usage") return "nach Verbrauch";
    if (t.trigger === "sensor") return "nach Sensorwert";
    const u = UNIT[t.interval_unit] || UNIT.months;
    if (t.interval_value === 1) return u[2];
    return `alle ${t.interval_value} ${u[1]}`;
  }

  function seasonText(months) {
    if (!months || !months.length || months.length === 12) return "";
    const sorted = [...months].sort((a, b) => a - b);
    const contiguous = sorted.every((m, i) => i === 0 || m === sorted[i - 1] + 1);
    if (contiguous && sorted.length > 1) return `${MONTHS[sorted[0] - 1]} – ${MONTHS[sorted[sorted.length - 1] - 1]}`;
    return sorted.map((m) => MONTHS[m - 1]).join(", ");
  }

  function statusLine(t) {
    if (t.status === "paused") return t.detail;
    if (t.trigger !== "time") return t.detail;
    if (t.days === null || t.days === undefined) return t.detail;
    if (t.days <= 1) return t.detail;
    if (t.days <= 7) return fmtDate(t.due_date);
    return t.detail;
  }

  const STYLE = `
    :host { --hp-red: var(--error-color, #e5484d); --hp-amber: var(--warning-color, #f5a524); --hp-green: var(--success-color, #30a46c);
      --hp-accent: var(--primary-color, #3b82f6); --hp-text: var(--primary-text-color, #1c1c1c); --hp-muted: var(--secondary-text-color, #6b6b6b);
      --hp-item: color-mix(in srgb, var(--hp-text) 6%, transparent); --hp-line: color-mix(in srgb, var(--hp-text) 10%, transparent);
      --hp-input: color-mix(in srgb, var(--hp-text) 7%, var(--card-background-color, #fff)); }
    ha-card { padding: 20px; display: flex; flex-direction: column; gap: 18px; overflow: hidden; }
    button { font: inherit; color: inherit; cursor: pointer; border: 0; background: none; padding: 0; }
    .head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
    .head h2 { margin: 0; font-size: 22px; font-weight: 700; letter-spacing: -0.01em; }
    .head .sub { margin-top: 3px; font-size: 13px; color: var(--hp-muted); }
    .head .tools { display: flex; align-items: center; gap: 8px; }
    .avatar { width: 34px; height: 34px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 13px; font-weight: 600;
      background: var(--hp-item); border: 2px solid transparent; background-size: cover; background-position: center; color: var(--hp-text); }
    .avatar.on { border-color: var(--hp-accent); }
    .icon-btn { width: 40px; height: 40px; border-radius: 12px; display: flex; align-items: center; justify-content: center; background: var(--hp-item); color: var(--hp-muted); flex: none; }
    .icon-btn.primary { width: 44px; height: 44px; border-radius: 14px; background: var(--hp-accent); color: var(--text-primary-color, #fff); }
    .icon-btn.done { width: 44px; height: 44px; border-radius: 14px; color: var(--hp-text); background: color-mix(in srgb, var(--hp-text) 10%, transparent); }
    .icon-btn.done:hover { background: var(--hp-green); color: #fff; }
    .icon-btn ha-icon { --mdc-icon-size: 20px; }
    .chips { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
    .chip { border-radius: 16px; padding: 12px; text-align: left; }
    .chip b { display: block; font-size: 24px; font-weight: 700; line-height: 1.1; }
    .chip span { font-size: 12px; color: var(--hp-muted); }
    .chip.red { background: color-mix(in srgb, var(--hp-red) 13%, transparent); } .chip.red b { color: var(--hp-red); }
    .chip.amber { background: color-mix(in srgb, var(--hp-amber) 14%, transparent); } .chip.amber b { color: var(--hp-amber); }
    .chip.green { background: color-mix(in srgb, var(--hp-green) 13%, transparent); } .chip.green b { color: var(--hp-green); }
    .section { display: flex; flex-direction: column; gap: 8px; }
    .label { font-size: 12px; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase; color: var(--hp-muted); }
    .item { display: flex; align-items: center; gap: 12px; padding: 12px; border-radius: 18px; background: var(--hp-item); }
    .item .body { flex: 1; min-width: 0; text-align: left; }
    .ring { position: relative; width: 48px; height: 48px; flex: none; }
    .ring svg { position: absolute; inset: 0; transform: rotate(-90deg); }
    .ring .ic { position: absolute; inset: 7px; border-radius: 50%; display: flex; align-items: center; justify-content: center; }
    .ring ha-icon { --mdc-icon-size: 19px; }
    .name { font-size: 15px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .meta { font-size: 12px; color: var(--hp-muted); margin-top: 3px; display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
    .badge { font-size: 10px; font-weight: 600; border-radius: 6px; padding: 2px 6px; background: color-mix(in srgb, var(--hp-accent) 16%, transparent); color: var(--hp-accent); }
    .badge.prio { background: color-mix(in srgb, var(--hp-red) 15%, transparent); color: var(--hp-red); }
    .badge.season { background: color-mix(in srgb, var(--hp-green) 15%, transparent); color: var(--hp-green); }
    .state { font-size: 12px; font-weight: 600; margin-top: 4px; }
    .c-overdue { color: var(--hp-red); } .c-due, .c-soon { color: var(--hp-amber); } .c-ok { color: var(--hp-green); } .c-paused { color: var(--hp-muted); }
    .snooze { display: flex; gap: 6px; flex-wrap: wrap; padding: 0 4px 4px 64px; }
    .pill { border-radius: 999px; padding: 7px 12px; font-size: 13px; background: var(--hp-item); border: 1px solid var(--hp-line); }
    .pill.on { border-color: var(--hp-accent); background: color-mix(in srgb, var(--hp-accent) 15%, transparent); color: var(--hp-accent); font-weight: 600; }
    .upcoming { background: var(--hp-item); border-radius: 18px; padding: 6px 14px; }
    .row { display: flex; justify-content: space-between; gap: 12px; font-size: 14px; padding: 9px 0; width: 100%; text-align: left; }
    .row + .row { border-top: 1px solid var(--hp-line); }
    .row span:last-child { color: var(--hp-muted); white-space: nowrap; }
    .more { font-size: 13px; font-weight: 600; color: var(--hp-accent); padding: 8px 0 6px; }
    .foot { display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--hp-muted); }
    .foot ha-icon { --mdc-icon-size: 16px; }
    .empty { text-align: center; padding: 18px 8px; color: var(--hp-muted); font-size: 14px; }
    .empty ha-icon { --mdc-icon-size: 40px; color: var(--hp-green); display: block; margin: 0 auto 8px; }
    .toast { position: fixed; left: 50%; bottom: 24px; transform: translateX(-50%); z-index: 10; background: var(--hp-text); color: var(--card-background-color, #fff);
      border-radius: 14px; padding: 10px 10px 10px 16px; display: flex; align-items: center; gap: 12px; font-size: 14px; box-shadow: 0 8px 24px rgba(0,0,0,.25); }
    .toast button { font-weight: 700; color: var(--hp-accent); padding: 8px 10px; }
    /* Dialog */
    .overlay { position: fixed; inset: 0; z-index: 9; background: rgba(0,0,0,.45); display: flex; align-items: center; justify-content: center; padding: 16px; }
    .dialog { background: var(--card-background-color, #fff); color: var(--hp-text); border-radius: 28px; width: 100%; max-width: 480px; max-height: calc(100vh - 32px);
      overflow: auto; padding: 20px; box-sizing: border-box; display: flex; flex-direction: column; gap: 16px; }
    @media (max-width: 600px) { .overlay { align-items: flex-end; padding: 0; } .dialog { border-radius: 28px 28px 0 0; max-height: 92vh; } }
    .dialog h3 { margin: 0; font-size: 20px; }
    .field { display: flex; flex-direction: column; gap: 6px; font-size: 12px; font-weight: 600; color: var(--hp-muted); }
    .field input, .field select, .field textarea { font: inherit; font-size: 15px; font-weight: 400; color: var(--hp-text); background: var(--hp-input);
      border: 1px solid var(--hp-line); border-radius: 12px; padding: 0 12px; height: 44px; box-sizing: border-box; min-width: 0; width: 100%; }
    .field textarea { height: auto; padding: 10px 12px; resize: vertical; }
    .grid2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
    .inline { display: flex; gap: 6px; }
    .seg { display: grid; gap: 4px; background: var(--hp-item); border-radius: 14px; padding: 4px; }
    .seg button { height: 38px; border-radius: 10px; font-size: 13px; color: var(--hp-muted); }
    .seg button.on { background: var(--card-background-color, #fff); color: var(--hp-text); font-weight: 600; box-shadow: 0 1px 3px rgba(0,0,0,.15); }
    .wrap { display: flex; flex-wrap: wrap; gap: 6px; }
    .months { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 4px; }
    .months .pill { padding: 7px 0; text-align: center; }
    .icons { display: grid; grid-template-columns: repeat(9, minmax(0, 1fr)); gap: 4px; }
    .icons button { height: 36px; border-radius: 10px; display: flex; align-items: center; justify-content: center; color: var(--hp-muted); }
    .icons button.on { background: color-mix(in srgb, var(--hp-accent) 15%, transparent); color: var(--hp-accent); }
    .toggles { background: var(--hp-item); border-radius: 16px; padding: 2px 14px; }
    .toggles label { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 46px; font-size: 14px; }
    .toggles label + label { border-top: 1px solid var(--hp-line); }
    .toggles input { width: 20px; height: 20px; accent-color: var(--hp-accent); }
    .actions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
    .btn { height: 48px; border-radius: 14px; font-size: 15px; font-weight: 600; background: var(--hp-item); }
    .btn.primary { background: var(--hp-accent); color: var(--text-primary-color, #fff); }
    .btn.danger { color: var(--hp-red); background: color-mix(in srgb, var(--hp-red) 10%, transparent); }
    .error { color: var(--hp-red); font-size: 13px; }
    .hist { font-size: 13px; color: var(--hp-muted); display: flex; flex-direction: column; gap: 4px; }
    details summary { cursor: pointer; font-size: 13px; font-weight: 600; color: var(--hp-accent); padding: 4px 0; }
    .tpl-cat { font-size: 11px; color: var(--hp-muted); margin: 6px 0 4px; }
  `;

  class HaushaltsplanerCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this._data = null;
      this._meta = null;
      this._personFilter = null;
      this._snoozeOpen = null;
      this._dialog = null;
      this._toast = null;
      this._showAll = false;
      this.shadowRoot.addEventListener("click", (e) => this._onClick(e));
      this.shadowRoot.addEventListener("input", (e) => this._onInput(e));
      this.shadowRoot.addEventListener("change", (e) => this._onInput(e));
    }

    static getStubConfig() {
      return { title: "Haushalt" };
    }

    static getConfigForm() {
      return {
        schema: [
          { name: "title", selector: { text: {} } },
          { name: "person", selector: { entity: { filter: { domain: "person" } } } },
          { name: "upcoming", selector: { number: { min: 0, max: 30, mode: "box" } } },
          { name: "show_people", selector: { boolean: {} } },
        ],
        computeLabel: (s) => ({ title: "Titel", person: "Nur Aufgaben dieser Person", upcoming: "Anzahl 'Demnächst'", show_people: "Personen-Filter anzeigen" }[s.name]),
      };
    }

    setConfig(config) {
      this._config = { title: "Haushalt", upcoming: 4, show_people: true, ...config };
      this._render();
    }

    getCardSize() {
      return 8;
    }

    getGridOptions() {
      return { columns: 12, min_columns: 6, rows: "auto" };
    }

    set hass(hass) {
      const first = !this._hass;
      this._hass = hass;
      if (first) this._connect();
    }

    async _connect() {
      try {
        this._unsub = await this._hass.connection.subscribeMessage(
          (msg) => { this._data = msg; this._render(); },
          { type: "haushaltsplaner/subscribe" }
        );
        this._meta = await this._hass.callWS({ type: "haushaltsplaner/meta" });
        this._render();
      } catch (err) {
        this._error = err.message || String(err);
        this._render();
      }
    }

    disconnectedCallback() {
      if (this._unsub) { this._unsub(); this._unsub = null; this._hass = null; }
    }

    _ws(type, extra = {}) {
      return this._hass.callWS({ type: `haushaltsplaner/${type}`, ...extra });
    }

    // ------------------------------------------------------------------ Darstellung

    _visibleTasks() {
      const person = this._config.person || this._personFilter;
      return (this._data?.tasks || []).filter((t) => !person || !t.assignees.length || t.assignees.includes(person));
    }

    _render() {
      if (!this._config) return;
      const root = this.shadowRoot;
      let card = root.querySelector("ha-card");
      if (!card) {
        root.innerHTML = `<style>${STYLE}</style><ha-card></ha-card><div id="dlg"></div><div id="toast"></div>`;
        card = root.querySelector("ha-card");
      }
      card.innerHTML = this._cardHtml();
      root.getElementById("toast").innerHTML = this._toast
        ? `<div class="toast" role="status"><span>${esc(this._toast.text)}</span>${this._toast.id ? `<button data-action="undo" data-id="${esc(this._toast.id)}">Rückgängig</button>` : ""}</div>`
        : "";
    }

    _cardHtml() {
      if (this._error) return `<div class="empty">Haushaltsplaner nicht erreichbar: ${esc(this._error)}</div>`;
      if (!this._data) return `<div class="empty">Lade Aufgaben …</div>`;
      const tasks = this._visibleTasks();
      const overdue = tasks.filter((t) => t.status === "overdue").sort((a, b) => (a.days ?? 0) - (b.days ?? 0));
      const week = tasks
        .filter((t) => t.status === "due" || t.status === "soon" || (t.status === "ok" && t.days !== null && t.days <= 7))
        .sort((a, b) => (a.days ?? 99) - (b.days ?? 99));
      const shown = new Set([...overdue, ...week].map((t) => t.id));
      const rest = tasks.filter((t) => !shown.has(t.id) && t.status !== "paused")
        .sort((a, b) => (a.days ?? 9999) - (b.days ?? 9999));
      const paused = tasks.filter((t) => t.status === "paused");
      const today = parseDate(this._data.today) || new Date();
      const limit = this._showAll ? 999 : Number(this._config.upcoming ?? 4);

      const people = (this._meta?.persons || []);
      const peopleHtml = this._config.show_people && !this._config.person && people.length > 1
        ? people.map((p) => `<button class="avatar ${this._personFilter === p.id ? "on" : ""}" data-action="person" data-id="${esc(p.id)}"
            aria-label="Filter: ${esc(p.name)}" title="${esc(p.name)}" ${p.picture ? `style="background-image:url('${esc(p.picture)}');color:transparent"` : ""}>${esc(initials(p.name))}</button>`).join("")
        : "";

      let html = `
        <div class="head">
          <div><h2>${esc(this._config.title)}</h2>
            <div class="sub">${WEEKDAYS[today.getDay()]}, ${today.getDate()}. ${MONTHS[today.getMonth()]}${this._data.vacation ? " · Urlaubsmodus" : ""}</div></div>
          <div class="tools">${peopleHtml}
            <button class="icon-btn primary" data-action="new" aria-label="Aufgabe hinzufügen"><ha-icon icon="mdi:plus"></ha-icon></button>
          </div>
        </div>
        <div class="chips">
          <div class="chip red"><b>${overdue.length}</b><span>Überfällig</span></div>
          <div class="chip amber"><b>${week.length}</b><span>Diese Woche</span></div>
          <div class="chip green"><b>${rest.length}</b><span>Im Plan</span></div>
        </div>`;

      if (!tasks.length) {
        html += `<div class="empty"><ha-icon icon="mdi:broom"></ha-icon>Noch keine Aufgaben.<br>Tippe auf <b>+</b> und starte mit einer Vorlage.</div>`;
        return html;
      }
      if (overdue.length) html += `<div class="section"><div class="label">Überfällig</div>${overdue.map((t) => this._itemHtml(t)).join("")}</div>`;
      if (week.length) html += `<div class="section"><div class="label">Diese Woche</div>${week.map((t) => this._itemHtml(t)).join("")}</div>`;
      if (!overdue.length && !week.length)
        html += `<div class="empty"><ha-icon icon="mdi:check-circle-outline"></ha-icon>Alles erledigt – diese Woche steht nichts an.</div>`;

      const list = [...rest, ...(this._showAll ? paused : [])];
      if (list.length && limit > 0) {
        html += `<div class="upcoming"><div class="label" style="padding:8px 0 4px">Demnächst</div>
          ${list.slice(0, limit).map((t) => `<button class="row" data-action="edit" data-id="${t.id}">
            <span>${esc(t.name)}</span><span>${esc(t.status === "paused" ? "pausiert" : t.detail)}</span></button>`).join("")}
          ${list.length > limit || (!this._showAll && paused.length)
            ? `<button class="more" data-action="all">Alle ${tasks.length} Aufgaben anzeigen</button>`
            : this._showAll ? `<button class="more" data-action="all">Weniger anzeigen</button>` : ""}
        </div>`;
      }
      const notes = [];
      notes.push(this._data.vacation ? "Erinnerungen pausiert (Urlaubsmodus)" : "Erinnerungen aktiv");
      html += `<div class="foot"><ha-icon icon="${this._data.vacation ? "mdi:palm-tree" : "mdi:bell-ring-outline"}"></ha-icon>
        <span>${esc(notes.join(" · "))}</span>
        <button class="pill" style="margin-left:auto;padding:5px 10px;font-size:12px" data-action="vacation">${this._data.vacation ? "Urlaub beenden" : "Urlaubsmodus"}</button></div>`;
      return html;
    }

    _itemHtml(t) {
      const color = { overdue: "var(--hp-red)", due: "var(--hp-amber)", soon: "var(--hp-amber)", ok: "var(--hp-green)", paused: "var(--hp-muted)" }[t.status];
      const C = 132;
      const progress = t.progress ?? (t.status === "ok" ? 0 : 1);
      const off = Math.round(C * (1 - Math.max(0, Math.min(1, progress))));
      const badges = [];
      if (t.priority === "high") badges.push(`<span class="badge prio">Wichtig</span>`);
      if (t.nfc_tag) badges.push(`<span class="badge">NFC</span>`);
      if (t.trigger === "sensor") badges.push(`<span class="badge">Sensor</span>`);
      if (t.trigger === "usage") badges.push(`<span class="badge">Verbrauch</span>`);
      const season = seasonText(t.season_months);
      if (season) badges.push(`<span class="badge season">${esc(season)}</span>`);
      if (t.assignee_name && (this._meta?.persons?.length || 0) > 1) badges.push(`<span class="badge">${esc(t.assignee_name)}</span>`);
      const where = [t.area_name, intervalText(t)].filter(Boolean).join(" · ");
      const snoozeOpen = this._snoozeOpen === t.id;
      return `
        <div class="item">
          <div class="ring" aria-hidden="true">
            <svg width="48" height="48" viewBox="0 0 48 48"><circle cx="24" cy="24" r="21" fill="none" stroke="var(--hp-line)" stroke-width="3"/>
              <circle cx="24" cy="24" r="21" fill="none" stroke="${color}" stroke-width="3" stroke-linecap="round" stroke-dasharray="${C}" stroke-dashoffset="${off}"/></svg>
            <div class="ic" style="background:color-mix(in srgb, ${color} 15%, transparent);color:${color}"><ha-icon icon="${esc(t.icon)}"></ha-icon></div>
          </div>
          <button class="body" data-action="edit" data-id="${t.id}" aria-label="${esc(t.name)} bearbeiten">
            <div class="name">${esc(t.name)}</div>
            <div class="meta">${esc(where)} ${badges.join("")}</div>
            <div class="state c-${t.status}">${esc(statusLine(t))}</div>
          </button>
          <button class="icon-btn" data-action="snooze-menu" data-id="${t.id}" aria-label="Verschieben" aria-expanded="${snoozeOpen}"><ha-icon icon="mdi:clock-outline"></ha-icon></button>
          <button class="icon-btn done" data-action="complete" data-id="${t.id}" aria-label="${esc(t.name)} als erledigt markieren"><ha-icon icon="mdi:check"></ha-icon></button>
        </div>
        ${snoozeOpen ? `<div class="snooze">${SNOOZE.map(([d, l]) => `<button class="pill" data-action="snooze" data-id="${t.id}" data-days="${d}">${l}</button>`).join("")}</div>` : ""}`;
    }

    // ------------------------------------------------------------------ Aktionen

    async _onClick(e) {
      const el = e.target.closest("[data-action]");
      if (!el) {
        if (e.target.classList?.contains("overlay")) this._closeDialog();
        return;
      }
      const { action, id } = el.dataset;
      try {
        switch (action) {
          case "complete": {
            const task = this._data.tasks.find((t) => t.id === id);
            await this._ws("complete", { task_id: id });
            this._showToast(`„${task?.name}“ erledigt`, id);
            break;
          }
          case "undo":
            await this._ws("undo", { task_id: id });
            this._toast = null;
            this._render();
            break;
          case "snooze-menu":
            this._snoozeOpen = this._snoozeOpen === id ? null : id;
            this._render();
            break;
          case "snooze":
            await this._ws("snooze", { task_id: id, days: Number(el.dataset.days) });
            this._snoozeOpen = null;
            break;
          case "person":
            this._personFilter = this._personFilter === id ? null : id;
            this._render();
            break;
          case "all":
            this._showAll = !this._showAll;
            this._render();
            break;
          case "vacation":
            await this._ws("vacation", { value: !this._data.vacation });
            break;
          case "new":
            this._openDialog(null);
            break;
          case "edit":
            this._openDialog(this._data.tasks.find((t) => t.id === id));
            break;
          default:
            this._onDialogClick(el, action);
        }
      } catch (err) {
        if (this._dialog) { this._dialog.error = err.message || String(err); this._renderDialog(); }
        else this._showToast(`Fehler: ${err.message || err}`);
      }
    }

    _showToast(text, id = null) {
      clearTimeout(this._toastTimer);
      this._toast = { text, id };
      this._render();
      this._toastTimer = setTimeout(() => { this._toast = null; this._render(); }, 6000);
    }

    // ------------------------------------------------------------------ Dialog

    _openDialog(task) {
      const today = this._data?.today || isoDate(new Date());
      const form = task
        ? JSON.parse(JSON.stringify(task))
        : {
            name: "", icon: "mdi:checkbox-marked-circle-outline", area_id: null, trigger: "time", interval_value: 1,
            interval_unit: "months", mode: "after_completion", next_due: today, lead_days: 3, usage_entity: "", usage_amount: "",
            sensor_entity: "", sensor_operator: "below", sensor_threshold: "", season_months: [],
            assignees: this._config.person ? [this._config.person] : [], rotate: false, priority: "normal",
            notes: "", notify: true, briefing: true, nfc_tag: "", shopping_item: "",
          };
      this._dialog = { form, isNew: !task, error: null, confirmDelete: false };
      if (!this._tags) {
        this._tags = [];
        this._hass.callWS({ type: "tag/list" }).then((t) => { this._tags = t || []; if (this._dialog) this._renderDialog(); }).catch(() => {});
      }
      this._renderDialog();
    }

    _closeDialog() {
      this._dialog = null;
      this.shadowRoot.getElementById("dlg").innerHTML = "";
    }

    _onInput(e) {
      const el = e.target;
      if (!this._dialog || !el.dataset?.field) return;
      const f = el.dataset.field;
      this._dialog.form[f] = el.type === "checkbox" ? el.checked : el.value;
      if (f === "icon") {
        const prev = this.shadowRoot.getElementById("icon-preview");
        if (prev) prev.setAttribute("icon", el.value);
      }
    }

    _onDialogClick(el, action) {
      const d = this._dialog;
      if (!d) return;
      const f = d.form;
      switch (action) {
        case "close": this._closeDialog(); return;
        case "set": {
          const { field, value } = el.dataset;
          f[field] = /^\d+$/.test(value) ? Number(value) : value;
          break;
        }
        case "template": {
          const tpl = this._meta.templates[Number(el.dataset.index)];
          Object.assign(f, {
            name: tpl.name, icon: tpl.icon, interval_value: tpl.interval_value, interval_unit: tpl.interval_unit,
            mode: tpl.mode || "after_completion", season_months: tpl.season_months || [], notes: tpl.notes || "",
            shopping_item: tpl.shopping_item || "", trigger: "time",
          });
          break;
        }
        case "month": {
          const m = Number(el.dataset.value);
          f.season_months = f.season_months.includes(m) ? f.season_months.filter((x) => x !== m) : [...f.season_months, m];
          break;
        }
        case "assignee": {
          const p = el.dataset.value;
          f.assignees = f.assignees.includes(p) ? f.assignees.filter((x) => x !== p) : [...f.assignees, p];
          break;
        }
        case "save": this._save(); return;
        case "delete":
          if (!d.confirmDelete) { d.confirmDelete = true; break; }
          this._ws("delete", { task_id: f.id }).then(() => this._closeDialog()).catch((err) => { d.error = err.message; this._renderDialog(); });
          return;
        case "complete-dialog":
          this._ws("complete", { task_id: f.id }).then(() => { this._closeDialog(); this._showToast(`„${f.name}“ erledigt`, f.id); });
          return;
        default: return;
      }
      this._renderDialog();
    }

    async _save() {
      const d = this._dialog;
      const f = { ...d.form };
      const payload = {};
      const keys = ["id", "name", "icon", "area_id", "trigger", "interval_value", "interval_unit", "mode", "next_due", "lead_days",
        "usage_entity", "usage_amount", "sensor_entity", "sensor_operator", "sensor_threshold", "season_months", "assignees",
        "rotate", "priority", "notes", "notify", "briefing", "nfc_tag", "shopping_item"];
      for (const k of keys) if (f[k] !== undefined) payload[k] = f[k];
      if (d.isNew) delete payload.id;
      payload.interval_value = Number(payload.interval_value) || 1;
      payload.lead_days = Number(payload.lead_days) || 0;
      for (const k of ["usage_amount", "sensor_threshold"]) payload[k] = payload[k] === "" || payload[k] === null ? null : Number(String(payload[k]).replace(",", "."));
      for (const k of ["area_id", "usage_entity", "sensor_entity", "nfc_tag", "shopping_item"]) if (!payload[k]) payload[k] = null;
      if (payload.usage_amount === null && payload.trigger === "usage") { d.error = "Bitte eine Menge angeben."; this._renderDialog(); return; }
      try {
        await this._ws("save", { task: payload });
        this._closeDialog();
      } catch (err) {
        d.error = err.message || String(err);
        this._renderDialog();
      }
    }

    _renderDialog() {
      const host = this.shadowRoot.getElementById("dlg");
      const d = this._dialog;
      if (!d || !host) return;
      const f = d.form;
      const meta = this._meta || { areas: [], persons: [], templates: [] };
      const scrollTop = host.querySelector(".dialog")?.scrollTop || 0;
      const seg = (field, options) => `<div class="seg" style="grid-template-columns:repeat(${options.length}, minmax(0, 1fr))">
        ${options.map(([v, l]) => `<button type="button" class="${String(f[field]) === String(v) ? "on" : ""}" aria-pressed="${String(f[field]) === String(v)}"
          data-action="set" data-field="${field}" data-value="${v}">${l}</button>`).join("")}</div>`;
      const entityOptions = Object.keys(this._hass.states)
        .filter((e) => /^(sensor|number|input_number|counter)\./.test(e)).sort()
        .map((e) => `<option value="${esc(e)}">${esc(this._hass.states[e].attributes.friendly_name || e)}</option>`).join("");

      let templates = "";
      if (d.isNew && meta.templates.length) {
        let cat = "";
        templates = `<details ${f.name ? "" : "open"}><summary>Aus Vorlage übernehmen (${meta.templates.length})</summary>`;
        meta.templates.forEach((t, i) => {
          if (t.category !== cat) { if (cat) templates += `</div>`; cat = t.category; templates += `<div class="tpl-cat">${esc(cat)}</div><div class="wrap">`; }
          templates += `<button type="button" class="pill ${f.name === t.name ? "on" : ""}" data-action="template" data-index="${i}">${esc(t.name)}</button>`;
        });
        templates += `</div></details>`;
      }

      const triggerFields = {
        time: `
          <div class="grid2">
            <label class="field">Intervall<div class="inline">
              <input type="number" min="1" inputmode="numeric" style="width:64px;flex:none" data-field="interval_value" value="${esc(f.interval_value)}" aria-label="Anzahl">
              <select data-field="interval_unit" aria-label="Einheit">${Object.entries(UNIT).map(([k, u]) => `<option value="${k}" ${f.interval_unit === k ? "selected" : ""}>${u[1]}</option>`).join("")}</select>
            </div></label>
            <label class="field">Nächste Fälligkeit<input type="date" data-field="next_due" value="${esc(f.next_due || "")}"></label>
          </div>
          <div class="field">Nächster Termin berechnet sich${seg("mode", [["after_completion", "ab Erledigung"], ["fixed", "fester Rhythmus"]])}</div>
          <label class="field">Vorwarnung (Tage vorher)<input type="number" min="0" inputmode="numeric" data-field="lead_days" value="${esc(f.lead_days)}"></label>`,
        usage: `
          <label class="field">Zähler-Sensor (z. B. Wasserzähler)<input list="hp-entities" data-field="usage_entity" value="${esc(f.usage_entity || "")}" placeholder="sensor.wasserzaehler"></label>
          <label class="field">Fällig nach Verbrauch von (in Einheit des Sensors)<input type="number" step="any" data-field="usage_amount" value="${esc(f.usage_amount ?? "")}" placeholder="z. B. 10"></label>`,
        sensor: `
          <label class="field">Sensor<input list="hp-entities" data-field="sensor_entity" value="${esc(f.sensor_entity || "")}" placeholder="sensor.s8_verbleibende_sensorzeit"></label>
          <div class="grid2">
            <label class="field">Fällig wenn Wert<select data-field="sensor_operator"><option value="below" ${f.sensor_operator === "below" ? "selected" : ""}>kleiner/gleich</option><option value="above" ${f.sensor_operator === "above" ? "selected" : ""}>größer/gleich</option></select></label>
            <label class="field">Schwelle<input type="number" step="any" data-field="sensor_threshold" value="${esc(f.sensor_threshold ?? "")}"></label>
          </div>`,
      }[f.trigger];

      const persons = meta.persons.length
        ? `<div class="field">Zuständig<div class="wrap">${meta.persons.map((p) => `<button type="button" class="pill ${f.assignees.includes(p.id) ? "on" : ""}" aria-pressed="${f.assignees.includes(p.id)}" data-action="assignee" data-value="${esc(p.id)}">${esc(p.name)}</button>`).join("")}</div>
           ${f.assignees.length > 1 ? `<label style="display:flex;gap:8px;align-items:center;font-weight:400;font-size:14px;color:var(--hp-text)"><input type="checkbox" data-field="rotate" ${f.rotate ? "checked" : ""}> Abwechselnd zuständig</label>` : ""}</div>`
        : "";

      const history = !d.isNew && f.history?.length
        ? `<details><summary>Verlauf (${f.history.length})</summary><div class="hist">${f.history.map((h) => `<span>${fmtShort(h.date)}${h.by_name ? ` · ${esc(h.by_name)}` : ""}</span>`).join("")}</div></details>`
        : "";

      host.innerHTML = `
        <div class="overlay">
          <div class="dialog" role="dialog" aria-modal="true" aria-label="${d.isNew ? "Neue Aufgabe" : "Aufgabe bearbeiten"}">
            <div style="display:flex;align-items:center;justify-content:space-between">
              <h3>${d.isNew ? "Neue Aufgabe" : "Aufgabe bearbeiten"}</h3>
              <button class="icon-btn" data-action="close" aria-label="Schließen"><ha-icon icon="mdi:close"></ha-icon></button>
            </div>
            ${templates}
            <div style="display:flex;gap:10px;align-items:flex-end">
              <div style="width:52px;height:44px;flex:none;border-radius:14px;display:flex;align-items:center;justify-content:center;background:color-mix(in srgb, var(--hp-accent) 15%, transparent);color:var(--hp-accent)"><ha-icon id="icon-preview" icon="${esc(f.icon)}"></ha-icon></div>
              <label class="field" style="flex:1">Name<input data-field="name" value="${esc(f.name)}" placeholder="z. B. Rückspülfilter spülen"></label>
            </div>
            <details><summary>Icon wählen</summary>
              <div class="icons">${QUICK_ICONS.map((i) => `<button type="button" class="${f.icon === i ? "on" : ""}" data-action="set" data-field="icon" data-value="${i}" aria-label="${i}"><ha-icon icon="${i}"></ha-icon></button>`).join("")}</div>
              <label class="field" style="margin-top:8px">Eigenes MDI-Icon<input data-field="icon" value="${esc(f.icon)}" placeholder="mdi:…"></label>
            </details>
            <label class="field">Raum<select data-field="area_id"><option value="">Kein Raum</option>${meta.areas.map((a) => `<option value="${esc(a.id)}" ${f.area_id === a.id ? "selected" : ""}>${esc(a.name)}</option>`).join("")}</select></label>
            <div class="field">Auslöser${seg("trigger", [["time", "Zeit"], ["usage", "Verbrauch"], ["sensor", "Sensorwert"]])}</div>
            ${triggerFields}
            <div class="field">Nur in diesen Monaten aktiv (leer = ganzjährig)<div class="months">${MONTHS.map((m, i) => `<button type="button" class="pill ${f.season_months.includes(i + 1) ? "on" : ""}" aria-pressed="${f.season_months.includes(i + 1)}" data-action="month" data-value="${i + 1}">${m}</button>`).join("")}</div></div>
            ${persons}
            <div class="field">Priorität${seg("priority", [["low", "Niedrig"], ["normal", "Normal"], ["high", "Wichtig"]])}</div>
            <div class="toggles">
              <label>Push-Erinnerung mit Aktionen<input type="checkbox" data-field="notify" ${f.notify ? "checked" : ""}></label>
              <label>Im Briefing ansagen<input type="checkbox" data-field="briefing" ${f.briefing ? "checked" : ""}></label>
            </div>
            <div class="grid2">
              <label class="field">NFC-Tag zum Abhaken<input list="hp-tags" data-field="nfc_tag" value="${esc(f.nfc_tag || "")}" placeholder="Tag-ID"></label>
              <label class="field">Material → Einkaufsliste<input data-field="shopping_item" value="${esc(f.shopping_item || "")}" placeholder="z. B. Entkalker"></label>
            </div>
            <label class="field">Anleitung / Notiz<textarea rows="3" data-field="notes">${esc(f.notes || "")}</textarea></label>
            ${history}
            ${d.error ? `<div class="error" role="alert">${esc(d.error)}</div>` : ""}
            ${!d.isNew ? `<div class="actions"><button type="button" class="btn danger" data-action="delete">${d.confirmDelete ? "Wirklich löschen?" : "Löschen"}</button>
              <button type="button" class="btn" data-action="complete-dialog">Jetzt erledigt</button></div>` : ""}
            <div class="actions"><button type="button" class="btn" data-action="close">Abbrechen</button><button type="button" class="btn primary" data-action="save">Speichern</button></div>
            <datalist id="hp-entities">${entityOptions}</datalist>
            <datalist id="hp-tags">${(this._tags || []).map((t) => `<option value="${esc(t.id)}">${esc(t.name || t.id)}</option>`).join("")}</datalist>
          </div>
        </div>`;
      const dlg = host.querySelector(".dialog");
      if (dlg) dlg.scrollTop = scrollTop;
    }
  }

  customElements.define("haushaltsplaner-card", HaushaltsplanerCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "haushaltsplaner-card",
    name: "Haushaltsplaner",
    description: "Wiederkehrende Haushaltsaufgaben mit Fälligkeiten, Erinnerungen und Vorlagen.",
    preview: true,
  });
  console.info(`%c HAUSHALTSPLANER %c ${VERSION} `, "background:#3b82f6;color:#fff;border-radius:4px 0 0 4px", "background:#1c1c1c;color:#fff;border-radius:0 4px 4px 0");
})();
