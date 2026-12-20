import { html, nothing, type TemplateResult } from "lit";
import { renderConnectionPulse, renderStatusPill } from "@faserf/ha-ui";
import type { GamesFreeStatus, StoreStatus, TestAuthResult } from "./types.ts";

export interface StoresViewOptions {
  status: GamesFreeStatus | null;
  busy: boolean;
  testingKey: string;
  testResults: Record<string, TestAuthResult>;
  onOpenAuth: (store: StoreStatus, accountId?: string, accountLabel?: string) => void;
  onClaimStore: (store: string) => void;
  onToggleAutoClaim: (store: string, enabled: boolean, accountId: string) => void;
  onRemoveAccount: (store: string, accountId: string) => void;
  onTestAccount: (store: string, accountId: string) => void;
}

export function renderStoreSummaryGrid(
  status: GamesFreeStatus | null,
  busy: boolean,
  onOpenAuth: (store: StoreStatus) => void,
  onClaimStore: (store: string) => void,
): TemplateResult {
  const stores = status?.stores || [];
  return html`
    <div class="gf-grid" style="margin-top:14px">
      ${stores.map(
        (s) => html`
          <div class="ha-ui-card gf-card">
            <div class="gf-card-head">
              <div class="gf-title-row">
                ${renderConnectionPulse(Boolean(s.authenticated))}
                <h3 class="gf-card-title">${s.label || s.store}</h3>
              </div>
              ${renderStatusPill(
                s.authenticated
                  ? s.can_claim === false
                    ? "Read-Only"
                    : "Connected"
                  : "Setup Required",
                s.authenticated ? (s.can_claim === false ? "warn" : "pos") : "warn",
              )}
            </div>
            <p class="ha-ui-muted">
              ${s.unclaimed_count ?? 0} available · ${s.claimed_count ?? 0} claimed
              ${s.auth_mode ? ` · ${s.auth_mode}` : ""}
            </p>
            ${s.error || s.auth_error
              ? html`
                  <div class="gf-banner ${s.error ? "error" : "warn"}">
                    <span>${s.error || s.auth_error}</span>
                  </div>
                `
              : nothing}
            <div class="gf-actions">
              <button
                type="button"
                class="ha-ui-btn primary"
                @click=${() => onOpenAuth(s)}
              >
                ${s.authenticated ? "Manage" : "Connect"}
              </button>
              <button
                type="button"
                class="ha-ui-btn"
                ?disabled=${busy}
                @click=${() => onClaimStore(s.store)}
              >
                Claim
              </button>
            </div>
          </div>
        `,
      )}
    </div>
  `;
}

export function renderStoresAccountsView(opts: StoresViewOptions): TemplateResult {
  const stores = opts.status?.stores || [];
  return html`
    <div class="gf-grid">
      ${stores.map(
        (s) => html`
          <div class="ha-ui-card gf-card">
            <div class="gf-card-head">
              <div class="gf-title-row">
                ${renderConnectionPulse(Boolean(s.authenticated))}
                <h3 class="gf-card-title">${s.label || s.store}</h3>
              </div>
              ${renderStatusPill(
                s.authenticated
                  ? s.can_claim === false
                    ? "Read-Only"
                    : "Authenticated"
                  : "Setup Required",
                s.authenticated ? (s.can_claim === false ? "warn" : "pos") : "warn",
              )}
            </div>
            ${s.error || s.auth_error
              ? html`
                  <div class="gf-banner ${s.error ? "error" : "warn"}">
                    <span>${s.error || s.auth_error}</span>
                  </div>
                `
              : nothing}
            <div class="gf-acct-list">
              ${(s.accounts || []).map((a) => {
                const key = `${s.store}:${a.account_id}`;
                const tr = opts.testResults[key];
                const isTesting = opts.testingKey === key;
                return html`
                  <div class="gf-acct-row">
                    <div class="gf-acct-info">
                      <strong>${a.label}</strong>
                      <span class="ha-ui-muted">
                        ${a.claimed_count} claimed${a.auth_mode ? ` · ${a.auth_mode}` : ""}
                      </span>
                    </div>
                    <div class="gf-actions">
                      ${renderStatusPill(
                        a.authenticated
                          ? a.can_claim === false
                            ? "API Key Only"
                            : "OK"
                          : a.has_credentials
                            ? "Expired"
                            : "Unconfigured",
                        a.authenticated ? (a.can_claim === false ? "warn" : "pos") : "warn",
                      )}
                      <button
                        type="button"
                        class="ha-ui-btn"
                        ?disabled=${opts.busy || isTesting || !a.has_credentials}
                        @click=${() => opts.onTestAccount(s.store, a.account_id)}
                      >
                        ${isTesting ? "Testing..." : "Test"}
                      </button>
                      <button
                        type="button"
                        class="ha-ui-btn"
                        ?disabled=${opts.busy}
                        @click=${() =>
                          opts.onToggleAutoClaim(s.store, !a.auto_claim, a.account_id)}
                      >
                        Auto: ${a.auto_claim ? "ON" : "OFF"}
                      </button>
                      ${a.has_credentials
                        ? html`
                            <button
                              type="button"
                              class="ha-ui-btn"
                              ?disabled=${opts.busy}
                              @click=${() => opts.onRemoveAccount(s.store, a.account_id)}
                            >
                              Disconnect
                            </button>
                          `
                        : nothing}
                    </div>
                    ${tr || a.error
                      ? html`
                          <div
                            class="gf-banner ${tr
                              ? tr.ok
                                ? "info"
                                : "error"
                              : "warn"}"
                            style="width:100%"
                          >
                            <span>
                              ${tr
                                ? tr.ok
                                  ? `Connection OK (${tr.auth_mode || "verified"}${tr.username ? ` · ${tr.username}` : ""}${tr.can_claim === false ? " · read-only" : ""})`
                                  : tr.error || "Connection failed"
                                : a.error}
                            </span>
                          </div>
                        `
                      : nothing}
                  </div>
                `;
              })}
            </div>
            <div class="gf-actions">
              <button
                type="button"
                class="ha-ui-btn primary"
                @click=${() => opts.onOpenAuth(s)}
              >
                ${s.authenticated ? "+ Add / Reconnect Account" : "Connect Account"}
              </button>
              <button
                type="button"
                class="ha-ui-btn"
                ?disabled=${opts.busy}
                @click=${() => opts.onClaimStore(s.store)}
              >
                Claim Store
              </button>
            </div>
          </div>
        `,
      )}
    </div>
  `;
}
