import { html, nothing, type TemplateResult } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import repoMeta from "virtual:ha-repo-meta";
import { HaPanelBase, type AutoOverviewSlots, type HaRepoMeta } from "@faserf/ha-ui";
import type { AuthModalCallbacks } from "./auth-modal.ts";
import { formatApiError } from "./helpers.ts";
import { startSteamCredentialsFlow, submitSteamGuardFlow } from "./steam-auth.ts";
import { renderGamesFreeCustom, renderGamesFreeHome, renderGamesFreeModal } from "./panel-views.ts";
import { gamesFreePanelStyles } from "./styles.ts";
import {
  createInitialAuthModalState,
  type AuthModalState,
  type CustomSubTab,
  type GamesFreeStatus,
  type StoreStatus,
  type TestAuthResult,
} from "./types.ts";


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
    gamesFreePanelStyles,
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

  private _steamAuthCtx() {
    return {
      api: <T>(p: string, m: string, b?: Record<string, unknown>) => this._api<T>(p, m, b),
      getAuth: () => this._auth,
      setAuth: (next: AuthModalState) => { this._auth = next; },
      startPoll: () => this._startSteamPoll(),
      pollOnce: () => this._pollSteamOnce(),
    };
  }

  private _startSteamCredentials(): Promise<void> { return startSteamCredentialsFlow(this._steamAuthCtx()); }
  private _submitSteamGuard(): Promise<void> { return submitSteamGuardFlow(this._steamAuthCtx()); }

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
    return renderGamesFreeHome({
      loading: this._loading, busy: this._busy, status: this._status,
      onClaim: (sid) => void this._claim(sid),
      onRefresh: () => void this._loadStatus(),
      onOpenOffers: () => { this._customSubTab = "offers"; this._tab = "custom"; },
      onMigrateAddon: () => void this._migrateAddon(),
      onOpenAuthModal: (s) => this._openAuthModal(s),
    });
  }

  protected override getOverviewSlots(): AutoOverviewSlots { return {}; }

  protected override renderCustomSection(): TemplateResult {
    return renderGamesFreeCustom({
      status: this._status, customSubTab: this._customSubTab, query: this._offerQuery,
      claimFilter: this._claimFilter, activeStore: this._activeStore,
      connectedOnly: this._connectedOnly, busy: this._busy,
      testingKey: this._testingKey, testResults: this._testResults,
      onSubTabChange: (t) => { this._customSubTab = t; },
      onQueryChange: (q) => { this._offerQuery = q; },
      onClaimFilterChange: (f) => { this._claimFilter = f; },
      onActiveStoreChange: (s) => { this._activeStore = s; },
      onToggleConnectedOnly: (next) => { this._connectedOnly = next; this._activeStore = "all"; },
      onClaimStore: (sid) => void this._claim(sid),
      onRefresh: () => void this._loadStatus(),
      onOpenAuth: (s, aid, lbl) => this._openAuthModal(s, aid, lbl),
      onToggleAutoClaim: (sid, en, aid) => void this._toggleAutoClaim(sid, en, aid),
      onRemoveAccount: (sid, aid) => void this._removeAccount(sid, aid),
      onTestAccount: (sid, aid) => void this._testAccount(sid, aid),
    });
  }

  override render(): TemplateResult {
    const modalCallbacks: AuthModalCallbacks = {
      onUpdate: (patch) => { this._auth = { ...this._auth, ...patch }; },
      onClose: () => this._closeAuthModal(),
      onSubmitOAuth: () => void this._submitAuthPayload({ oauth_code: this._auth.oauthCode }),
      onLinkEpic: () => void this._submitAuthPayload({ use_epic_account: true }),
      onSteamQrStart: () => void this._startSteamQr(),
      onSteamCredentials: () => void this._startSteamCredentials(),
      onSteamGuardSubmit: () => void this._submitSteamGuard(),
      onSteamOnlineImport: () => void this._submitAuthPayload({ steam_online: true }),
      onSubmitPrime: () => void this._submitAuthPayload({
        credentials: { email: this._auth.username, username: this._auth.username, password: this._auth.password, otp: this._auth.guardCode },
      }),
      onSubmitCookie: () => void this._submitAuthPayload({ credentials: { cookie: this._auth.cookie } }),
      onOpenSettings: () => { this._closeAuthModal(); this._openSystem("config"); },
    };
    return html`${super.render()}${renderGamesFreeModal(this._auth, this._status, modalCallbacks)}`;
  }
}
