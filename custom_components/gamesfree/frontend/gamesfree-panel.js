import { bindAuthModalEvents, renderAuthModal } from "./gamesfree-auth-modal.js";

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
    this._steamTab = "qr";
    this._steamQrState = {};
    this._steamCredState = {};
    this._steamPollTimer = null;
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

  async _saveAuth(store, credentials, accountId = "default", accountLabel = "Primary", autoClaim = false, extra = {}) {
    this._busy = true;
    this._render();
    try {
      const res = await this._api("/api/gamesfree/auth", "POST", {
        store,
        account_id: accountId,
        account_label: accountLabel,
        auto_claim: autoClaim,
        credentials,
        ...extra,
      });
      if (res?.error) {
        this._message = res.error;
        this._busy = false;
        this._render();
        return;
      }
      this._closeAuthModal();
      this._message = res?.authenticated
        ? `${store} (${accountLabel}) connected successfully.`
        : `Saved ${store} (${accountLabel}) credentials (validation returned false; please check inputs).`;
      await this._loadStatus();
    } catch (err) {
      this._message = `Failed to save auth: ${err.message || err}`;
      this._busy = false;
      this._render();
    }
  }

  _openAuthModal(store) {
    this._authModalStore = store;
    this._steamTab = "qr";
    this._steamQrState = {};
    this._steamCredState = {};
    if (store === "steam") this._startSteamQr();
    this._render();
  }

  _closeAuthModal() {
    this._stopSteamQrPoll();
    this._authModalStore = null;
    this._render();
  }

  _stopSteamQrPoll() {
    if (this._steamPollTimer) {
      clearInterval(this._steamPollTimer);
      this._steamPollTimer = null;
    }
  }

  async _startSteamQr() {
    this._stopSteamQrPoll();
    this._steamQrState = { statusText: "Generating QR code..." };
    this._render();
    try {
      const res = await this._api("/api/gamesfree/auth/steam/qr", "POST", {});
      this._steamQrState = { ...res, statusText: "Waiting for Steam Mobile App scan..." };
      this._render();
      this._steamPollTimer = setInterval(() => this._pollSteamAuth(res.client_id, res.request_id), 2500);
    } catch (err) {
      this._steamQrState = { statusText: `QR error: ${err.message || err}` };
      this._render();
    }
  }

  async _pollSteamAuth(clientId, requestId) {
    if (!clientId || !requestId) return;
    try {
      const accountId = this.shadowRoot.getElementById("auth-account-id")?.value?.trim() || "default";
      const accountLabel = this.shadowRoot.getElementById("auth-account-label")?.value?.trim() || "Primary";
      const autoClaim = Boolean(this.shadowRoot.getElementById("auth-auto-claim")?.checked);
      const res = await this._api("/api/gamesfree/auth/steam/poll", "POST", {
        client_id: clientId,
        request_id: requestId,
        account_id: accountId,
        account_label: accountLabel,
        auto_claim: autoClaim,
      });
      if (res?.status === "complete") {
        this._closeAuthModal();
        this._message = `Steam (${res.username || accountLabel}) connected successfully.`;
        await this._loadStatus();
      } else if (res?.status === "expired") {
        this._stopSteamQrPoll();
        this._steamQrState = { ...this._steamQrState, statusText: "QR code expired. Click 'New QR Code'." };
        this._render();
      }
    } catch { /* ignore transient poll error */ }
  }

  async _submitSteamCredentials(username, password, guardCode, accountId, accountLabel, autoClaim) {
    try {
      const payload = this._steamCredState.requiresGuard && guardCode
        ? { client_id: this._steamCredState.client_id, steam_id: this._steamCredState.steam_id, guard_code: guardCode }
        : { username, password };
      const res = await this._api("/api/gamesfree/auth/steam/credentials", "POST", payload);
      if (res?.error) {
        this._message = res.error;
        this._render();
        return;
      }
      if (res?.client_id) {
        this._steamCredState = { ...res, username, requiresGuard: true };
        this._stopSteamQrPoll();
        this._steamPollTimer = setInterval(() => this._pollSteamAuth(res.client_id, res.request_id), 2500);
        this._render();
      } else if (res?.submitted) {
        await this._pollSteamAuth(this._steamCredState.client_id, this._steamCredState.request_id);
      }
    } catch (err) {
      this._message = `Steam login failed: ${err.message || err}`;
      this._render();
    }
  }

  async _toggleStoreAutoClaim(store, enabled) {
    try {
      await this._api("/api/gamesfree/auto_claim", "POST", { store, enabled });
      this._message = `${store} Auto-Claim ${enabled ? "enabled" : "disabled"}.`;
      await this._loadStatus();
    } catch (err) {
      this._message = `Failed to update Auto-Claim: ${err.message || err}`;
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

  _toggleHaSidebar() {
    this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true }));
    try {
      window.parent?.document?.querySelector("home-assistant")?.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true }));
    } catch { /* ignore */ }
  }

  _backToHa() {
    try {
      if (window.parent && window.parent !== window) {
        if (window.parent.history.length > 1) { window.parent.history.back(); return; }
        window.parent.location.assign("/");
        return;
      }
    } catch { /* ignore */ }
    if (window.history.length > 1) window.history.back();
    else window.location.assign("/");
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

    const totalGames = storeKeys.reduce((acc, k) => acc + (stores[k]?.games?.length || 0), 0);
    const connectedCount = storeKeys.filter((k) => stores[k]?.authenticated).length;
    const accountsMap = data.accounts || {};
    const activeAutoClaim = this._activeStore !== "all"
      ? Object.values(accountsMap).some((a) => a.store === this._activeStore && a.auto_claim)
      : Boolean(this._status?.auto_claim);

    this.shadowRoot.innerHTML = `
      <style>
        :host {
          display: block;
          min-height: 100vh;
          background: var(--primary-background-color, #111827);
          color: var(--primary-text-color, #f3f4f6);
          font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif);
          box-sizing: border-box;
        }
        * { box-sizing: border-box; }
        .ha-topbar {
          position: sticky; top: 0; z-index: 30; height: 56px;
          padding: 0 8px 0 6px;
          display: flex; align-items: center; justify-content: space-between; gap: 8px;
          background: var(--app-header-background-color, var(--ha-card-background, var(--card-background-color, #1c1c1c)));
          color: var(--app-header-text-color, var(--primary-text-color));
          border-bottom: 1px solid var(--divider-color, rgba(127, 127, 127, 0.22));
        }
        .ha-topbar-left, .ha-topbar-right { display: flex; align-items: center; gap: 4px; min-width: 0; }
        .ha-topbar-title-wrap { display: flex; align-items: center; gap: 8px; min-width: 0; margin-left: 2px; }
        .ha-topbar-icon {
          width: 28px; height: 28px; border-radius: 8px; display: grid; place-items: center; flex-shrink: 0;
          background: color-mix(in srgb, var(--primary-color, #03a9f4) 16%, transparent); color: var(--primary-color, #03a9f4);
        }
        .ha-topbar-title { margin: 0; font-size: 1.05rem; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .ha-icon-btn {
          width: 40px; height: 40px; padding: 0; border: none; border-radius: 50%;
          background: transparent; color: inherit; display: inline-flex; align-items: center; justify-content: center; cursor: pointer;
        }
        .ha-icon-btn:hover:not(:disabled) { background: var(--secondary-background-color, rgba(127, 127, 127, 0.12)); }
        @keyframes ha-spin { to { transform: rotate(360deg); } }
        .ha-spin { animation: ha-spin 0.9s linear infinite; }
        .ha-toast { position: fixed; left: 12px; right: 12px; bottom: calc(74px + env(safe-area-inset-bottom, 0px)); z-index: 40; padding: 10px 14px; border-radius: 10px; background: var(--ha-card-background, var(--card-background-color, #1c1c1c)); color: var(--primary-text-color); border: 1px solid var(--divider-color, rgba(127,127,127,.22)); border-left: 4px solid var(--primary-color, #03a9f4); box-shadow: 0 6px 20px rgba(0,0,0,.22); font-size: 13px; }
        @media (min-width: 640px) { .ha-toast { left: auto; right: 20px; bottom: 20px; max-width: 420px; } }
        .ha-content { max-width: 1240px; margin: 0 auto; padding: 14px 12px calc(82px + env(safe-area-inset-bottom, 0px)); }
        @media (min-width: 640px) { .ha-content { padding: 18px 20px 48px; } }
        .ha-nav-strip {
          position: fixed; left: 0; right: 0; bottom: 0; z-index: 35;
          display: flex; align-items: stretch; justify-content: space-around; gap: 4px;
          padding: 4px 6px calc(4px + env(safe-area-inset-bottom, 0px));
          background: var(--ha-card-background, var(--card-background-color, #1c1c1c));
          border-top: 1px solid var(--divider-color, rgba(127,127,127,.22));
          box-shadow: 0 -2px 10px rgba(0,0,0,.12);
        }
        @media (min-width: 640px) {
          .ha-nav-strip {
            position: sticky; top: 56px; bottom: auto; border-top: none;
            border-bottom: 1px solid var(--divider-color, rgba(127,127,127,.22));
            box-shadow: none; justify-content: flex-start; padding: 6px 16px;
          }
        }
        .ha-nav-strip button {
          flex: 1 1 0; min-width: 0; border: none; border-radius: 10px; padding: 6px 8px;
          background: transparent; color: var(--secondary-text-color, #9ca3af);
          font: inherit; font-size: 0.76rem; font-weight: 500;
          display: inline-flex; align-items: center; justify-content: center; gap: 6px; cursor: pointer;
        }
        @media (min-width: 640px) { .ha-nav-strip button { flex: 0 0 auto; padding: 6px 12px; font-size: 0.82rem; } }
        .ha-nav-strip button.active {
          background: color-mix(in srgb, var(--primary-color, #03a9f4) 16%, transparent);
          color: var(--primary-color, #03a9f4); font-weight: 600;
        }
        .ha-kpi-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin-bottom: 14px; }
        @media (min-width: 640px) { .ha-kpi-grid { grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; } }
        .kpi { background: var(--ha-card-background, var(--card-background-color, #1c1c1c)); border: 1px solid var(--divider-color, rgba(127,127,127,.22)); border-radius: 14px; padding: 12px 14px; }
        .kpi-k { font-size: 0.72rem; color: var(--secondary-text-color, #9ca3af); text-transform: uppercase; letter-spacing: 0.04em; font-weight: 600; }
        .kpi-v { font-size: 1.25rem; font-weight: 700; margin-top: 4px; }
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
        button.small { padding: 5px 10px; font-size: 12px; }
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
        .accounts-bar {
          display: flex;
          flex-wrap: wrap;
          gap: 8px;
          margin-bottom: 16px;
          padding: 10px 14px;
          background: var(--card-background-color, #1c1c1c);
          border: 1px solid var(--divider-color, #2b2b2b);
          border-radius: var(--ha-card-border-radius, 12px);
          align-items: center;
        }
        .tabs { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 18px; }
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
        .dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
        .dot.ok { background: #4caf50; }
        .dot.warn { background: #ff9800; }
        .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 16px; }
        .card {
          background: var(--card-background-color, #1c1c1c);
          border-radius: var(--ha-card-border-radius, 12px);
          border: 1px solid var(--divider-color, #2b2b2b);
          overflow: hidden;
          display: flex;
          flex-direction: column;
        }
        .card img { width: 100%; height: 150px; object-fit: cover; background: #222; }
        .card-body { padding: 14px; display: flex; flex-direction: column; gap: 8px; flex: 1; }
        .badge { font-size: 11px; text-transform: uppercase; letter-spacing: 0.5px; color: var(--secondary-text-color, #aaa); }
        .game-title { font-size: 16px; font-weight: 600; }
        .meta { font-size: 12px; color: var(--secondary-text-color, #aaa); }
        .card-actions { margin-top: auto; display: flex; justify-content: space-between; align-items: center; gap: 8px; padding-top: 8px; }
        .card-actions a, .modal a { color: var(--primary-color, #03a9f4); text-decoration: none; font-size: 13px; }
        .section { margin-top: 28px; }
        .codes-list { display: grid; gap: 8px; }
        .code-row {
          background: var(--card-background-color, #1c1c1c);
          border: 1px solid var(--divider-color, #2b2b2b);
          border-radius: 8px;
          padding: 10px 14px;
          display: flex;
          justify-content: space-between;
          align-items: center;
        }
        .modal-backdrop { position: fixed; inset: 0; background: rgba(0,0,0,0.7); display: flex; align-items: center; justify-content: center; z-index: 999; }
        .modal { background: var(--card-background-color, #1c1c1c); padding: 22px; border-radius: 12px; width: min(540px, 94vw); display: flex; flex-direction: column; gap: 12px; border: 1px solid var(--divider-color, #333); }
        .guide-box { background: rgba(3,169,244,0.08); border: 1px solid rgba(3,169,244,0.3); border-radius: 8px; padding: 10px 14px; font-size: 13px; line-height: 1.5; }
        .guide-box ol { margin: 6px 0 0 18px; padding: 0; }
        textarea, input { width: 100%; box-sizing: border-box; background: var(--primary-background-color, #111); color: var(--primary-text-color, #fff); border: 1px solid var(--divider-color, #444); border-radius: 6px; padding: 8px; font-family: monospace; }
      </style>

      <header class="ha-topbar">
        <div class="ha-topbar-left">
          <button class="ha-icon-btn" id="ha-btn-menu" title="Toggle Home Assistant sidebar" aria-label="Toggle Home Assistant sidebar">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor"><path d="M3 6h18v2H3V6zm0 5h18v2H3v-2zm0 5h18v2H3v-2z"/></svg>
          </button>
          <button class="ha-icon-btn" id="ha-btn-back" title="Back to Home Assistant" aria-label="Back to Home Assistant">
            <svg width="21" height="21" viewBox="0 0 24 24" fill="currentColor"><path d="M20 11H7.83l5.59-5.59L12 4l-8 8 8 8 1.41-1.41L7.83 13H20v-2z"/></svg>
          </button>
          <div class="ha-topbar-title-wrap">
            <div class="ha-topbar-icon"><svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M21 6H3c-1.1 0-2 .9-2 2v8c0 1.1.9 2 2 2h18c1.1 0 2-.9 2-2V8c0-1.1-.9-2-2-2zm-10 7H8v3H6v-3H3v-2h3V8h2v3h3v2zm4.5 2c-.83 0-1.5-.67-1.5-1.5s.67-1.5 1.5-1.5 1.5.67 1.5 1.5-.67 1.5-1.5 1.5zm4-3c-.83 0-1.5-.67-1.5-1.5S18.67 9 19.5 9s1.5.67 1.5 1.5-.67 1.5-1.5 1.5z"/></svg></div>
            <h1 class="ha-topbar-title">GamesFree</h1>
          </div>
        </div>
        <div class="ha-topbar-right">
          <button id="btn-claim-all" class="small" ${this._busy ? "disabled" : ""}>Claim All</button>
          <button class="ha-icon-btn" id="btn-refresh" title="Refresh" aria-label="Refresh" ${this._busy ? "disabled" : ""}>
            <svg class="${this._busy ? "ha-spin" : ""}" width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><path d="M17.65 6.35A7.958 7.958 0 0 0 12 4c-4.42 0-7.99 3.58-7.99 8s3.57 8 7.99 8c3.73 0 6.84-2.55 7.73-6h-2.08A5.99 5.99 0 0 1 12 18c-3.31 0-6-2.69-6-6s2.69-6 6-6c1.66 0 3.14.69 4.22 1.78L13 11h7V4l-2.35 2.35z"/></svg>
          </button>
        </div>
      </header>
      <nav class="ha-nav-strip" aria-label="Stores">
        <button class="tab ${this._activeStore === "all" ? "active" : ""}" data-store="all">
          <span>All (${totalGames})</span>
        </button>
        ${storeKeys.map((k) => `
          <button class="tab ${this._activeStore === k ? "active" : ""}" data-store="${k}">
            <span class="dot ${stores[k]?.authenticated ? "ok" : "warn"}"></span>
            <span>${this._escape((labels[k] || k).split(" ")[0])} (${stores[k]?.games?.length || 0})</span>
          </button>
        `).join("")}
      </nav>
      <div class="ha-content">

      <div class="ha-kpi-grid">
        <div class="kpi"><div class="kpi-k">Connected Stores</div><div class="kpi-v">${connectedCount} / ${storeKeys.length}</div></div>
        <div class="kpi"><div class="kpi-k">Active Freebies</div><div class="kpi-v">${totalGames}</div></div>
        <div class="kpi"><div class="kpi-k">Claimed Total</div><div class="kpi-v">${history.claimed_count || 0}</div></div>
        <div class="kpi"><div class="kpi-k">Auto-Claim</div><div class="kpi-v">${this._status?.auto_claim ? "On" : "Per-Store"}</div></div>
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

      ${this._message ? `<div class="ha-toast">${this._escape(this._message)}</div>` : ""}

      <div class="accounts-bar">
        <strong style="font-size:13px; margin-right:4px;">Accounts:</strong>
        ${storeKeys.map((k) => `
          <button class="secondary small btn-quick-auth" data-auth-store="${k}">
            <span class="dot ${stores[k]?.authenticated ? "ok" : "warn"}"></span>
            ${this._escape(labels[k] || k)}: ${stores[k]?.authenticated ? "Connected" : "Sign In"}
          </button>
        `).join("")}
      </div>

      ${this._activeStore !== "all" ? `
        <div class="accounts-bar" style="justify-content:space-between;">
          <div style="display:flex; gap:8px; align-items:center; flex-wrap:wrap;">
            <button id="btn-auth-store" class="secondary">${stores[this._activeStore]?.authenticated ? "Manage" : "Sign In"} ${this._escape(labels[this._activeStore] || this._activeStore)}</button>
            <button id="btn-claim-store" ${this._busy ? "disabled" : ""}>Claim ${this._escape(labels[this._activeStore] || this._activeStore)}</button>
          </div>
          <label style="display:flex; align-items:center; gap:6px; font-size:13px; cursor:pointer;">
            <input id="chk-store-autoclaim" type="checkbox" style="width:auto;" ${activeAutoClaim ? "checked" : ""} />
            <span>Auto-Claim</span>
          </label>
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

      ${this._authModalStore ? renderAuthModal(this, this._authModalStore, labels, this._status) : ""}
      </div>
    `;

    this.shadowRoot.getElementById("ha-btn-menu")?.addEventListener("click", () => this._toggleHaSidebar());
    this.shadowRoot.getElementById("ha-btn-back")?.addEventListener("click", () => this._backToHa());
    this.shadowRoot.getElementById("btn-claim-all")?.addEventListener("click", () => this._claim(null));
    this.shadowRoot.getElementById("btn-refresh")?.addEventListener("click", () => this._loadStatus());
    this.shadowRoot.getElementById("btn-migrate")?.addEventListener("click", () => this._migrateAddon());
    this.shadowRoot.getElementById("btn-claim-store")?.addEventListener("click", () => this._claim(this._activeStore));
    this.shadowRoot.getElementById("chk-store-autoclaim")?.addEventListener("change", (ev) => {
      this._toggleStoreAutoClaim(this._activeStore, Boolean(ev.target?.checked));
    });
    this.shadowRoot.getElementById("btn-auth-store")?.addEventListener("click", () => {
      this._openAuthModal(this._activeStore);
    });
    this.shadowRoot.querySelectorAll(".btn-quick-auth").forEach((el) => {
      el.addEventListener("click", () => {
        this._openAuthModal(el.getAttribute("data-auth-store"));
      });
    });
    if (this._authModalStore) {
      bindAuthModalEvents(this, this._authModalStore);
    }
    this.shadowRoot.querySelectorAll(".tab").forEach((el) => {
      el.addEventListener("click", () => {
        this._activeStore = el.getAttribute("data-store") || "all";
        this._render();
      });
    });
  }
}

customElements.define("gamesfree-panel", GamesFreePanel);
