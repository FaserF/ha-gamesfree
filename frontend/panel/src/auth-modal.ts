import { html, nothing, type TemplateResult } from "lit";
import { renderDrawer, renderSegmentedControl, renderStatusPill } from "@faserf/ha-ui";
import type { AuthModalState, GamesFreeStatus } from "./types.ts";

export interface AuthModalCallbacks {
  onUpdate: (patch: Partial<AuthModalState>) => void;
  onClose: () => void;
  onSubmitOAuth: () => void;
  onLinkEpic: () => void;
  onSteamQrStart: () => void;
  onSteamCredentials: () => void;
  onSteamGuardSubmit: () => void;
  onSteamOnlineImport: () => void;
  onSubmitPrime: () => void;
  onSubmitCookie: () => void;
  onOpenSettings: () => void;
}

function renderMethodPills(
  options: Array<{ id: string; label: string }>,
  active: string,
  onSelect: (id: string) => void,
): TemplateResult {
  return renderSegmentedControl(options, active, onSelect, "Authentication method");
}

function renderAccountMeta(state: AuthModalState, cb: AuthModalCallbacks): TemplateResult {
  return html`
    <div class="gf-meta-grid">
      <div class="ha-cfg-field">
        <label class="ha-cfg-label">Account Label</label>
        <input
          class="ha-cfg-input"
          type="text"
          .value=${state.accountLabel}
          placeholder="Primary"
          @input=${(e: Event) => cb.onUpdate({ accountLabel: (e.target as HTMLInputElement).value })}
        />
      </div>
      <label class="gf-check-row">
        <input
          type="checkbox"
          .checked=${state.autoClaim}
          @change=${(e: Event) => cb.onUpdate({ autoClaim: (e.target as HTMLInputElement).checked })}
        />
        <span>Enable Auto-Claim for this account</span>
      </label>
    </div>
  `;
}

const EPIC_REDIRECT_DIRECT_URL =
  "https://www.epicgames.com/id/api/redirect?clientId=34a02cf8f4414e29b15921876da36f9a&responseType=code";

function detectEpicCode(raw: string): string {
  const text = raw.trim();
  if (!text) return "";
  const jsonMatch = text.match(/"(?:authorizationCode|code|exchangeCode)"\s*:\s*"([a-fA-F0-9]{32})"/);
  if (jsonMatch) return jsonMatch[1];
  const urlMatch = text.match(/code=([a-fA-F0-9]{32})/);
  if (urlMatch) return urlMatch[1];
  const hexMatch = text.match(/\b([a-fA-F0-9]{32})\b/);
  return hexMatch ? hexMatch[1] : "";
}

