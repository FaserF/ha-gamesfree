export function renderAuthModal(panel, storeId, labels, statusInfo) {
  const esc = (s) => panel._escape(s);
  const label = labels[storeId] || storeId;
  const oauthUrls = statusInfo?.oauth_urls || {};
  const epicConfigured = Boolean(statusInfo?.epic_configured);
  const browserlessConfigured = Boolean(statusInfo?.browserless_configured);
  const steamOnlineAvailable = Boolean(statusInfo?.steam_online_available);
  const qr = panel._steamQrState || {};
  const cred = panel._steamCredState || {};
  const steamTab = panel._steamTab || "qr";

  let nativeBody = "";
  if (storeId === "steam") {
    nativeBody = `
      <div style="display:flex; gap:6px; flex-wrap:wrap; margin-bottom:8px;">
        <button type="button" class="${steamTab === "qr" ? "" : "secondary"} small" data-steam-tab="qr">QR Code (App)</button>
        <button type="button" class="${steamTab === "credentials" ? "" : "secondary"} small" data-steam-tab="credentials">Username & Password</button>
        ${steamOnlineAvailable ? `<button type="button" class="${steamTab === "steam_online" ? "" : "secondary"} small" data-steam-tab="steam_online">HA Steam Import</button>` : ""}
      </div>
      ${steamTab === "qr" ? `
        <div class="guide-box" style="text-align:center;">
          <p style="margin:0 0 8px;">Scan with the <strong>Steam Mobile App</strong> — no cookies or passwords needed.</p>
          ${qr.qr_svg_data_uri
            ? `<img src="${qr.qr_svg_data_uri}" alt="Steam QR Code" style="width:180px;height:180px;border-radius:8px;background:#fff;padding:6px;" />`
            : `<div class="meta">${esc(qr.statusText || "Generating QR code...")}</div>`}
          <div class="meta" style="margin-top:8px;" id="steam-qr-status">${esc(qr.statusText || "Waiting for scan...")}</div>
          <div style="margin-top:8px;">
            <button type="button" id="btn-steam-qr-refresh" class="secondary small">New QR Code</button>
          </div>
        </div>
      ` : ""}
      ${steamTab === "credentials" ? `
        <div class="guide-box">
          <label>Steam Username</label>
          <input id="auth-steam-user" type="text" value="${esc(cred.username || "")}" placeholder="Steam username" />
          <label>Password</label>
          <input id="auth-steam-pass" type="password" placeholder="Password" />
          ${cred.requiresGuard ? `
            <label>Steam Guard 2FA Code</label>
            <input id="auth-steam-guard" type="text" placeholder="ABCDE or confirm in Steam App" />
          ` : ""}
          <div style="margin-top:10px; display:flex; justify-content:flex-end;">
            <button type="button" id="btn-steam-cred-submit">${cred.requiresGuard ? "Submit 2FA & Connect" : "Sign In to Steam"}</button>
          </div>
        </div>
      ` : ""}
      ${steamTab === "steam_online" ? `
        <div class="guide-box">
          <p style="margin:0 0 10px;">Import your Steam Web API Key & Steam64 ID from the official Home Assistant Steam integration.</p>
          <button type="button" id="btn-steam-online-import">Import from HA Steam Integration</button>
        </div>
      ` : ""}
    `;
  } else if (storeId === "epic" || storeId === "gog") {
    const loginUrl = oauthUrls[storeId] || "#";
    const step2Hint = storeId === "epic"
      ? "Copy the shown authorizationCode (or entire JSON text) and paste it below:"
      : "After signing in (blank embed.gog.com page), copy the full URL from your browser address bar and paste it below:";
    nativeBody = `
      <div class="guide-box">
        <div style="margin-bottom:10px;">
          <strong>Step 1:</strong>
          <a href="${esc(loginUrl)}" target="_blank" rel="noopener" style="margin-left:6px; font-weight:600; color:var(--primary-color, #03a9f4);">
            Open ${esc(label)} Login ↗
          </a>
        </div>
        <div>
          <strong>Step 2:</strong> ${esc(step2Hint)}
          <input id="auth-oauth-code" type="text" placeholder="${storeId === "epic" ? "Paste authorizationCode or JSON..." : "Paste https://embed.gog.com/on_login_success?... or code"}" style="margin-top:6px;" />
        </div>
      </div>
    `;
  } else if (storeId === "unreal") {
    const loginUrl = oauthUrls.unreal || oauthUrls.epic || "#";
    nativeBody = `
      <div class="guide-box">
        ${epicConfigured ? `
          <div style="margin-bottom:12px;">
            <p style="margin:0 0 8px;">Fab / Unreal Engine uses your Epic Games account.</p>
            <button type="button" id="btn-unreal-epic-link">1-Click: Use Connected Epic Games Account</button>
          </div>
          <hr style="border:none; border-top:1px solid var(--divider-color,#333); margin:10px 0;" />
        ` : ""}
        <div style="margin-bottom:8px;">
          <strong>Or sign in separately:</strong>
          <a href="${esc(loginUrl)}" target="_blank" rel="noopener" style="margin-left:6px; color:var(--primary-color, #03a9f4);">Open Epic Login ↗</a>
        </div>
        <input id="auth-oauth-code" type="text" placeholder="Paste Epic authorizationCode or JSON..." />
      </div>
    `;
  } else if (storeId === "prime") {
    nativeBody = browserlessConfigured ? `
      <div class="guide-box">
        <p style="margin:0 0 8px;">Sign in via your configured Browserless service:</p>
        <label>Amazon Email</label>
        <input id="auth-email" type="email" placeholder="user@example.com" />
        <label>Password</label>
        <input id="auth-password" type="password" placeholder="Password" />
        <label>2FA / OTP Code (optional)</label>
        <input id="auth-otp" type="text" placeholder="123456" />
      </div>
    ` : `
      <div class="banner" style="margin-bottom:8px;">
        <div>
          <strong>Browserless Required</strong><br/>
          <span class="meta">Amazon Prime Gaming has no public OAuth/QR login. Configure a Browserless URL in Integration Options to sign in, or use the Advanced Cookie fallback below.</span>
        </div>
      </div>
    `;
  }

  return `
    <div class="modal-backdrop">
      <div class="modal">
        <h3 style="margin:0;">Sign In: ${esc(label)}</h3>
        <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px;">
          <div>
            <label>Account ID</label>
            <input id="auth-account-id" type="text" value="default" placeholder="default" />
          </div>
          <div>
            <label>Account Label</label>
            <input id="auth-account-label" type="text" value="Primary" placeholder="Primary" />
          </div>
        </div>
        <label style="display:flex; align-items:center; gap:8px; margin:2px 0 6px;">
          <input id="auth-auto-claim" type="checkbox" style="width:auto;" />
          <span>Enable Auto-Claim (opt-in) for this account</span>
        </label>
        ${nativeBody}
        <details style="margin-top:4px;">
          <summary style="cursor:pointer; font-size:12px; opacity:0.8;">Advanced: Manual Cookie / Token Fallback</summary>
          <div style="margin-top:8px;">
            <label>Cookie Header</label>
            <textarea id="auth-cookie" rows="2" placeholder="Optional manual Cookie header..."></textarea>
            <label>Token (optional)</label>
            <input id="auth-token" type="password" placeholder="Optional token" />
          </div>
        </details>
        <div style="display:flex; justify-content:flex-end; gap:8px; margin-top:8px;">
          <button type="button" id="btn-auth-cancel" class="secondary">Cancel</button>
          ${storeId !== "steam" || steamTab !== "qr" ? `<button type="button" id="btn-auth-save">Connect & Validate</button>` : ""}
        </div>
      </div>
    </div>
  `;
}

