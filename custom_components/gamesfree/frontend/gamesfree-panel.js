class GamesFreePanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._hass = null;
    this._status = null;
    this._activeStore = "all";
    this._busy = false;
    this._message = "";
    this._authModalStore = null;
  }

  set hass(hass) {
    const firstLoad = !this._hass;
    this._hass = hass;
    if (firstLoad) {
      this._loadStatus();
    }
  }

  set panel(panel) {
    this._panel = panel;
  }

  set narrow(narrow) {
    this._narrow = narrow;
  }

  async _api(path, method = "GET", body = null) {
    if (!this._hass) return null;
    const opts = { method };
    if (body !== null) {
      opts.body = JSON.stringify(body);
      opts.headers = { "Content-Type": "application/json" };
    }
    return this._hass.callApi(method, path.replace(/^\/api\//, ""), body || undefined);
  }

  async _loadStatus() {
    this._busy = true;
    this._render();
    try {
      this._status = await this._api("/api/gamesfree/status");
    } catch (err) {
      this._message = `Failed to load status: ${err.message || err}`;
    } finally {
      this._busy = false;
      this._render();
    }
  }

  async _claim(store = null) {
    this._busy = true;
    this._message = store ? `Claiming free games on ${store}...` : "Claiming all free games...";
    this._render();
    try {
      const res = await this._api("/api/gamesfree/claim", "POST", store ? { store } : {});
      const results = res?.results || [];
      const ok = results.filter((r) => r.success).length;
      this._message = results.length
        ? `Processed ${results.length} offer(s): ${ok} claimed.`
        : "No unclaimed offers with valid credentials found.";
      await this._loadStatus();
    } catch (err) {
      this._message = `Claim failed: ${err.message || err}`;
      this._busy = false;
      this._render();
    }
  }

  async _migrateAddon() {
    this._busy = true;
    this._message = "Migrating legacy epicgamesfree add-on...";
    this._render();
    try {
      const res = await this._api("/api/gamesfree/migrate", "POST", {});
      this._message = res?.imported
        ? `Migrated from ${res.slug || "legacy add-on"}${res.stopped ? " and stopped add-on." : "."}`
        : "No legacy add-on data found.";
      await this._loadStatus();
    } catch (err) {
      this._message = `Migration failed: ${err.message || err}`;
      this._busy = false;
      this._render();
    }
  }

  async _saveAuth(store, cookie, token) {
    this._busy = true;
    this._render();
    try {
      const res = await this._api("/api/gamesfree/auth", "POST", {
        store,
        credentials: { cookie, token },
      });
      this._authModalStore = null;
      this._message = res?.authenticated
        ? `${store} authenticated successfully.`
        : `Saved ${store} credentials (validation returned false; check cookies/token).`;
      await this._loadStatus();
    } catch (err) {
      this._message = `Failed to save auth: ${err.message || err}`;
      this._busy = false;
      this._render();
    }
  }

  _escape(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  _render() {
    const data = this._status?.data || {};
    const stores = data.stores || {};
    const labels = this._status?.store_labels || {};
    const history = data.history || {};
    const legacy = data.legacy_addon || {};

    const storeKeys = Object.keys(stores);
    const games = [];
    for (const key of storeKeys) {
      if (this._activeStore !== "all" && this._activeStore !== key) continue;
      for (const g of stores[key]?.games || []) {
        games.push(g);
      }
    }

    this.shadowRoot.innerHTML = `
      <style>
        :host {
          display: block;
          min-height: 100vh;
          background: var(--primary-background-color, #111);
          color: var(--primary-text-color, #fff);
          font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif);
          padding: 16px 24px;
          box-sizing: border-box;
        }
        .header {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          justify-content: space-between;
          gap: 12px;
          margin-bottom: 16px;
        }
        .title {
          font-size: 24px;
          font-weight: 600;
          display: flex;
          align-items: center;
          gap: 10px;
        }
        .actions { display: flex; gap: 8px; flex-wrap: wrap; }
        button {
          background: var(--primary-color, #03a9f4);
          color: var(--text-primary-color, #fff);
          border: none;
          border-radius: 8px;
          padding: 9px 16px;
          font-weight: 500;
          cursor: pointer;
        }
        button.secondary {
          background: var(--card-background-color, #1c1c1c);
          color: var(--primary-text-color, #fff);
          border: 1px solid var(--divider-color, #333);
        }
        button:disabled { opacity: 0.5; cursor: wait; }
        .banner {
          background: rgba(255, 152, 0, 0.16);
          border: 1px solid #ff9800;
          border-radius: var(--ha-card-border-radius, 12px);
          padding: 12px 16px;
          margin-bottom: 16px;
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 12px;
        }
        .status-msg {
          background: var(--card-background-color, #1c1c1c);
          border-left: 4px solid var(--primary-color, #03a9f4);
          padding: 10px 14px;
          border-radius: 6px;
          margin-bottom: 16px;
        }
        .tabs {
          display: flex;
          gap: 8px;
          flex-wrap: wrap;
          margin-bottom: 18px;
        }
        .tab {
          padding: 7px 14px;
          border-radius: 20px;
          background: var(--card-background-color, #1c1c1c);
          border: 1px solid var(--divider-color, #333);
          cursor: pointer;
          font-size: 13px;
          display: flex;
          align-items: center;
          gap: 6px;
        }
        .tab.active {
          background: var(--primary-color, #03a9f4);
          color: #fff;
          border-color: transparent;
        }
        .dot {
          width: 8px;
          height: 8px;
          border-radius: 50%;
          display: inline-block;
        }
        .dot.ok { background: #4caf50; }
        .dot.warn { background: #ff9800; }
        .grid {
          display: grid;
          grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
          gap: 16px;
        }
        .card {
          background: var(--card-background-color, #1c1c1c);
          border-radius: var(--ha-card-border-radius, 12px);
          border: 1px solid var(--divider-color, #2b2b2b);
          overflow: hidden;
          display: flex;
          flex-direction: column;
        }
        .card img {
          width: 100%;
          height: 150px;
          object-fit: cover;
          background: #222;
        }
        .card-body {
          padding: 14px;
          display: flex;
          flex-direction: column;
          gap: 8px;
          flex: 1;
        }
        .badge {
          font-size: 11px;
          text-transform: uppercase;
          letter-spacing: 0.5px;
          color: var(--secondary-text-color, #aaa);
        }
        .game-title { font-size: 16px; font-weight: 600; }
        .meta { font-size: 12px; color: var(--secondary-text-color, #aaa); }
        .card-actions {
          margin-top: auto;
          display: flex;
          justify-content: space-between;
          align-items: center;
          gap: 8px;
          padding-top: 8px;
        }
        .card-actions a {
          color: var(--primary-color, #03a9f4);
          text-decoration: none;
          font-size: 13px;
        }
        .section { margin-top: 28px; }
        .codes-list {
          display: grid;
          gap: 8px;
        }
        .code-row {
          background: var(--card-background-color, #1c1c1c);
          border: 1px solid var(--divider-color, #2b2b2b);
          border-radius: 8px;
          padding: 10px 14px;
          display: flex;
          justify-content: space-between;
          align-items: center;
        }
        .modal-backdrop {
          position: fixed;
          inset: 0;
          background: rgba(0, 0, 0, 0.65);
          display: flex;
          align-items: center;
          justify-content: center;
          z-index: 999;
        }
        .modal {
          background: var(--card-background-color, #1c1c1c);
          padding: 20px;
          border-radius: 12px;
          width: min(480px, 92vw);
          display: flex;
          flex-direction: column;
          gap: 12px;
        }
        textarea, input {
          width: 100%;
          box-sizing: border-box;
          background: var(--primary-background-color, #111);
          color: var(--primary-text-color, #fff);
          border: 1px solid var(--divider-color, #444);
          border-radius: 6px;
          padding: 8px;
          font-family: monospace;
        }
      </style>

      <div class="header">
        <div class="title">🎮 GamesFree</div>
        <div class="actions">
          <button id="btn-claim-all" ${this._busy ? "disabled" : ""}>Claim All Free Games</button>
          <button id="btn-refresh" class="secondary" ${this._busy ? "disabled" : ""}>Refresh</button>
        </div>
      </div>

      ${legacy.found ? `
        <div class="banner">
          <div>
            <strong>Legacy Add-on Detected (${this._escape(legacy.slug || "epicgamesfree")})</strong><br/>
            <span class="meta">Import existing session & schedule and stop the deprecated add-on.</span>
          </div>
          <button id="btn-migrate" ${this._busy ? "disabled" : ""}>Migrate & Stop Add-on</button>
        </div>
      ` : ""}

      ${this._message ? `<div class="status-msg">${this._escape(this._message)}</div>` : ""}

      <div class="tabs">
        <div class="tab ${this._activeStore === "all" ? "active" : ""}" data-store="all">
          All (${storeKeys.reduce((acc, k) => acc + (stores[k]?.games?.length || 0), 0)})
        </div>
        ${storeKeys.map((k) => `
          <div class="tab ${this._activeStore === k ? "active" : ""}" data-store="${k}">
            <span class="dot ${stores[k]?.authenticated ? "ok" : "warn"}"></span>
            ${this._escape(labels[k] || k)} (${stores[k]?.games?.length || 0})
          </div>
        `).join("")}
      </div>

      ${this._activeStore !== "all" ? `
        <div style="margin-bottom: 16px; display: flex; gap: 8px; align-items: center;">
          <button id="btn-auth-store" class="secondary">Configure ${this._escape(labels[this._activeStore] || this._activeStore)} Auth</button>
          <button id="btn-claim-store" ${this._busy ? "disabled" : ""}>Claim ${this._escape(labels[this._activeStore] || this._activeStore)}</button>
        </div>
      ` : ""}

      <div class="grid">
        ${games.length ? games.map((g) => `
          <div class="card">
            ${g.image_url ? `<img src="${this._escape(g.image_url)}" alt="${this._escape(g.title)}" />` : ""}
            <div class="card-body">
              <div class="badge">${this._escape(labels[g.store] || g.store)} ${g.claimed ? "• Claimed" : ""}</div>
              <div class="game-title">${this._escape(g.title)}</div>
              ${g.original_price ? `<div class="meta">Original: ${this._escape(g.original_price)}</div>` : ""}
              ${g.end_date ? `<div class="meta">Ends: ${this._escape(g.end_date.slice(0, 10))}</div>` : ""}
              <div class="card-actions">
                <a href="${this._escape(g.url)}" target="_blank" rel="noopener">Open Store</a>
                ${g.redeem_code ? `<code>${this._escape(g.redeem_code)}</code>` : ""}
              </div>
            </div>
          </div>
        `).join("") : `<div class="meta">No active free games found for this filter.</div>`}
      </div>

      <div class="section">
        <h3>Claimed History (${history.claimed_count || 0})</h3>
        <div class="codes-list">
          ${(history.claimed_games || []).slice(0, 10).map((item) => `
            <div class="code-row">
              <div>
                <strong>${this._escape(item.title)}</strong>
                <span class="meta">(${this._escape(labels[item.store] || item.store)})</span>
              </div>
              <div>
                ${item.redeem_code ? `<code>${this._escape(item.redeem_code)}</code>` : `<span class="meta">${this._escape((item.claimed_at || "").slice(0, 10))}</span>`}
              </div>
            </div>
          `).join("") || `<div class="meta">No games claimed yet.</div>`}
        </div>
      </div>

      ${this._authModalStore ? `
        <div class="modal-backdrop">
          <div class="modal">
            <h3>Configure ${this._escape(labels[this._authModalStore] || this._authModalStore)}</h3>
            <div class="meta">Paste your browser Cookie header (and/or Epic bearer/SSO token).</div>
            <label>Cookie Header</label>
            <textarea id="auth-cookie" rows="4" placeholder="session-id=...; ..."></textarea>
            <label>Token (optional, e.g. Epic SSO / Bearer)</label>
            <input id="auth-token" type="password" placeholder="Optional token" />
            <div style="display:flex; justify-content:flex-end; gap:8px;">
              <button id="btn-auth-cancel" class="secondary">Cancel</button>
              <button id="btn-auth-save">Save & Validate</button>
            </div>
          </div>
        </div>
      ` : ""}
    `;

    this.shadowRoot.getElementById("btn-claim-all")?.addEventListener("click", () => this._claim(null));
    this.shadowRoot.getElementById("btn-refresh")?.addEventListener("click", () => this._loadStatus());
    this.shadowRoot.getElementById("btn-migrate")?.addEventListener("click", () => this._migrateAddon());
    this.shadowRoot.getElementById("btn-claim-store")?.addEventListener("click", () => this._claim(this._activeStore));
    this.shadowRoot.getElementById("btn-auth-store")?.addEventListener("click", () => {
      this._authModalStore = this._activeStore;
      this._render();
    });
    this.shadowRoot.getElementById("btn-auth-cancel")?.addEventListener("click", () => {
      this._authModalStore = null;
      this._render();
    });
    this.shadowRoot.getElementById("btn-auth-save")?.addEventListener("click", () => {
      const cookie = this.shadowRoot.getElementById("auth-cookie")?.value || "";
      const token = this.shadowRoot.getElementById("auth-token")?.value || "";
      this._saveAuth(this._authModalStore, cookie, token);
    });
    this.shadowRoot.querySelectorAll(".tab").forEach((el) => {
      el.addEventListener("click", () => {
        this._activeStore = el.getAttribute("data-store") || "all";
        this._render();
      });
    });
  }
}

customElements.define("gamesfree-panel", GamesFreePanel);