function renderOAuthBody(
  store: string,
  state: AuthModalState,
  status: GamesFreeStatus | null,
  cb: AuthModalCallbacks,
): TemplateResult {
  const loginUrl = status?.oauth_urls?.[store] || "";
  const isEpic = store === "epic" || store === "unreal";
  const detectedCode = isEpic ? detectEpicCode(state.oauthCode) : "";
  const step2Hint = isEpic
    ? "Paste the entire JSON response, redirect URL, or raw 32-char authorizationCode:"
    : "After redirect to the blank embed.gog.com page, copy the full URL from your address bar and paste it here:";

  return html`
    <div class="gf-step-box">
      <div class="gf-step-num">Step 1</div>
      <div class="gf-step-body">
        <p class="ha-ui-muted">Sign in with your ${state.label} account in a new browser tab.</p>
        <div class="gf-actions">
          ${loginUrl
            ? html`
                <a
                  class="ha-ui-btn primary"
                  href=${loginUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  @click=${(e: Event) => e.stopPropagation()}
                >
                  Open ${isEpic ? "Epic Games" : "GOG"} Login ↗
                </a>
              `
            : html`<span class="gf-banner warn">Login URL unavailable — refresh status and try again.</span>`}
          ${isEpic
            ? html`
                <a
                  class="ha-ui-btn"
                  href=${EPIC_REDIRECT_DIRECT_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                  @click=${(e: Event) => e.stopPropagation()}
                >
                  Already signed in? Get Code JSON ↗
                </a>
              `
            : nothing}
        </div>
      </div>
    </div>
    <div class="gf-step-box">
      <div class="gf-step-num">Step 2</div>
      <div class="gf-step-body">
        <p class="ha-ui-muted">${step2Hint}</p>
        <textarea
          class="ha-cfg-input"
          rows="3"
          .value=${state.oauthCode}
          placeholder=${isEpic ? '{"authorizationCode":"..."} or code=... or 32-char hex' : "https://embed.gog.com/on_login_success?code=..."}
          @input=${(e: Event) => cb.onUpdate({ oauthCode: (e.target as HTMLTextAreaElement).value })}
        ></textarea>
        ${isEpic && detectedCode
          ? html`<div class="gf-banner info"><span>${renderStatusPill("Code detected", "pos")} <code>${detectedCode.slice(0, 6)}…${detectedCode.slice(-4)}</code></span></div>`
          : nothing}
        <button
          type="button"
          class="ha-ui-btn primary"
          ?disabled=${state.busy || !state.oauthCode.trim()}
          @click=${(e: Event) => {
            e.stopPropagation();
            cb.onSubmitOAuth();
          }}
        >
          ${state.busy ? "Validating..." : `Connect ${state.label}`}
        </button>
      </div>
    </div>
  `;
}

function renderSteamBody(
  state: AuthModalState,
  status: GamesFreeStatus | null,
  cb: AuthModalCallbacks,
): TemplateResult {
  const methods = [
    { id: "qr", label: "QR Code (Recommended)" },
    { id: "credentials", label: "Password & Guard" },
    ...(status?.steam_online_available ? [{ id: "steam_online", label: "HA Steam Integration" }] : []),
    { id: "cookie", label: "Cookie" },
  ];

  return html`
    ${renderMethodPills(methods, state.method, (id) => {
      cb.onUpdate({ method: id, error: "", info: "" });
      if (id === "qr" && !state.steamQrImage) cb.onSteamQrStart();
    })}
    ${state.method === "qr"
      ? html`
          <div class="gf-qr-wrap">
            ${state.steamQrImage
              ? html`
                  <div class="gf-qr-card">
                    <img src=${state.steamQrImage} alt="Steam QR Code" class="gf-qr-img" />
                  </div>
                  <p class="ha-ui-muted" style="text-align:center">
                    Scan with the <strong>Steam Mobile App</strong> — login completes automatically.
                  </p>
                  <div class="gf-actions-center">
                    ${state.steamQrUrl
                      ? html`<a class="ha-ui-btn" href=${state.steamQrUrl} target="_blank" rel="noopener noreferrer">Open in Steam App ↗</a>`
                      : nothing}
                    <button type="button" class="ha-ui-btn" ?disabled=${state.busy} @click=${() => cb.onSteamQrStart()}>
                      Refresh QR
                    </button>
                  </div>
                `
              : html`
                  <p class="ha-ui-muted">Generating Steam QR code...</p>
                  <button type="button" class="ha-ui-btn primary" ?disabled=${state.busy} @click=${() => cb.onSteamQrStart()}>
                    Generate QR Code
                  </button>
                `}
          </div>
        `
      : nothing}
    ${state.method === "credentials"
      ? state.steamNeedGuard
        ? html`
            <div class="ha-cfg-field">
              <label class="ha-cfg-label">Steam Guard / Email 2FA Code</label>
              <input
                class="ha-cfg-input"
                type="text"
                .value=${state.guardCode}
                placeholder="5-character Steam Guard code"
                @input=${(e: Event) => cb.onUpdate({ guardCode: (e.target as HTMLInputElement).value })}
              />
            </div>
            <button
              type="button"
              class="ha-ui-btn primary"
              ?disabled=${state.busy || !state.guardCode.trim()}
              @click=${() => cb.onSteamGuardSubmit()}
            >
              ${state.busy ? "Verifying..." : "Submit Steam Guard Code"}
            </button>
          `
        : html`
            <div class="ha-cfg-field">
              <label class="ha-cfg-label">Steam Username</label>
              <input
                class="ha-cfg-input"
                type="text"
                .value=${state.username}
                @input=${(e: Event) => cb.onUpdate({ username: (e.target as HTMLInputElement).value })}
              />
            </div>
            <div class="ha-cfg-field">
              <label class="ha-cfg-label">Password</label>
              <input
                class="ha-cfg-input"
                type="password"
                .value=${state.password}
                @input=${(e: Event) => cb.onUpdate({ password: (e.target as HTMLInputElement).value })}
              />
            </div>
            <button
              type="button"
              class="ha-ui-btn primary"
              ?disabled=${state.busy || !state.username.trim() || !state.password}
              @click=${() => cb.onSteamCredentials()}
            >
              ${state.busy ? "Signing in..." : "Sign in to Steam"}
            </button>
          `
      : nothing}
    ${state.method === "steam_online"
      ? html`
          <p class="ha-ui-muted">Import API key & Steam ID directly from your configured Home Assistant Steam integration.</p>
          <button type="button" class="ha-ui-btn primary" ?disabled=${state.busy} @click=${() => cb.onSteamOnlineImport()}>
            ${state.busy ? "Importing..." : "Import Official Steam Account"}
          </button>
        `
      : nothing}
    ${state.method === "cookie" ? renderCookieFallback(state, cb, "steamLoginSecure=...; sessionid=...") : nothing}
  `;
}

function renderCookieFallback(state: AuthModalState, cb: AuthModalCallbacks, placeholder: string): TemplateResult {
  return html`
    <div class="ha-cfg-field">
      <label class="ha-cfg-label">Session Cookie Header</label>
      <textarea
        class="ha-cfg-input"
        rows="3"
        .value=${state.cookie}
        placeholder=${placeholder}
        @input=${(e: Event) => cb.onUpdate({ cookie: (e.target as HTMLTextAreaElement).value })}
      ></textarea>
    </div>
    <button
      type="button"
      class="ha-ui-btn primary"
      ?disabled=${state.busy || !state.cookie.trim()}
      @click=${() => cb.onSubmitCookie()}
    >
      ${state.busy ? "Validating..." : "Save Cookie Session"}
    </button>
  `;
}

export function renderAuthModal(
  state: AuthModalState,
  status: GamesFreeStatus | null,
  cb: AuthModalCallbacks,
): TemplateResult | typeof nothing {
  if (!state.open) return nothing;

  const store = state.store;
  const body = html`
    <div class="gf-modal-content">
      ${renderAccountMeta(state, cb)}
      ${store === "unreal"
        ? html`
            ${renderMethodPills(
              [
                { id: "cookie", label: "Fab Cookie (Recommended)" },
                { id: "epic_link", label: "Try Epic SSO" },
                { id: "oauth", label: "Separate Epic Login" },
              ],
              state.method,
              (id) => cb.onUpdate({ method: id, error: "", info: "" }),
            )}
            ${state.method === "cookie"
              ? html`
                  <div class="gf-banner info">
                    <span>
                      Fab rejects Epic Launcher OAuth tokens (HTTP 401). Sign in at
                      <a href="https://www.fab.com" target="_blank" rel="noopener noreferrer">fab.com ↗</a>,
                      open DevTools (<code>F12</code> → Network), and paste the <code>Cookie</code> request header.
                    </span>
                  </div>
                  ${renderCookieFallback(state, cb, "fab_sessionid=...; fab_csrftoken=...")}
                `
              : state.method === "epic_link"
                ? html`
                    <p class="ha-ui-muted">
                      Attempts a best-effort Epic Games SSO exchange for Fab.
                      ${status?.epic_configured ? "If Fab blocks it (401/403), use the Fab Cookie tab." : "Connect Epic Games Store first, or use the Fab Cookie tab."}
                    </p>
                    <button
                      type="button"
                      class="ha-ui-btn primary"
                      ?disabled=${state.busy || !status?.epic_configured}
                      @click=${() => cb.onLinkEpic()}
                    >
                      ${state.busy ? "Exchanging SSO..." : "Try Epic SSO Exchange"}
                    </button>
                  `
                : renderOAuthBody("unreal", state, status, cb)}
          `
        : nothing}
      ${store === "epic" || store === "gog" ? renderOAuthBody(store, state, status, cb) : nothing}
      ${store === "steam" ? renderSteamBody(state, status, cb) : nothing}
      ${store === "prime"
        ? html`
            ${status?.browserless_configured
              ? html`
                  <div class="ha-cfg-field">
                    <label class="ha-cfg-label">Amazon Email</label>
                    <input class="ha-cfg-input" type="email" .value=${state.username} @input=${(e: Event) => cb.onUpdate({ username: (e.target as HTMLInputElement).value })} />
                  </div>
                  <div class="ha-cfg-field">
                    <label class="ha-cfg-label">Password</label>
                    <input class="ha-cfg-input" type="password" .value=${state.password} @input=${(e: Event) => cb.onUpdate({ password: (e.target as HTMLInputElement).value })} />
                  </div>
                  <div class="ha-cfg-field">
                    <label class="ha-cfg-label">2FA OTP Code (Optional)</label>
                    <input class="ha-cfg-input" type="text" .value=${state.guardCode} @input=${(e: Event) => cb.onUpdate({ guardCode: (e.target as HTMLInputElement).value })} />
                  </div>
                  <button type="button" class="ha-ui-btn primary" ?disabled=${state.busy || !state.username.trim() || !state.password} @click=${() => cb.onSubmitPrime()}>
                    ${state.busy ? "Signing in..." : "Sign in via Browserless"}
                  </button>
                `
              : html`
                  <div class="gf-banner warn">
                    <strong>Browserless not configured.</strong> Amazon Prime Gaming login requires a Browserless URL in Integration Settings, or a manual session cookie below.
                    <button type="button" class="ha-ui-btn" style="margin-top:8px" @click=${() => cb.onOpenSettings()}>
                      Open Integration Settings
                    </button>
                  </div>
                  ${renderCookieFallback(state, cb, "session-id=...; ubid-main=...; at-main=...")}
                `}
          `
        : nothing}
      ${store === "epic" || store === "gog"
        ? html`
            <details class="gf-advanced">
              <summary>Advanced: Manual Cookie Header</summary>
              <div style="margin-top:10px">
                ${renderCookieFallback(state, cb, "Paste Cookie header...")}
              </div>
            </details>
          `
        : nothing}
      ${state.info ? html`<div class="gf-banner info">${renderStatusPill("Info", "accent")} <span>${state.info}</span></div>` : nothing}
      ${state.error ? html`<div class="gf-banner error">${renderStatusPill("Error", "neg")} <span>${state.error}</span></div>` : nothing}
    </div>
  `;

  return renderDrawer({
    open: state.open,
    title: `Connect ${state.label}`,
    onClose: cb.onClose,
    body,
    footer: html`<button type="button" class="ha-ui-btn" @click=${cb.onClose}>Close</button>`,
  });
}
