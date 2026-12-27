import { css } from "lit";

export const gamesFreePanelStyles = css`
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
;
