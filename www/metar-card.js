/* Airport METAR dashboard card – type: custom:metar-card (v1.2.0) */
(() => {
  const COLORS = { VFR: "#2e7d32", MVFR: "#1565c0", IFR: "#c62828", LIFR: "#ad1457" };
  const LABELS = {
    VFR: "Visual flight rules", MVFR: "Marginal VFR",
    IFR: "Instrument flight rules", LIFR: "Low IFR",
  };
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const num = (v) => (v === null || v === undefined || v === "" || isNaN(Number(v)) ? null : Number(v));

  function age(iso, staleMin = 75) {
    if (!iso) return { text: "—", stale: false };
    const min = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
    const text = min < 1 ? "just now" : min < 60 ? `${min} min ago` : `${Math.floor(min / 60)} h ${min % 60} min ago`;
    return { text, stale: min > staleMin };
  }

  class MetarCard extends HTMLElement {
    setConfig(config) {
      if (!config || !config.entity) {
        throw new Error("Set 'entity' to a METAR flight category sensor, e.g. sensor.eham_metar_flight_category");
      }
      this._config = { show_raw: true, show_clouds: true, ...config };
      this._lastState = undefined;
      if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    }

    set hass(hass) {
      this._hass = hass;
      const st = hass.states[this._config.entity];
      if (st === this._lastState) return;
      this._lastState = st;
      this._render(st);
    }

    getCardSize() { return 5; }

    static getStubConfig(hass) {
      const id = Object.keys(hass.states).find(
        (e) => e.startsWith("sensor.") && hass.states[e].attributes.metar_card_source);
      return { entity: id || "sensor.eham_metar_flight_category" };
    }

    _render(st) {
      const root = this.shadowRoot;
      if (!st) {
        root.innerHTML = `<ha-card><div style="padding:16px">Entity not found: ${esc(this._config.entity)}</div></ha-card>`;
        return;
      }
      const a = st.attributes;
      const cat = COLORS[st.state] ? st.state : null;
      const color = cat ? COLORS[cat] : "var(--disabled-text-color, #888)";
      const icao = a.icao || "";
      const title = this._config.name || a.airport_name || icao;
      const url = `https://aviationweather.gov/data/metar/?ids=${encodeURIComponent(icao)}`;

      const wdir = num(a.wind_direction);
      const wspd = num(a.wind_speed);
      const wgst = num(a.wind_gust);
      let wind = "—";
      if (wspd === 0) wind = "Calm";
      else if (wspd !== null) {
        wind = `${wdir !== null ? String(Math.round(wdir)).padStart(3, "0") + "°" : "VRB"} ${wspd} kt${wgst ? ` G${wgst}` : ""}`;
      }
      const arrow = wdir !== null && wspd ? `<svg class="arrow" viewBox="0 0 24 24" style="transform:rotate(${wdir + 180}deg)"><path d="M12 2l6 10h-4v10h-4V12H6z"/></svg>` : "";

      const t = num(a.temperature), d = num(a.dew_point);
      const temp = t === null ? "—" : `${t}° / ${d ?? "—"}°`;
      const spread = t !== null && d !== null ? `spread ${(t - d).toFixed(0)}°` : "";

      const vsm = num(a.visibility_sm);
      let vis = "—", visSub = "";
      if (vsm !== null) {
        const plus = String(a.visibility_raw ?? "").includes("+");
        const km = vsm * 1.609;
        vis = plus || km >= 10 ? "≥10 km" : `${km < 5 ? km.toFixed(1) : km.toFixed(0)} km`;
        visSub = `${a.visibility_raw ?? vsm} SM`;
      }
      const qnh = num(a.qnh_hpa);
      const ceil = num(a.ceiling_ft);

      const clouds = Array.isArray(a.clouds) && a.clouds.length
        ? a.clouds.map((c) => `<span class="chip">${esc(c.cover)}${c.base != null ? " " + esc(c.base) + " ft" : ""}</span>`).join("")
        : `<span class="chip">No significant clouds</span>`;

      const interval = num(a.update_interval_min);
      const ago = age(a.observation_time, Math.max(75, (interval || 15) + 60));
      const changed = a.previous_category && a.category_changed_at
        ? `<div class="changed">Changed from <b style="color:${COLORS[a.previous_category] || "inherit"}">${esc(a.previous_category)}</b> ${esc(age(a.category_changed_at).text)}</div>` : "";

      root.innerHTML = `
        <style>
          ha-card { overflow: hidden; }
          .top { display:flex; align-items:center; gap:12px; padding:16px 16px 8px; border-left:6px solid ${color}; }
          .name { flex:1; min-width:0; }
          .name h2 { margin:0; font-size:1.15em; font-weight:500; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
          .name a { color: var(--secondary-text-color); font-size:.85em; text-decoration:none; }
          .name a:hover { text-decoration:underline; }
          .badge { background:${color}; color:#fff; font-weight:700; border-radius:8px; padding:6px 12px; text-align:center; line-height:1.1; }
          .badge small { display:block; font-weight:400; font-size:.65em; opacity:.9; }
          .grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(110px, 1fr)); gap:8px; padding:8px 16px; }
          .cell { background: var(--secondary-background-color, rgba(127,127,127,.1)); border-radius:10px; padding:8px 10px; }
          .lbl { font-size:.75em; color: var(--secondary-text-color); text-transform:uppercase; letter-spacing:.04em; }
          .val { font-size:1.1em; font-weight:500; display:flex; align-items:center; gap:6px; }
          .sub { font-size:.75em; color: var(--secondary-text-color); }
          .arrow { width:18px; height:18px; fill: var(--primary-color); flex:none; }
          .section { padding:4px 16px 8px; }
          .chip { display:inline-block; border:1px solid var(--divider-color, #ccc); border-radius:12px; padding:2px 8px; margin:2px 4px 2px 0; font-size:.85em; }
          .raw { font-family: ui-monospace, Menlo, Consolas, monospace; font-size:.85em; background: var(--secondary-background-color, rgba(127,127,127,.1)); border-radius:8px; padding:8px 10px; word-break:break-word; }
          .foot { display:flex; justify-content:space-between; gap:8px; flex-wrap:wrap; padding:4px 16px 14px; font-size:.8em; color: var(--secondary-text-color); }
          .stale { color: var(--error-color, #c62828); font-weight:600; }
          .changed { font-size:.8em; }
        </style>
        <ha-card>
          <div class="top">
            <div class="name">
              <h2>${esc(title)}</h2>
              <a href="${url}&decoded=1&taf=1" target="_blank" rel="noopener noreferrer">aviationweather.gov ↗</a> <a href="https://metar-taf.com/metar/${esc(icao)}" target="_blank" rel="noopener noreferrer">Metar-taf.com ↗</a>
            </div>
            <div class="badge">${cat || esc(st.state)}<small>${cat ? LABELS[cat] : ""}</small></div>
          </div>
          <div class="grid">
            <div class="cell"><div class="lbl">Wind</div><div class="val">${arrow}${esc(wind)}</div></div>
            <div class="cell"><div class="lbl">Visibility</div><div class="val">${esc(vis)}</div><div class="sub">${esc(visSub)}</div></div>
            <div class="cell"><div class="lbl">Ceiling</div><div class="val">${ceil !== null ? esc(ceil) + " ft" : "None"}</div></div>
            <div class="cell"><div class="lbl">Temp / Dew</div><div class="val">${esc(temp)}</div><div class="sub">${esc(spread)}</div></div>
            <div class="cell"><div class="lbl">QNH</div><div class="val">${qnh !== null ? Math.round(qnh) + " hPa" : "—"}</div></div>
            ${a.weather ? `<div class="cell"><div class="lbl">Weather</div><div class="val">${esc(a.weather)}</div></div>` : ""}
          </div>
          ${this._config.show_clouds ? `<div class="section"><div class="lbl">Clouds</div>${clouds}</div>` : ""}
          ${this._config.show_raw && a.raw_metar ? `<div class="section"><div class="raw">${esc(a.raw_metar)}</div></div>` : ""}
          <div class="foot">
            <span class="${ago.stale ? "stale" : ""}">Observed ${esc(ago.text)}${ago.stale ? " (outdated)" : ""}${interval ? ` · checks every ${interval} min` : ""}</span>
            ${changed}
          </div>
        </ha-card>`;
    }
  }

  if (!customElements.get("metar-card")) customElements.define("metar-card", MetarCard);
  window.customCards = window.customCards || [];
  if (!window.customCards.some((c) => c.type === "metar-card")) {
    window.customCards.push({
      type: "metar-card", name: "METAR Card",
      description: "Aviation weather (METAR) with flight category for an airport", preview: true,
    });
  }
})();
