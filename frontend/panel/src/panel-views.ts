import { html, nothing, type TemplateResult } from "lit";
import {
  renderHeroCard,
  renderSegmentedControl,
  renderSkeletonCards,
  renderStatusPill,
} from "@faserf/ha-ui";
import { renderAuthModal, type AuthModalCallbacks } from "./auth-modal.ts";
import { renderOffersView } from "./offers-view.ts";
import { renderStoresAccountsView, renderStoreSummaryGrid } from "./stores-view.ts";
import type { AuthModalState, CustomSubTab, GamesFreeStatus, StoreStatus, TestAuthResult } from "./types.ts";

export interface GamesFreeHomeViewState {
  loading: boolean;
  busy: boolean;
  status: GamesFreeStatus | null;
  onClaim: (storeId: string | null) => void;
  onRefresh: () => void;
  onOpenOffers: () => void;
  onMigrateAddon: () => void;
  onOpenAuthModal: (store: StoreStatus) => void;
}

export interface GamesFreeCustomViewState {
  status: GamesFreeStatus | null;
  customSubTab: CustomSubTab;
  query: string;
  claimFilter: "unclaimed" | "all" | "claimed";
  activeStore: string;
  connectedOnly: boolean | null;
  busy: boolean;
  testingKey: string;
  testResults: Record<string, TestAuthResult>;
  onSubTabChange: (tab: CustomSubTab) => void;
  onQueryChange: (q: string) => void;
  onClaimFilterChange: (f: "unclaimed" | "all" | "claimed") => void;
  onActiveStoreChange: (s: string) => void;
  onToggleConnectedOnly: (next: boolean | null) => void;
  onClaimStore: (sid: string | null) => void;
  onRefresh: () => void;
  onOpenAuth: (s: StoreStatus, aid?: string, lbl?: string) => void;
  onToggleAutoClaim: (sid: string, en: boolean, aid?: string) => void;
  onRemoveAccount: (sid: string, aid: string) => void;
  onTestAccount: (sid: string, aid: string) => void;
}

export function renderGamesFreeHome(s: GamesFreeHomeViewState): TemplateResult | typeof nothing {
  if (s.loading) return renderSkeletonCards(3, 110);
  const stores = s.status?.stores || [];
  const offers = s.status?.offers || [];
  const unclaimed = offers.filter((o) => !o.claimed).length;
  const authCount = stores.filter((st) => st.authenticated).length;

  return html`
    ${renderHeroCard({
      eyebrow: "Free Games Overview",
      value: `${unclaimed} Free Game${unclaimed === 1 ? "" : "s"} Available`,
      subtitle: `${authCount} of ${stores.length} stores connected · Schedule: ${s.status?.cron_schedule || "10 17 * * 4"}`,
      badge: renderStatusPill(
        s.status?.auto_claim ? "Auto-Claim ON" : "Manual",
        s.status?.auto_claim ? "pos" : "neutral",
      ),
      actions: html`
        <button type="button" class="ha-ui-btn primary" ?disabled=${s.busy}
          @click=${(e: Event) => { e.stopPropagation(); s.onClaim(null); }}>Claim All</button>
        <button type="button" class="ha-ui-btn" ?disabled=${s.busy}
          @click=${(e: Event) => { e.stopPropagation(); s.onRefresh(); }}>Refresh</button>
        <button type="button" class="ha-ui-btn"
          @click=${(e: Event) => { e.stopPropagation(); s.onOpenOffers(); }}>Offers</button>
        ${s.status?.legacy_addon_detected
          ? html`<button type="button" class="ha-ui-btn" ?disabled=${s.busy}
              @click=${s.onMigrateAddon}>Migrate Legacy Add-on</button>`
          : nothing}
      `,
    })}
    ${renderStoreSummaryGrid(s.status, s.busy, s.onOpenAuthModal, s.onClaim)}
  `;
}

export function renderGamesFreeCustom(s: GamesFreeCustomViewState): TemplateResult {
  return html`
    <div class="gf-toolbar">
      ${renderSegmentedControl(
        [
          { id: "offers", label: "Free Offers" },
          { id: "accounts", label: "Stores & Accounts" },
        ],
        s.customSubTab,
        (id) => s.onSubTabChange(id as CustomSubTab),
        "GamesFree section",
      )}
    </div>
    ${s.customSubTab === "offers"
      ? renderOffersView({
          status: s.status,
          query: s.query,
          claimFilter: s.claimFilter,
          activeStore: s.activeStore,
          connectedOnly: s.connectedOnly,
          busy: s.busy,
          onQueryChange: s.onQueryChange,
          onClaimFilterChange: s.onClaimFilterChange,
          onActiveStoreChange: s.onActiveStoreChange,
          onToggleConnectedOnly: s.onToggleConnectedOnly,
          onClaimStore: s.onClaimStore,
          onRefresh: s.onRefresh,
        })
      : renderStoresAccountsView({
          status: s.status,
          busy: s.busy,
          testingKey: s.testingKey,
          testResults: s.testResults,
          onOpenAuth: s.onOpenAuth,
          onClaimStore: s.onClaimStore,
          onToggleAutoClaim: s.onToggleAutoClaim,
          onRemoveAccount: s.onRemoveAccount,
          onTestAccount: s.onTestAccount,
        })}
  `;
}

export function renderGamesFreeModal(
  auth: AuthModalState,
  status: GamesFreeStatus | null,
  callbacks: AuthModalCallbacks,
): TemplateResult {
  return renderAuthModal(auth, status, callbacks);
}
