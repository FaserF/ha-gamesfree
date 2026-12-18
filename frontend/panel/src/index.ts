import { LitElement, css, html, nothing } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import repoMeta from "virtual:ha-repo-meta";
import {
  haPanelShellStyles,
  renderHaNav,
  renderHaTopBar,
  type HaNavItem,
} from "@faserf/ha-ui";
import {
  fetchOpenGitHubIssues,
  haAboutStyles,
  haConfigStyles,
  haUiPrimitiveStyles,
  haUiTokens,
  loadIntegrationOptionsFlow,
  renderAboutView,
  renderConfigView,
  renderEmptyState,
  renderHeroCard,
  renderSkeletonCards,
  renderStatusPill,
  submitIntegrationOptionsFlow,
  type AboutViewState,
  type ConfigViewState,
} from "@faserf/ha-ui";
import { renderAuthModal, type AuthModalCallbacks } from "./auth-modal.ts";
import {
  createInitialAuthModalState,
  type AuthModalState,
  type GamesFreeStatus,
  type StoreStatus,
  type TabId,
} from "./types.ts";

const GAMEPAD_ICON = html`
  <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <path d="M7.97 16L5 19c-.74.74-2 .22-2-.83V10c0-3.31 2.69-6 6-6h6c3.31 0 6 2.69 6 6v8.17c0 1.05-1.26 1.57-2 .83l-2.97-3H7.97zM7 9v2h2v2h2v-2h2V9h-2V7H9v2H7zm9.5 1a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3zm2-2a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3z"/>
  </svg>
`;

function formatApiError(err: unknown): string {
  if (!err) return "Unknown error";
  if (typeof err === "string") return err;
  const obj = err as Record<string, any>;
  if (obj.body?.error) return String(obj.body.error);
  if (obj.body?.message) return String(obj.body.message);
  if (typeof obj.body === "string" && obj.body) return obj.body;
  if (obj.message) return String(obj.message);
  if (obj.error) return String(obj.error);
  try {
    return JSON.stringify(err);
  } catch {
    return String(err);
  }
}

@customElement("gamesfree-panel")
export class GamesFreePanel extends LitElement {
  @property({ attribute: false }) public hass: any;
  @property({ type: Boolean }) public narrow = false;

  @state() private _tab: TabId = "overview";
  @state() private _status: GamesFreeStatus | null = null;
  @state() private _activeStore = "all";
  @state() private _claimFilter: "unclaimed" | "all" | "claimed" = "unclaimed";
  @state() private _connectedOnly: boolean | null = null;
  @state() private _busy = false;
  @state() private _loading = true;
  @state() private _message = "";
  @state() private _auth: AuthModalState = createInitialAuthModalState();
  @state() private _cfgSubTab: "settings" | "about" = "settings";
  @state() private _cfgState: ConfigViewState = { values: {} };
  @state() private _aboutState: AboutViewState = {
    subTab: "overview",
    readmeSectionId: repoMeta.readmeSections?.[0]?.id || "",
  };

  private _pollTimer: number | null = null;

