import { html, nothing, type TemplateResult } from "lit";
import { renderStatusPill } from "@faserf/ha-ui";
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

const STORE_BADGE_META: Record<string, { code: string; color: string }> = {
  epic: { code: "EG", color: "#3b82f6" },
  prime: { code: "PG", color: "#8b5cf6" },
  gog: { code: "GO", color: "#a855f7" },
  steam: { code: "ST", color: "#0ea5e9" },
  unreal: { code: "FB", color: "#14b8a6" },
};

function renderStoreMonogram(storeId: string): TemplateResult {
  const meta = STORE_BADGE_META[storeId] || {
    code: storeId.slice(0, 2).toUpperCase(),
    color: "var(--accent)",
  };
  return html`
    <span class="gf-monogram" style=${`--gf-store-color:${meta.color}`} aria-hidden="true">
      ${meta.code}
    </span>
  `;
}

function storePill(s: StoreStatus): TemplateResult {
  if (s.authenticated) {
    return s.can_claim === false
      ? renderStatusPill("Read-Only", "warn")
      : renderStatusPill("Connected", "pos");
  }
  return renderStatusPill("Setup", "warn");
}

export function renderStoreSummaryGrid(
  status: GamesFreeStatus | null,
  busy: boolean,
  onOpenAuth: (store: StoreStatus) => void,
  onClaimStore: (store: string) => void,
): TemplateResult {
  const stores = status?.stores || [];
  return html`
    <div class="gf-store-grid">
      ${stores.map(
        (s) => html`
          <article class="ha-glass-card interactive gf-store-card">
            <div class="gf-store-top">
              <div class="gf-title-row">
                ${renderStoreMonogram(s.store)}
                <div class="gf-store-title-meta">
                  <h3 class="gf-card-title">${s.label || s.store}</h3>
                  <span class="gf-store-sub">
                    ${s.unclaimed_count ?? 0} free · ${s.claimed_count ?? 0} claimed${s.auth_mode ? ` · ${s.auth_mode}` : ""}
                  </span>
                </div>
              </div>
              ${storePill(s)}
            </div>
            ${s.error || s.auth_error
              ? html`
                  <div class="gf-banner ${s.error ? "error" : "warn"}">
                    <span>${s.error || s.auth_error}</span>
                  </div>
                `
              : nothing}
            <div class="gf-store-actions">
              <button
                type="button"
                class="ha-ui-btn primary gf-btn-grow"
                @click=${(e: Event) => {
                  e.preventDefault();
                  e.stopPropagation();
                  onOpenAuth(s);
                }}
              >
                ${s.authenticated ? "Manage" : "Connect"}
              </button>
              <button
                type="button"
                class="ha-ui-btn"
                ?disabled=${busy}
                @click=${(e: Event) => {
                  e.preventDefault();
                  e.stopPropagation();
                  onClaimStore(s.store);
                }}
              >
                Claim
              </button>
            </div>
          </article>
        `,
      )}
    </div>
  `;
}

export function renderStoresAccountsView(opts: StoresViewOptions): TemplateResult {
  const stores = opts.status?.stores || [];
  return html`
    <div class="gf-store-grid">
      ${stores.map(
        (s) => html`
          <article class="ha-glass-card interactive gf-store-card">
            <div class="gf-store-top">
              <div class="gf-title-row">
                ${renderStoreMonogram(s.store)}
                <div class="gf-store-title-meta">
                  <h3 class="gf-card-title">${s.label || s.store}</h3>
                  <span class="gf-store-sub">
                    ${(s.accounts || []).length} account${(s.accounts || []).length === 1 ? "" : "s"}${s.auth_mode ? ` · ${s.auth_mode}` : ""}
                  </span>
                </div>
              </div>
              ${storePill(s)}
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
                      <span class="gf-store-sub">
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
            <div class="gf-store-actions">
              <button
                type="button"
                class="ha-ui-btn primary gf-btn-grow"
                @click=${(e: Event) => {
                  e.preventDefault();
                  e.stopPropagation();
                  opts.onOpenAuth(s);
                }}
              >
                ${s.authenticated ? "+ Add / Reconnect" : "Connect Account"}
              </button>
              <button
                type="button"
                class="ha-ui-btn"
                ?disabled=${opts.busy}
                @click=${() => opts.onClaimStore(s.store)}
              >
                Claim
              </button>
            </div>
          </article>
        `,
      )}
    </div>
  `;
}
