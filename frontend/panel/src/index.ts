import { css, html, nothing, type TemplateResult } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import repoMeta from "virtual:ha-repo-meta";
import {
  HaPanelBase,
  renderHeroCard,
  renderSegmentedControl,
  renderSkeletonCards,
  renderStatusPill,
  type AutoOverviewSlots,
  type HaRepoMeta,
} from "@faserf/ha-ui";
import { renderAuthModal, type AuthModalCallbacks } from "./auth-modal.ts";
import { renderOffersView } from "./offers-view.ts";
import { renderStoresAccountsView, renderStoreSummaryGrid } from "./stores-view.ts";
import {
  createInitialAuthModalState,
  type AuthModalState,
  type CustomSubTab,
  type GamesFreeStatus,
  type StoreStatus,
  type TestAuthResult,
} from "./types.ts";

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
export class GamesFreePanel extends HaPanelBase {
  @property({ attribute: false }) public route?: { path?: string; prefix?: string };
  @state() private _status: GamesFreeStatus | null = null;
  @state() private _loading = true;
  @state() private _busy = false;
  @state() private _customSubTab: CustomSubTab = "offers";
  @state() private _offerQuery = "";
  @state() private _activeStore = "all";
  @state() private _claimFilter: "unclaimed" | "all" | "claimed" = "unclaimed";
  @state() private _connectedOnly: boolean | null = null;
  @state() private _testingKey = "";
  @state() private _testResults: Record<string, TestAuthResult> = {};
  @state() private _auth: AuthModalState = createInitialAuthModalState();

  private _pollTimer: number | null = null;
  private _onGamesFreeLocationChanged = (): void => {
    this._syncRouteFromUrl();
  };

  protected get repoMeta(): HaRepoMeta {
    return {
      ...repoMeta,
      panelConfig: {
        ...repoMeta.panelConfig,
        title: repoMeta.name || repoMeta.panelConfig?.title || "GamesFree",
        customSubpage: {
          id: "games",
          enabled: true,
          label: "Games & Accounts",
        },
      },
    };
  }

