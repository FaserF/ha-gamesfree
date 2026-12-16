import { LitElement, css, html, nothing } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import repoMeta from "virtual:ha-repo-meta";
import "../../shared/ha-panel-shell.ts";
import "../../shared/ha-ui/about-view.ts";
import "../../shared/ha-ui/config-view.ts";
import { haUiPrimitiveStyles, haUiTokens } from "../../shared/ha-ui/index.ts";

interface StoreStatus {
  store: string;
  label?: string;
  configured?: boolean;
  authenticated?: boolean;
  auto_claim?: boolean;
  unclaimed_count?: number;
  claimed_count?: number;
}

interface OfferItem {
  id?: string;
  title: string;
  store: string;
  claimed?: boolean;
  url?: string;
  expires_at?: string;
  image_url?: string;
}

interface GamesFreeStatus {
  stores?: StoreStatus[];
  offers?: OfferItem[];
  legacy_addon_detected?: boolean;
}

type TabId = "overview" | "offers" | "stores" | "config";

@customElement("gamesfree-panel")
export class GamesFreePanel extends LitElement {
  @property({ attribute: false }) public hass: any;
  @property({ type: Boolean }) public narrow = false;

  @state() private _tab: TabId = "overview";
  @state() private _status: GamesFreeStatus | null = null;
  @state() private _activeStore = "all";
  @state() private _busy = false;
  @state() private _message = "";
  @state() private _steamQrUrl = "";
  @state() private _steamQrImage = "";

  static styles = [
    haUiTokens,
    haUiPrimitiveStyles,
    css`
      :host { display: block; min-height: 100%; }
      .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; }
      .offer-card { display: flex; flex-direction: column; gap: 8px; }
      .badge-row { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
      .chip { padding: 4px 10px; border-radius: 999px; font-size: 12px; background: var(--ha-ui-surface-subtle, rgba(255,255,255,.08)); cursor: pointer; border: 1px solid transparent; }
      .chip.active { border-color: var(--primary-color, #03a9f4); background: rgba(3, 169, 244, .18); }
      .actions { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 10px; }
    `,
  ];

  protected willUpdate(changed: Map<string, unknown>): void {
    if (changed.has("hass") && this.hass && !this._status && !this._busy) {
      void this._loadStatus();
    }
  }