  static styles = [
    haUiTokens,
    haPanelShellStyles,
    haUiPrimitiveStyles,
    haConfigStyles,
    haAboutStyles,
    css`
      .gf-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(270px, 1fr));
        gap: 14px;
      }
      .gf-card {
        display: flex;
        flex-direction: column;
        gap: 10px;
      }
      .gf-card-head {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
      }
      .gf-card-title {
        margin: 0;
        font-size: 1rem;
        font-weight: 700;
      }
      .gf-actions {
        display: flex;
        gap: 8px;
        flex-wrap: wrap;
        align-items: center;
      }
      .gf-actions-center {
        display: flex;
        gap: 8px;
        justify-content: center;
        flex-wrap: wrap;
      }
      .gf-acct-list {
        display: flex;
        flex-direction: column;
        gap: 8px;
        padding: 8px 0;
        border-top: 1px solid var(--border);
      }
      .gf-acct-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        flex-wrap: wrap;
        font-size: 0.84rem;
      }
      .gf-modal-content {
        display: flex;
        flex-direction: column;
        gap: 12px;
      }
      .gf-meta-grid {
        display: flex;
        flex-direction: column;
        gap: 8px;
        padding: 10px 12px;
        border-radius: 10px;
        background: var(--surface-2);
      }
      .gf-check-row {
        display: flex;
        align-items: center;
        gap: 8px;
        font-size: 0.84rem;
        cursor: pointer;
      }
      .gf-step-box {
        display: flex;
        gap: 10px;
        align-items: flex-start;
        padding: 10px 12px;
        border-radius: 10px;
        border: 1px solid var(--border);
        background: var(--surface-2);
      }
      .gf-step-num {
        font-size: 0.72rem;
        font-weight: 700;
        text-transform: uppercase;
        padding: 3px 8px;
        border-radius: 999px;
        background: var(--accent);
        color: var(--accent-fg, #fff);
        white-space: nowrap;
      }
      .gf-step-body {
        display: flex;
        flex-direction: column;
        gap: 8px;
        flex: 1;
        min-width: 0;
      }
      .gf-qr-wrap {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 10px;
        padding: 10px 0;
      }
      .gf-qr-card {
        background: #ffffff;
        padding: 12px;
        border-radius: 14px;
        box-shadow: 0 6px 20px rgba(0, 0, 0, 0.18);
      }
      .gf-qr-img {
        width: 196px;
        height: 196px;
        display: block;
      }
      .gf-banner {
        padding: 10px 12px;
        border-radius: 10px;
        font-size: 0.84rem;
        display: flex;
        flex-direction: column;
        gap: 4px;
        background: var(--surface-2);
        border: 1px solid var(--border);
      }
      .gf-banner.error {
        border-color: var(--neg);
      }
      .gf-banner.warn {
        border-color: var(--warn);
      }
      .gf-advanced {
        font-size: 0.82rem;
        color: var(--muted);
        cursor: pointer;
      }
      .gf-link {
        color: var(--accent);
        text-decoration: none;
        font-weight: 600;
        font-size: 0.84rem;
      }
      .gf-toast {
        margin-bottom: 12px;
        padding: 10px 14px;
        border-radius: 12px;
        background: var(--ha-ui-glass-bg, var(--surface));
        border: 1px solid var(--ha-ui-glass-border, var(--border));
        font-size: 0.86rem;
      }
    `,
  ];

  public disconnectedCallback(): void {
    super.disconnectedCallback();
    this._stopPolling();
  }

  protected willUpdate(changed: Map<string, unknown>): void {
    if (changed.has("hass") && this.hass && !this._status && !this._busy) {
      void this._loadStatus();
    }
  }

  private _stopPolling(): void {
    if (this._pollTimer !== null) {
      window.clearInterval(this._pollTimer);
      this._pollTimer = null;
    }
  }