  static styles = [
    ...HaPanelBase.baseStyles,
    css`
      .ha-content {
        padding-bottom: calc(112px + env(safe-area-inset-bottom, 0px)) !important;
      }
      .gf-store-grid {
        display: grid;
        grid-template-columns: 1fr;
        gap: 12px;
        margin-top: 14px;
      }
      @media (min-width: 720px) {
        .gf-store-grid {
          grid-template-columns: repeat(2, minmax(0, 1fr));
        }
      }
      .gf-store-card {
        display: flex;
        flex-direction: column;
        gap: 12px;
        margin-bottom: 0 !important;
        padding: 14px 16px;
      }
      .gf-store-top {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
      }
      .gf-monogram {
        width: 38px;
        height: 38px;
        border-radius: 11px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        font-size: 0.78rem;
        font-weight: 800;
        letter-spacing: 0.04em;
        color: var(--faserf-on-accent, white);
        background: linear-gradient(
          135deg,
          var(--gf-store-color, var(--faserf-accent, var(--accent))),
          color-mix(in srgb, var(--gf-store-color, var(--faserf-accent, var(--accent))) 62%, black)
        );
        box-shadow: 0 4px 12px color-mix(in srgb, var(--gf-store-color, var(--faserf-accent, var(--accent))) 32%, transparent);
        flex-shrink: 0;
      }
      .gf-monogram-epic { --gf-store-color: var(--faserf-accent, var(--accent)); }
      .gf-monogram-prime { --gf-store-color: var(--faserf-info, var(--accent)); }
      .gf-monogram-gog { --gf-store-color: var(--faserf-accent-hover, var(--accent)); }
      .gf-monogram-steam { --gf-store-color: var(--faserf-ok, var(--accent)); }
      .gf-monogram-unreal { --gf-store-color: var(--faserf-warn, var(--accent)); }
      .gf-monogram-default { --gf-store-color: var(--faserf-accent, var(--accent)); }
      .gf-full-width { width: 100%; }
      .gf-text-center { text-align: center; }
      .gf-mt-sm { margin-top: 8px; }
      .gf-mt-md { margin-top: 10px; }
      .gf-store-title-meta {
        display: flex;
        flex-direction: column;
        gap: 2px;
        min-width: 0;
      }
      .gf-store-sub {
        font-size: 0.79rem;
        color: var(--muted);
      }
      .gf-store-actions {
        display: flex;
        align-items: center;
        gap: 8px;
      }
      .gf-btn-grow {
        flex: 1 1 auto;
      }
      .gf-offer-grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
        gap: 12px;
        margin-top: 12px;
      }
      .gf-offer-card {
        display: flex;
        flex-direction: column;
        padding: 0 !important;
        margin-bottom: 0 !important;
        overflow: hidden;
      }
      .gf-cover-wrap {
        width: 100%;
        aspect-ratio: 16 / 9;
        overflow: hidden;
        background: var(--surface-2);
      }
      .gf-cover-img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        display: block;
      }
      .gf-offer-body {
        display: flex;
        flex-direction: column;
        gap: 8px;
        padding: 12px 14px 14px;
      }
      .gf-offer-title {
        font-size: 0.96rem;
        line-height: 1.3;
      }
      .gf-card-head {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
      }
      .gf-title-row {
        display: flex;
        align-items: center;
        gap: 10px;
        min-width: 0;
      }
      .gf-card-title {
        margin: 0;
        font-size: 0.98rem;
        font-weight: 700;
        line-height: 1.25;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
      .gf-toolbar {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
        flex-wrap: wrap;
        margin-bottom: 12px;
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
        gap: 10px;
        padding-top: 10px;
        border-top: 1px solid var(--ha-ui-glass-border, var(--border));
      }
      .gf-acct-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        flex-wrap: wrap;
        font-size: 0.84rem;
      }
      .gf-acct-info {
        display: flex;
        flex-direction: column;
        gap: 2px;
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
        color: var(--faserf-on-accent, var(--accent-fg, white));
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
        background: var(--faserf-qr-bg, white);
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
        padding: 8px 10px;
        border-radius: 10px;
        font-size: 0.8rem;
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
    `,
  ];

  public override connectedCallback(): void {
    super.connectedCallback();
    this._syncRouteFromUrl();
    if (typeof window !== "undefined") {
      window.addEventListener("location-changed", this._onGamesFreeLocationChanged);
      window.addEventListener("popstate", this._onGamesFreeLocationChanged);
    }
  }

  public override disconnectedCallback(): void {
    this._stopPolling();
    if (typeof window !== "undefined") {
      window.removeEventListener("location-changed", this._onGamesFreeLocationChanged);
      window.removeEventListener("popstate", this._onGamesFreeLocationChanged);
    }
    super.disconnectedCallback();
  }

  private _syncRouteFromUrl(): void {
    if (typeof window === "undefined") return;
    const params = new URLSearchParams(window.location.search);
    const entryId = params.get("config_entry") || undefined;
    const path = this.route?.path || window.location.pathname || "";
    const tab = (params.get("tab") || params.get("view") || "").toLowerCase();
    if (entryId || tab === "settings" || tab === "config" || /\/(settings|config)\/?$/i.test(path)) {
      this._openSystem("config", entryId);
    }
  }