  private async _api<T = any>(path: string, method = "GET", body?: Record<string, unknown>): Promise<T | null> {
    if (!this.hass?.callApi) return null;
    return this.hass.callApi(method, path.replace(/^\/api\//, ""), body) as Promise<T>;
  }

  private async _loadStatus(): Promise<void> {
    this._busy = true;
    try {
      this._status = await this._api<GamesFreeStatus>("/api/gamesfree/status");
    } catch (err: any) {
      this._message = `Failed to load status: ${err?.message || err}`;
    } finally {
      this._busy = false;
    }
  }

  private async _claim(store: string | null = null): Promise<void> {
    this._busy = true;
    this._message = store ? `Claiming free games on ${store}...` : "Claiming all free games...";
    try {
      const res = await this._api<{ results?: Array<{ success?: boolean }> }>("/api/gamesfree/claim", "POST", store ? { store } : {});
      const results = res?.results || [];
      const ok = results.filter((r) => r.success).length;
      this._message = results.length ? `Processed ${results.length} offer(s): ${ok} claimed.` : "No unclaimed offers found.";
      await this._loadStatus();
    } catch (err: any) {
      this._message = `Claim failed: ${err?.message || err}`;
      this._busy = false;
    }
  }

  private async _toggleAutoClaim(store: string, enabled: boolean): Promise<void> {
    this._busy = true;
    try {
      await this._api("/api/gamesfree/auto_claim", "POST", { store, enabled });
      await this._loadStatus();
    } catch (err: any) {
      this._message = `Update failed: ${err?.message || err}`;
      this._busy = false;
    }
  }

  private async _migrateAddon(): Promise<void> {
    this._busy = true;
    this._message = "Migrating legacy epicgamesfree add-on...";
    try {
      const res = await this._api<{ imported?: boolean; slug?: string }>("/api/gamesfree/migrate", "POST", {});
      this._message = res?.imported ? `Migrated from ${res.slug || "legacy add-on"}.` : "No legacy add-on data found.";
      await this._loadStatus();
    } catch (err: any) {
      this._message = `Migration failed: ${err?.message || err}`;
      this._busy = false;
    }
  }

  private async _startSteamQr(): Promise<void> {
    this._busy = true;
    try {
      const res = await this._api<{ challenge_url?: string; qr_svg?: string }>("/api/gamesfree/auth/steam/qr", "POST", {});
      this._steamQrUrl = res?.challenge_url || "";
      this._steamQrImage = res?.qr_svg || "";
    } catch (err: any) {
      this._message = `Steam QR failed: ${err?.message || err}`;
    } finally {
      this._busy = false;
    }
  }

  private _renderOverview() {
    const stores = this._status?.stores || [];
    const offers = this._status?.offers || [];
    const unclaimed = offers.filter((o) => !o.claimed).length;
    return html`
      <div class="grid">
        <div class="ha-ui-card">
          <h3>Active Stores</h3>
          <p class="ha-ui-kpi">${stores.filter((s) => s.authenticated).length} / ${stores.length}</p>
          <p class="ha-ui-muted">Authenticated store accounts</p>
        </div>
        <div class="ha-ui-card">
          <h3>Free Offers</h3>
          <p class="ha-ui-kpi">${unclaimed} unclaimed</p>
          <p class="ha-ui-muted">${offers.length} total tracked offers</p>
        </div>
      </div>
      <div class="ha-ui-card" style="margin-top:16px">
        <div class="actions">
          <button class="ha-ui-btn primary" ?disabled=${this._busy} @click=${() => this._claim(null)}>Claim All Free Games</button>
          <button class="ha-ui-btn" ?disabled=${this._busy} @click=${() => this._loadStatus()}>Refresh</button>
          ${this._status?.legacy_addon_detected ? html`<button class="ha-ui-btn" ?disabled=${this._busy} @click=${() => this._migrateAddon()}>Migrate Legacy Add-on</button>` : nothing}
        </div>
        ${this._message ? html`<p style="margin-top:10px">${this._message}</p>` : nothing}
      </div>
    `;
  }

  private _renderOffers() {
    const stores = ["all", ...new Set((this._status?.offers || []).map((o) => o.store))];
    const list = (this._status?.offers || []).filter((o) => this._activeStore === "all" || o.store === this._activeStore);
    return html`
      <div class="badge-row" style="margin-bottom:12px">
        ${stores.map((s) => html`<button class="chip ${this._activeStore === s ? "active" : ""}" @click=${() => { this._activeStore = s; }}>${s}</button>`)}
      </div>
      <div class="grid">
        ${list.map((o) => html`
          <div class="ha-ui-card offer-card">
            <strong>${o.title}</strong>
            <span class="ha-ui-muted">${o.store} · ${o.claimed ? "Claimed" : "Available"}</span>
            ${o.url ? html`<a href=${o.url} target="_blank" rel="noopener noreferrer">Open Store Page ↗</a>` : nothing}
          </div>
        `)}
      </div>
    `;
  }

  private _renderStores() {
    const stores = this._status?.stores || [];
    return html`
      <div class="grid">
        ${stores.map((s) => html`
          <div class="ha-ui-card">
            <h3>${s.label || s.store}</h3>
            <p class="ha-ui-muted">${s.authenticated ? "Authenticated" : "Setup required"}</p>
            <div class="actions">
              <button class="ha-ui-btn" ?disabled=${this._busy} @click=${() => this._claim(s.store)}>Claim Store</button>
              <button class="ha-ui-btn" ?disabled=${this._busy} @click=${() => this._toggleAutoClaim(s.store, !s.auto_claim)}>
                Auto-Claim: ${s.auto_claim ? "ON" : "OFF"}
              </button>
              ${s.store === "steam" ? html`<button class="ha-ui-btn" @click=${() => this._startSteamQr()}>Steam QR Login</button>` : nothing}
            </div>
          </div>
        `)}
      </div>
      ${this._steamQrUrl ? html`
        <div class="ha-ui-card" style="margin-top:16px">
          <h3>Steam QR Login</h3>
          <p>Scan in Steam Mobile App or open: <a href=${this._steamQrUrl} target="_blank" rel="noopener noreferrer">${this._steamQrUrl}</a></p>
        </div>
      ` : nothing}
    `;
  }

  render() {
    const navItems = [
      { id: "overview", label: "Overview", icon: "mdi:gamepad-variant" },
      { id: "offers", label: "Offers", icon: "mdi:gift-outline" },
      { id: "stores", label: "Stores", icon: "mdi:store-outline" },
    ];
    return html`
      <ha-panel-shell
        .title=${repoMeta.title}
        .subtitle=${repoMeta.tagline}
        .navItems=${navItems}
        .activeTab=${this._tab}
        .narrow=${this.narrow}
        @tab-change=${(e: CustomEvent<{ tab: TabId }>) => { this._tab = e.detail.tab; }}
      >
        ${this._tab === "overview" ? this._renderOverview() : nothing}
        ${this._tab === "offers" ? this._renderOffers() : nothing}
        ${this._tab === "stores" ? this._renderStores() : nothing}
        ${this._tab === "config" ? html`
          <ha-ui-config-view .hass=${this.hass} .domain=${repoMeta.domain}></ha-ui-config-view>
          <ha-ui-about-view .meta=${repoMeta} style="margin-top:16px"></ha-ui-about-view>
        ` : nothing}
      </ha-panel-shell>
    `;
  }
}