  private async _api<T = any>(
    path: string,
    method = "GET",
    body?: Record<string, unknown>,
  ): Promise<T | null> {
    if (!this.hass?.callApi) return null;
    return this.hass.callApi(method, path.replace(/^\/api\//, ""), body) as Promise<T>;
  }

  private async _loadStatus(): Promise<void> {
    this._loading = !this._status;
    try {
      this._status = await this._api<GamesFreeStatus>("/api/gamesfree/status");
    } catch (err: unknown) {
      this._message = `Failed to load status: ${formatApiError(err)}`;
    } finally {
      this._loading = false;
    }
  }

  private async _claim(store: string | null = null): Promise<void> {
    this._busy = true;
    this._message = store ? `Claiming free games on ${store}...` : "Claiming all free games...";
    try {
      const res = await this._api<{ results?: Array<{ success?: boolean }> }>(
        "/api/gamesfree/claim",
        "POST",
        store ? { store } : {},
      );
      const results = res?.results || [];
      const ok = results.filter((r) => r.success).length;
      this._message = results.length
        ? `Processed ${results.length} offer(s): ${ok} claimed.`
        : "No unclaimed offers found.";
      await this._loadStatus();
    } catch (err: unknown) {
      this._message = `Claim failed: ${formatApiError(err)}`;
    } finally {
      this._busy = false;
    }
  }

  private async _toggleAutoClaim(store: string, enabled: boolean, accountId = "default"): Promise<void> {
    this._busy = true;
    try {
      await this._api("/api/gamesfree/auto_claim", "POST", {
        store,
        account_id: accountId,
        enabled,
      });
      await this._loadStatus();
    } catch (err: unknown) {
      this._message = `Update failed: ${formatApiError(err)}`;
    } finally {
      this._busy = false;
    }
  }

  private async _removeAccount(store: string, accountId: string): Promise<void> {
    this._busy = true;
    try {
      await this._api("/api/gamesfree/account/remove", "POST", {
        store,
        account_id: accountId,
      });
      this._message = `Disconnected account ${accountId} from ${store}.`;
      await this._loadStatus();
    } catch (err: unknown) {
      this._message = `Disconnect failed: ${formatApiError(err)}`;
    } finally {
      this._busy = false;
    }
  }

  private async _migrateAddon(): Promise<void> {
    this._busy = true;
    this._message = "Migrating legacy epicgamesfree add-on...";
    try {
      const res = await this._api<{ imported?: boolean; slug?: string }>(
        "/api/gamesfree/migrate",
        "POST",
        {},
      );
      this._message = res?.imported
        ? `Migrated from ${res.slug || "legacy add-on"}.`
        : "No legacy add-on data found.";
      await this._loadStatus();
    } catch (err: unknown) {
      this._message = `Migration failed: ${formatApiError(err)}`;
    } finally {
      this._busy = false;
    }
  }

  private _openAuthModal(store: StoreStatus, accountId = "default", accountLabel = "Primary"): void {
    this._stopPolling();
    const sid = store.store;
    const defaultMethod =
      sid === "steam"
        ? "qr"
        : sid === "unreal"
          ? this._status?.epic_configured
            ? "epic_link"
            : "oauth"
          : sid === "prime"
            ? "credentials"
            : "oauth";
    this._auth = {
      ...createInitialAuthModalState(),
      open: true,
      store: sid,
      label: store.label || sid,
      accountId,
      accountLabel,
      autoClaim: store.auto_claim ?? true,
      method: defaultMethod,
    };
    if (sid === "steam" && defaultMethod === "qr") {
      void this._startSteamQr();
    }
  }

  private _closeAuthModal(): void {
    this._stopPolling();
    this._auth = createInitialAuthModalState();
  }

  private async _submitAuthPayload(payload: Record<string, unknown>): Promise<void> {
    this._auth = { ...this._auth, busy: true, error: "", info: "" };
    try {
      const res = await this._api<{ authenticated?: boolean; error?: string }>(
        "/api/gamesfree/auth",
        "POST",
        {
          store: this._auth.store,
          account_id: this._auth.accountId || "default",
          account_label: this._auth.accountLabel || "Primary",
          auto_claim: this._auth.autoClaim,
          ...payload,
        },
      );
      if (res?.authenticated) {
        this._message = `${this._auth.label} connected successfully.`;
        this._closeAuthModal();
        await this._loadStatus();
        return;
      }
      this._auth = {
        ...this._auth,
        busy: false,
        error: res?.error || "Authentication failed. Please check your credentials and try again.",
      };
    } catch (err: unknown) {
      this._auth = { ...this._auth, busy: false, error: formatApiError(err) };
    }
  }

  private async _startSteamQr(): Promise<void> {
    this._stopPolling();
    this._auth = { ...this._auth, busy: true, error: "", info: "Starting Steam QR session..." };
    try {
      const res = await this._api<{
        client_id?: string;
        request_id?: string;
        challenge_url?: string;
        qr_svg_data_uri?: string;
        error?: string;
      }>("/api/gamesfree/auth/steam/qr", "POST", {});
      if (!res?.client_id || !res?.request_id) {
        this._auth = { ...this._auth, busy: false, info: "", error: res?.error || "Failed to start Steam QR." };
        return;
      }
      this._auth = {
        ...this._auth,
        busy: false,
        info: "Waiting for confirmation in Steam Mobile App...",
        steamClientId: res.client_id,
        steamRequestId: res.request_id,
        steamQrUrl: res.challenge_url || "",
        steamQrImage: res.qr_svg_data_uri || "",
      };
      this._startSteamPoll();
    } catch (err: unknown) {
      this._auth = { ...this._auth, busy: false, info: "", error: `Steam QR failed: ${formatApiError(err)}` };
    }
  }

  private _startSteamPoll(): void {
    this._stopPolling();
    this._pollTimer = window.setInterval(() => {
      void this._pollSteamOnce();
    }, 2500);
  }

  private async _pollSteamOnce(): Promise<void> {
    if (!this._auth.open || !this._auth.steamClientId || !this._auth.steamRequestId) {
      this._stopPolling();
      return;
    }
    try {
      const res = await this._api<{ status?: string; authenticated?: boolean; username?: string }>(
        "/api/gamesfree/auth/steam/poll",
        "POST",
        {
          client_id: this._auth.steamClientId,
          request_id: this._auth.steamRequestId,
          account_id: this._auth.accountId || "default",
          account_label: this._auth.accountLabel || "Primary",
          auto_claim: this._auth.autoClaim,
        },
      );
      if (res?.status === "complete") {
        this._stopPolling();
        this._message = res.authenticated
          ? `Steam connected (${res.username || "Primary"}).`
          : "Steam session saved; verification pending.";
        this._closeAuthModal();
        await this._loadStatus();
      } else if (res?.status === "expired") {
        this._stopPolling();
        this._auth = { ...this._auth, info: "", error: "QR session expired. Click Refresh QR to try again." };
      }
    } catch {
      // keep polling on transient error
    }
  }

  private async _startSteamCredentials(): Promise<void> {
    this._auth = { ...this._auth, busy: true, error: "", info: "Signing in to Steam..." };
    try {
      const res = await this._api<{
        client_id?: string;
        request_id?: string;
        steam_id?: string;
        error?: string;
      }>("/api/gamesfree/auth/steam/credentials", "POST", {
        username: this._auth.username,
        password: this._auth.password,
      });
      if (!res?.client_id || !res?.request_id) {
        this._auth = { ...this._auth, busy: false, info: "", error: res?.error || "Steam login failed." };
        return;
      }
      this._auth = {
        ...this._auth,
        busy: false,
        steamClientId: res.client_id,
        steamRequestId: res.request_id,
        steamId: res.steam_id || "",
        steamNeedGuard: true,
        info: "Enter your Steam Guard / Email 2FA code or approve in the Steam Mobile App.",
      };
      this._startSteamPoll();
    } catch (err: unknown) {
      this._auth = { ...this._auth, busy: false, info: "", error: formatApiError(err) };
    }
  }

  private async _submitSteamGuard(): Promise<void> {
    this._auth = { ...this._auth, busy: true, error: "", info: "Verifying Steam Guard code..." };
    try {
      const res = await this._api<{ submitted?: boolean; error?: string }>(
        "/api/gamesfree/auth/steam/credentials",
        "POST",
        {
          client_id: this._auth.steamClientId,
          steam_id: this._auth.steamId,
          guard_code: this._auth.guardCode,
        },
      );
      if (!res?.submitted) {
        this._auth = { ...this._auth, busy: false, info: "", error: res?.error || "Invalid Steam Guard code." };
        return;
      }
      this._auth = { ...this._auth, busy: false, info: "Code accepted, completing login..." };
      await this._pollSteamOnce();
    } catch (err: unknown) {
      this._auth = { ...this._auth, busy: false, info: "", error: formatApiError(err) };
    }
  }

  private async _openConfig(): Promise<void> {
    this._tab = "config";
    if (!this._cfgState.entries && this.hass) {
      const patch = await loadIntegrationOptionsFlow(this.hass, repoMeta.domain);
      this._cfgState = { ...this._cfgState, ...patch };
    }
    if (!this._aboutState.issues && !this._aboutState.issuesLoading && repoMeta.githubRepo) {
      this._aboutState = { ...this._aboutState, issuesLoading: true };
      try {
        const issues = await fetchOpenGitHubIssues(repoMeta.githubRepo);
        this._aboutState = { ...this._aboutState, issues, issuesLoading: false };
      } catch (err: any) {
        this._aboutState = { ...this._aboutState, issuesLoading: false, issuesError: err?.message || String(err) };
      }
    }
  }

  private _renderOverview() {
    if (this._loading) return renderSkeletonCards(4, 110);
    const stores = this._status?.stores || [];
    const offers = this._status?.offers || [];
    const unclaimed = offers.filter((o) => !o.claimed).length;
    const authCount = stores.filter((s) => s.authenticated).length;

    return html`
      ${renderHeroCard({
        eyebrow: "Free Games Overview",
        value: `${unclaimed} Free Game${unclaimed === 1 ? "" : "s"} Available`,
        subtitle: `${authCount} of ${stores.length} stores authenticated · Schedule: ${this._status?.cron_schedule || "10 17 * * 4"}`,
        badge: renderStatusPill(this._status?.auto_claim ? "Auto-Claim ON" : "Manual", this._status?.auto_claim ? "pos" : "neutral"),
        actions: html`
          <button class="ha-ui-btn primary" ?disabled=${this._busy} @click=${() => void this._claim(null)}>
            Claim All Free Games
          </button>
          <button class="ha-ui-btn" ?disabled=${this._busy} @click=${() => void this._loadStatus()}>
            Refresh
          </button>
          ${this._status?.legacy_addon_detected
            ? html`<button class="ha-ui-btn" ?disabled=${this._busy} @click=${() => void this._migrateAddon()}>Migrate Legacy Add-on</button>`
            : nothing}
        `,
      })}
      <div class="gf-grid" style="margin-top:16px">
        ${stores.map((s) => html`
          <div class="ha-ui-card gf-card">
            <div class="gf-card-head">
              <h3 class="gf-card-title">${s.label || s.store}</h3>
              ${renderStatusPill(s.authenticated ? "Connected" : "Setup Required", s.authenticated ? "pos" : "warn")}
            </div>
            <p class="ha-ui-muted">${s.unclaimed_count ?? 0} available · ${s.claimed_count ?? 0} claimed</p>
            <div class="gf-actions">
              <button class="ha-ui-btn primary" @click=${() => this._openAuthModal(s)}>
                ${s.authenticated ? "Manage Account" : "Connect Account"}
              </button>
              <button class="ha-ui-btn" ?disabled=${this._busy} @click=${() => void this._claim(s.store)}>
                Claim
              </button>
            </div>
          </div>
        `)}
      </div>
    `;
  }

  private _renderOffers() {
    const allOffers = this._status?.offers || [];
    const storesList = this._status?.stores || [];
    const connectedStores = new Set(storesList.filter((s) => s.authenticated).map((s) => s.store));
    const hasConnected = connectedStores.size > 0;
    const effectiveConnectedOnly = this._connectedOnly !== null ? this._connectedOnly : hasConnected;

    const scopedOffers = effectiveConnectedOnly
      ? allOffers.filter((o) => connectedStores.has(o.store))
      : allOffers;

    const unclaimedCount = scopedOffers.filter((o) => !o.claimed).length;
    const claimedCount = scopedOffers.filter((o) => o.claimed).length;

    const claimFiltered = scopedOffers.filter((o) => {
      if (this._claimFilter === "unclaimed") return !o.claimed;
      if (this._claimFilter === "claimed") return Boolean(o.claimed);
      return true;
    });

    const storeTabs = ["all", ...new Set(scopedOffers.map((o) => o.store))];
    const list = claimFiltered.filter(
      (o) => this._activeStore === "all" || o.store === this._activeStore,
    );

    return html`
      <div class="ha-subtabs" aria-label="Offer claim status filter">
        ${(
          [
            ["unclaimed", `Unclaimed (${unclaimedCount})`],
            ["all", `All (${scopedOffers.length})`],
            ["claimed", `Claimed (${claimedCount})`],
          ] as const
        ).map(
          ([id, lbl]) => html`
            <button
              class="ha-subtab ${this._claimFilter === id ? "active" : ""}"
              @click=${() => {
                this._claimFilter = id;
              }}
            >
              ${lbl}
            </button>
          `,
        )}
        ${hasConnected
          ? html`
              <button
                class="ha-subtab ${effectiveConnectedOnly ? "active" : ""}"
                title="Show only stores with a connected account"
                @click=${() => {
                  this._connectedOnly = !effectiveConnectedOnly;
                  this._activeStore = "all";
                }}
              >
                Connected Accounts Only
              </button>
            `
          : nothing}
      </div>
      ${storeTabs.length > 2
        ? html`
            <div class="ha-subtabs" aria-label="Store filter">
              ${storeTabs.map(
                (s) => html`
                  <button
                    class="ha-subtab ${this._activeStore === s ? "active" : ""}"
                    @click=${() => {
                      this._activeStore = s;
                    }}
                  >
                    ${s === "all" ? "All Stores" : this._status?.store_labels?.[s] || s}
                  </button>
                `,
              )}
            </div>
          `
        : nothing}
      ${list.length === 0
        ? renderEmptyState({
            title: "No matching free offers",
            subtitle:
              allOffers.length > 0
                ? "Adjust the active filters above to view claimed offers or unconnected stores."
                : "Press Refresh to fetch the latest free games across your enabled stores.",
            actionLabel: allOffers.length > 0 ? "Show All Offers" : "Refresh Offers",
            onAction: () => {
              if (allOffers.length > 0) {
                this._claimFilter = "all";
                this._connectedOnly = false;
                this._activeStore = "all";
              } else {
                void this._loadStatus();
              }
            },
          })
        : html`
            <div class="gf-grid">
              ${list.map(
                (o) => html`
                  <div class="ha-ui-card gf-card">
                    <div class="gf-card-head">
                      <strong>${o.title}</strong>
                      ${renderStatusPill(o.claimed ? "Claimed" : "Available", o.claimed ? "pos" : "accent")}
                    </div>
                    <span class="ha-ui-muted">
                      ${this._status?.store_labels?.[o.store] || o.store}${o.expires_at ? ` · Ends ${o.expires_at.slice(0, 10)}` : ""}
                    </span>
                    <div class="gf-actions">
                      ${!o.claimed && connectedStores.has(o.store)
                        ? html`<button class="ha-ui-btn primary" ?disabled=${this._busy} @click=${() => void this._claim(o.store)}>Claim</button>`
                        : nothing}
                      ${o.url
                        ? html`<a class="gf-link" href=${o.url} target="_blank" rel="noopener noreferrer">Open Store Page ↗</a>`
                        : nothing}
                    </div>
                  </div>
                `,
              )}
            </div>
          `}
    `;
  }

  private _renderStores() {
    const stores = this._status?.stores || [];
    return html`
      <div class="gf-grid">
        ${stores.map(
          (s) => html`
            <div class="ha-ui-card gf-card">
              <div class="gf-card-head">
                <h3 class="gf-card-title">${s.label || s.store}</h3>
                ${renderStatusPill(s.authenticated ? "Authenticated" : "Setup Required", s.authenticated ? "pos" : "warn")}
              </div>
              <div class="gf-acct-list">
                ${(s.accounts || []).map(
                  (a) => html`
                    <div class="gf-acct-row">
                      <span><strong>${a.label}</strong> (${a.claimed_count} claimed)</span>
                      <div class="gf-actions">
                        ${renderStatusPill(
                          a.authenticated ? "OK" : a.has_credentials ? "Expired" : "Unconfigured",
                          a.authenticated ? "pos" : "warn",
                        )}
                        <button
                          class="ha-ui-btn"
                          ?disabled=${this._busy}
                          @click=${() => void this._toggleAutoClaim(s.store, !a.auto_claim, a.account_id)}
                        >
                          Auto: ${a.auto_claim ? "ON" : "OFF"}
                        </button>
                        ${a.has_credentials
                          ? html`<button class="ha-ui-btn" ?disabled=${this._busy} @click=${() => void this._removeAccount(s.store, a.account_id)}>Disconnect</button>`
                          : nothing}
                      </div>
                    </div>
                  `,
                )}
              </div>
              <div class="gf-actions">
                <button class="ha-ui-btn primary" @click=${() => this._openAuthModal(s)}>
                  ${s.authenticated ? "+ Add / Reconnect Account" : "Connect Account"}
                </button>
                <button class="ha-ui-btn" ?disabled=${this._busy} @click=${() => void this._claim(s.store)}>
                  Claim Store
                </button>
              </div>
            </div>
          `,
        )}
      </div>
    `;
  }

  private _renderConfigAndAbout() {
    return html`
      <div class="ha-subtabs">
        <button class="ha-subtab ${this._cfgSubTab === "settings" ? "active" : ""}" @click=${() => { this._cfgSubTab = "settings"; }}>
          Integration Settings
        </button>
        <button class="ha-subtab ${this._cfgSubTab === "about" ? "active" : ""}" @click=${() => { this._cfgSubTab = "about"; }}>
          About & Docs
        </button>
      </div>
      ${this._cfgSubTab === "settings"
        ? renderConfigView(
            repoMeta.domain,
            this._cfgState,
            (name, value) => {
              this._cfgState = { ...this._cfgState, values: { ...this._cfgState.values, [name]: value } };
            },
            () => {
              const flowId = this._cfgState.flow?.flow_id;
              if (!flowId || !this.hass) return;
              this._cfgState = { ...this._cfgState, saving: true, error: "" };
              void submitIntegrationOptionsFlow(this.hass, flowId, this._cfgState.values)
                .then((step) => {
                  this._cfgState = {
                    ...this._cfgState,
                    flow: step,
                    saving: false,
                    savedMsg: step.type === "create_entry" ? "Settings saved." : "",
                  };
                  void this._loadStatus();
                })
                .catch((err: any) => {
                  this._cfgState = { ...this._cfgState, saving: false, error: err?.message || String(err) };
                });
            },
            (entryId) => {
              if (!this.hass) return;
              void loadIntegrationOptionsFlow(this.hass, repoMeta.domain, entryId).then((patch) => {
                this._cfgState = { ...this._cfgState, ...patch };
              });
            },
          )
        : renderAboutView(
            repoMeta,
            this._aboutState,
            (patch) => {
              this._aboutState = { ...this._aboutState, ...patch };
            },
            () => {
              if (!repoMeta.githubRepo) return;
              this._aboutState = { ...this._aboutState, issuesLoading: true };
              void fetchOpenGitHubIssues(repoMeta.githubRepo).then((issues) => {
                this._aboutState = { ...this._aboutState, issues, issuesLoading: false };
              });
            },
          )}
    `;
  }

  render() {
    const navItems: Array<HaNavItem<TabId>> = [
      { id: "overview", label: "Overview" },
      { id: "offers", label: "Offers" },
      { id: "stores", label: "Stores" },
    ];
    const modalCallbacks: AuthModalCallbacks = {
      onUpdate: (patch) => {
        this._auth = { ...this._auth, ...patch };
      },
      onClose: () => this._closeAuthModal(),
      onSubmitOAuth: () => void this._submitAuthPayload({ oauth_code: this._auth.oauthCode }),
      onLinkEpic: () => void this._submitAuthPayload({ use_epic_account: true }),
      onSteamQrStart: () => void this._startSteamQr(),
      onSteamCredentials: () => void this._startSteamCredentials(),
      onSteamGuardSubmit: () => void this._submitSteamGuard(),
      onSteamOnlineImport: () => void this._submitAuthPayload({ steam_online: true }),
      onSubmitPrime: () =>
        void this._submitAuthPayload({
          credentials: { email: this._auth.username, username: this._auth.username, password: this._auth.password, otp: this._auth.guardCode },
        }),
      onSubmitCookie: () => void this._submitAuthPayload({ credentials: { cookie: this._auth.cookie } }),
      onOpenSettings: () => {
        this._closeAuthModal();
        void this._openConfig();
      },
    };

    return html`
      ${renderHaTopBar({
        host: this,
        title: repoMeta.name || repoMeta.panelConfig?.title || "GamesFree",
        icon: GAMEPAD_ICON,
        actions: html`
          <button class="ha-ui-btn ha-desktop-action" ?disabled=${this._busy} @click=${() => void this._loadStatus()}>
            Refresh
          </button>
          <button class="ha-ui-btn primary ha-desktop-action" ?disabled=${this._busy} @click=${() => void this._claim(null)}>
            Claim All
          </button>
        `,
      })}
      <main class="ha-main">
        ${this._message ? html`<div class="gf-toast">${this._message}</div>` : nothing}
        ${this._tab === "overview" ? this._renderOverview() : nothing}
        ${this._tab === "offers" ? this._renderOffers() : nothing}
        ${this._tab === "stores" ? this._renderStores() : nothing}
        ${this._tab === "config" ? this._renderConfigAndAbout() : nothing}
      </main>
      ${renderHaNav(
        navItems,
        this._tab,
        (tab) => {
          this._tab = tab;
        },
        "GamesFree navigation",
        {
          active: this._tab === "config",
          label: "Settings & About",
          onClick: () => void this._openConfig(),
        },
      )}
      ${renderAuthModal(this._auth, this._status, modalCallbacks)}
    `;
  }
}