  public override willUpdate(changed: Map<string, unknown>): void {
    super.willUpdate(changed);
    if (changed.has("route") && changed.get("route") !== undefined) {
      this._syncRouteFromUrl();
    }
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
      this.showToast(`Failed to load status: ${formatApiError(err)}`, 4500);
    } finally {
      this._loading = false;
    }
  }

  private async _claim(store: string | null = null): Promise<void> {
    this._busy = true;
    this.showToast(store ? `Claiming free games on ${store}...` : "Claiming all free games...");
    try {
      const res = await this._api<{ results?: Array<{ success?: boolean; title?: string; message?: string }> }>(
        "/api/gamesfree/claim",
        "POST",
        store ? { store } : {},
      );
      const results = res?.results || [];
      const ok = results.filter((r) => r.success).length;
      const firstErr = results.find((r) => !r.success && r.message);
      this.showToast(
        results.length
          ? ok < results.length && firstErr
            ? `Processed ${results.length} offer(s): ${ok} claimed. ${firstErr.title ? `${firstErr.title}: ` : ""}${firstErr.message}`
            : `Processed ${results.length} offer(s): ${ok} claimed.`
          : "No claimable unclaimed offers found.",
        firstErr ? 6500 : 4000,
      );
      await this._loadStatus();
    } catch (err: unknown) {
      this.showToast(`Claim failed: ${formatApiError(err)}`, 4500);
    } finally {
      this._busy = false;
    }
  }

  private async _toggleAutoClaim(
    store: string,
    enabled: boolean,
    accountId = "default",
  ): Promise<void> {
    this._busy = true;
    try {
      await this._api("/api/gamesfree/auto_claim", "POST", {
        store,
        account_id: accountId,
        enabled,
      });
      this.showToast(`Auto-claim ${enabled ? "enabled" : "disabled"} for ${store}.`);
      await this._loadStatus();
    } catch (err: unknown) {
      this.showToast(`Update failed: ${formatApiError(err)}`, 4500);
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
      this.showToast(`Disconnected ${accountId} from ${store}.`);
      await this._loadStatus();
    } catch (err: unknown) {
      this.showToast(`Disconnect failed: ${formatApiError(err)}`, 4500);
    } finally {
      this._busy = false;
    }
  }

  private async _testAccount(store: string, accountId: string): Promise<void> {
    const key = `${store}:${accountId}`;
    this._testingKey = key;
    try {
      const res = await this._api<TestAuthResult>("/api/gamesfree/auth/test", "POST", {
        store,
        account_id: accountId,
      });
      if (res) {
        this._testResults = { ...this._testResults, [key]: res };
        this.showToast(res.ok ? `${store} connection OK.` : res.error || "Connection failed.", 4000);
      }
    } catch (err: unknown) {
      const failed: TestAuthResult = {
        ok: false,
        store,
        account_id: accountId,
        error: formatApiError(err),
      };
      this._testResults = { ...this._testResults, [key]: failed };
    } finally {
      this._testingKey = "";
    }
  }

  private async _migrateAddon(): Promise<void> {
    this._busy = true;
    try {
      const res = await this._api<{ imported?: boolean; slug?: string }>(
        "/api/gamesfree/migrate",
        "POST",
        {},
      );
      this.showToast(
        res?.imported
          ? `Migrated from ${res.slug || "legacy add-on"}.`
          : "No legacy add-on data found.",
      );
      await this._loadStatus();
    } catch (err: unknown) {
      this.showToast(`Migration failed: ${formatApiError(err)}`, 4500);
    } finally {
      this._busy = false;
    }
  }

  private _openAuthModal(
    store: StoreStatus,
    accountId = "default",
    accountLabel = "Primary",
  ): void {
    this._stopPolling();
    const sid = store.store;
    const defaultMethod =
      sid === "steam"
        ? "qr"
        : sid === "unreal"
          ? "cookie"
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
        this.showToast(`${this._auth.label} connected successfully.`);
        this._closeAuthModal();
        await this._loadStatus();
        return;
      }
      this._auth = {
        ...this._auth,
        busy: false,
        error: res?.error || "Authentication failed. Please check your credentials.",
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
        qr_image_url?: string;
        error?: string;
      }>("/api/gamesfree/auth/steam/qr", "POST", {});
      if (!res?.client_id || !res?.request_id) {
        this._auth = {
          ...this._auth,
          busy: false,
          info: "",
          error: res?.error || "Failed to start Steam QR.",
        };
        return;
      }
      this._auth = {
        ...this._auth,
        busy: false,
        info: "Waiting for confirmation in Steam Mobile App...",
        steamClientId: res.client_id,
        steamRequestId: res.request_id,
        steamQrUrl: res.challenge_url || "",
        steamQrImage: res.qr_image_url || res.qr_svg_data_uri || "",
      };
      this._startSteamPoll();
    } catch (err: unknown) {
      this._auth = {
        ...this._auth,
        busy: false,
        info: "",
        error: `Steam QR failed: ${formatApiError(err)}`,
      };
    }
  }

  private _startSteamPoll(): void {
    this._stopPolling();
    this._pollTimer = window.setInterval(() => void this._pollSteamOnce(), 2500);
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
        this.showToast(
          res.authenticated
            ? `Steam connected (${res.username || "Primary"}).`
            : "Steam session saved; verification pending.",
        );
        this._closeAuthModal();
        await this._loadStatus();
      } else if (res?.status === "expired") {
        this._stopPolling();
        this._auth = {
          ...this._auth,
          info: "",
          error: "QR session expired. Click Refresh QR to try again.",
        };
      }
    } catch {
      // Transient polling error; retry on next tick.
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
        this._auth = {
          ...this._auth,
          busy: false,
          info: "",
          error: res?.error || "Steam login failed.",
        };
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
        this._auth = {
          ...this._auth,
          busy: false,
          info: "",
          error: res?.error || "Invalid Steam Guard code.",
        };
        return;
      }
      this._auth = { ...this._auth, busy: false, info: "Code accepted, completing login..." };
      await this._pollSteamOnce();
    } catch (err: unknown) {
      this._auth = { ...this._auth, busy: false, info: "", error: formatApiError(err) };
    }
  }

  protected override firstUpdated(): void {
    // Swap the generic '+' SVG inside HaPanelBase topbar with the GamesFree gamepad icon
    // without touching Lit's ChildPart comment markers.
    const oldSvg = this.shadowRoot?.querySelector(".ha-topbar-icon svg");
    if (oldSvg) {
      oldSvg.setAttribute("viewBox", "0 0 24 24");
      oldSvg.setAttribute("fill", "currentColor");
      oldSvg.removeAttribute("stroke");
      oldSvg.removeAttribute("stroke-width");
      oldSvg.innerHTML =
        '<path d="M7.97 16L5 19c-.74.74-2 .22-2-.83V10c0-3.31 2.69-6 6-6h6c3.31 0 6 2.69 6 6v8.17c0 1.05-1.26 1.57-2 .83l-2.97-3H7.97zM7 9v2h2v2h2v-2h2V9h-2V7H9v2H7zm9.5 1a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3zm2-2a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3z"/>';
    }
    this._syncNavHighlight();
  }

  protected override updated(changed: Map<string, unknown>): void {
    super.updated(changed);
    this._syncNavHighlight();
  }

  private _syncNavHighlight(): void {
    // On older @faserf/ha-ui builds, Overview stays marked active while Settings is open.
    if (this._tab === "system") {
      this.shadowRoot?.querySelectorAll(".ha-nav-strip button.active").forEach((btn) => {
        btn.classList.remove("active");
        btn.setAttribute("aria-current", "false");
      });
    }
  }

  protected override renderHomeSection(): TemplateResult | typeof nothing {
    if (this._loading) return renderSkeletonCards(3, 110);
    const stores = this._status?.stores || [];
    const offers = this._status?.offers || [];
    const unclaimed = offers.filter((o) => !o.claimed).length;
    const authCount = stores.filter((s) => s.authenticated).length;

    return html`
      ${renderHeroCard({
        eyebrow: "Free Games Overview",
        value: `${unclaimed} Free Game${unclaimed === 1 ? "" : "s"} Available`,
        subtitle: `${authCount} of ${stores.length} stores connected · Schedule: ${this._status?.cron_schedule || "10 17 * * 4"}`,
        badge: renderStatusPill(
          this._status?.auto_claim ? "Auto-Claim ON" : "Manual",
          this._status?.auto_claim ? "pos" : "neutral",
        ),
        actions: html`
          <button
            type="button"
            class="ha-ui-btn primary"
            ?disabled=${this._busy}
            @click=${(e: Event) => {
              e.stopPropagation();
              void this._claim(null);
            }}
          >
            Claim All
          </button>
          <button
            type="button"
            class="ha-ui-btn"
            ?disabled=${this._busy}
            @click=${(e: Event) => {
              e.stopPropagation();
              void this._loadStatus();
            }}
          >
            Refresh
          </button>
          <button
            type="button"
            class="ha-ui-btn"
            @click=${(e: Event) => {
              e.stopPropagation();
              this._customSubTab = "offers";
              this._tab = "custom";
            }}
          >
            Offers
          </button>
          ${this._status?.legacy_addon_detected
            ? html`
                <button
                  type="button"
                  class="ha-ui-btn"
                  ?disabled=${this._busy}
                  @click=${() => void this._migrateAddon()}
                >
                  Migrate Legacy Add-on
                </button>
              `
            : nothing}
        `,
      })}
      ${renderStoreSummaryGrid(
        this._status,
        this._busy,
        (s) => this._openAuthModal(s),
        (sid) => void this._claim(sid),
      )}
    `;
  }

  protected override getOverviewSlots(): AutoOverviewSlots {
    return {};
  }

  protected override renderCustomSection(): TemplateResult {
    return html`
      <div class="gf-toolbar">
        ${renderSegmentedControl(
          [
            { id: "offers", label: "Free Offers" },
            { id: "accounts", label: "Stores & Accounts" },
          ],
          this._customSubTab,
          (id) => {
            this._customSubTab = id as CustomSubTab;
          },
          "GamesFree section",
        )}
      </div>
      ${this._customSubTab === "offers"
        ? renderOffersView({
            status: this._status,
            query: this._offerQuery,
            claimFilter: this._claimFilter,
            activeStore: this._activeStore,
            connectedOnly: this._connectedOnly,
            busy: this._busy,
            onQueryChange: (q) => {
              this._offerQuery = q;
            },
            onClaimFilterChange: (f) => {
              this._claimFilter = f;
            },
            onActiveStoreChange: (s) => {
              this._activeStore = s;
            },
            onToggleConnectedOnly: (next) => {
              this._connectedOnly = next;
              this._activeStore = "all";
            },
            onClaimStore: (sid) => void this._claim(sid),
            onRefresh: () => void this._loadStatus(),
          })
        : renderStoresAccountsView({
            status: this._status,
            busy: this._busy,
            testingKey: this._testingKey,
            testResults: this._testResults,
            onOpenAuth: (s, aid, lbl) => this._openAuthModal(s, aid, lbl),
            onClaimStore: (sid) => void this._claim(sid),
            onToggleAutoClaim: (sid, en, aid) => void this._toggleAutoClaim(sid, en, aid),
            onRemoveAccount: (sid, aid) => void this._removeAccount(sid, aid),
            onTestAccount: (sid, aid) => void this._testAccount(sid, aid),
          })}
    `;
  }

  override render(): TemplateResult {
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
          credentials: {
            email: this._auth.username,
            username: this._auth.username,
            password: this._auth.password,
            otp: this._auth.guardCode,
          },
        }),
      onSubmitCookie: () =>
        void this._submitAuthPayload({ credentials: { cookie: this._auth.cookie } }),
      onOpenSettings: () => {
        this._closeAuthModal();
        this._openSystem("config");
      },
    };
    return html`
      ${super.render()}
      ${renderAuthModal(this._auth, this._status, modalCallbacks)}
    `;
  }
}