export function bindAuthModalEvents(panel, storeId) {
  const root = panel.shadowRoot;
  const getMeta = () => ({
    accountId: root.getElementById("auth-account-id")?.value?.trim() || "default",
    accountLabel: root.getElementById("auth-account-label")?.value?.trim() || "Primary",
    autoClaim: Boolean(root.getElementById("auth-auto-claim")?.checked),
  });

  root.getElementById("btn-auth-cancel")?.addEventListener("click", () => {
    panel._closeAuthModal();
  });

  root.querySelectorAll("[data-steam-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      panel._steamTab = btn.getAttribute("data-steam-tab") || "qr";
      if (panel._steamTab === "qr") panel._startSteamQr();
      else panel._stopSteamQrPoll();
      panel._render();
    });
  });

  root.getElementById("btn-steam-qr-refresh")?.addEventListener("click", () => {
    panel._startSteamQr();
  });

  root.getElementById("btn-steam-online-import")?.addEventListener("click", () => {
    const { accountId, accountLabel, autoClaim } = getMeta();
    panel._saveAuth("steam", {}, accountId, accountLabel, autoClaim, { steam_online: true });
  });

  root.getElementById("btn-steam-cred-submit")?.addEventListener("click", () => {
    const { accountId, accountLabel, autoClaim } = getMeta();
    const username = root.getElementById("auth-steam-user")?.value?.trim() || "";
    const password = root.getElementById("auth-steam-pass")?.value || "";
    const guardCode = root.getElementById("auth-steam-guard")?.value?.trim() || "";
    panel._submitSteamCredentials(username, password, guardCode, accountId, accountLabel, autoClaim);
  });

  root.getElementById("btn-unreal-epic-link")?.addEventListener("click", () => {
    const { accountId, accountLabel, autoClaim } = getMeta();
    panel._saveAuth("unreal", {}, accountId, accountLabel, autoClaim, { use_epic_account: true });
  });

  root.getElementById("btn-auth-save")?.addEventListener("click", () => {
    const { accountId, accountLabel, autoClaim } = getMeta();
    const oauthCode = root.getElementById("auth-oauth-code")?.value?.trim() || "";
    const cookie = root.getElementById("auth-cookie")?.value?.trim() || "";
    const token = root.getElementById("auth-token")?.value?.trim() || "";
    const email = root.getElementById("auth-email")?.value?.trim() || "";
    const password = root.getElementById("auth-password")?.value || "";
    const otp = root.getElementById("auth-otp")?.value?.trim() || "";
    const creds = {};
    if (cookie) creds.cookie = cookie;
    if (token) creds.token = token;
    if (email) { creds.email = email; creds.username = email; }
    if (password) creds.password = password;
    if (otp) creds.otp = otp;
    const extra = oauthCode ? { oauth_code: oauthCode } : {};
    panel._saveAuth(storeId, creds, accountId, accountLabel, autoClaim, extra);
  });
}
