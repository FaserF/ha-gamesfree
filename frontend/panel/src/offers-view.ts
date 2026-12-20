import { html, nothing, type TemplateResult } from "lit";
import {
  renderEmptyState,
  renderSearchFilterBar,
  renderSegmentedControl,
  renderStatusPill,
} from "@faserf/ha-ui";
import type { GamesFreeStatus, OfferItem } from "./types.ts";

export interface OffersViewOptions {
  status: GamesFreeStatus | null;
  query: string;
  claimFilter: "unclaimed" | "all" | "claimed";
  activeStore: string;
  connectedOnly: boolean | null;
  busy: boolean;
  onQueryChange: (q: string) => void;
  onClaimFilterChange: (f: "unclaimed" | "all" | "claimed") => void;
  onActiveStoreChange: (s: string) => void;
  onToggleConnectedOnly: (next: boolean) => void;
  onClaimStore: (store: string) => void;
  onRefresh: () => void;
}

function safeExternalUrl(url: string | undefined): string {
  if (!url) return "";
  try {
    const parsed = new URL(url);
    return parsed.protocol === "https:" || parsed.protocol === "http:" ? parsed.href : "";
  } catch {
    return "";
  }
}

export function renderOffersView(opts: OffersViewOptions): TemplateResult {
  const allOffers: OfferItem[] = opts.status?.offers || [];
  const storesList = opts.status?.stores || [];
  const connectedStores = new Set(
    storesList.filter((s) => s.authenticated).map((s) => s.store),
  );
  const hasConnected = connectedStores.size > 0;
  const effectiveConnectedOnly =
    opts.connectedOnly !== null ? opts.connectedOnly : hasConnected;

  const scopedOffers = effectiveConnectedOnly
    ? allOffers.filter((o) => connectedStores.has(o.store))
    : allOffers;

  const q = opts.query.trim().toLowerCase();
  const textFiltered = q
    ? scopedOffers.filter(
        (o) =>
          o.title.toLowerCase().includes(q) ||
          (opts.status?.store_labels?.[o.store] || o.store)
            .toLowerCase()
            .includes(q),
      )
    : scopedOffers;

  const unclaimedCount = textFiltered.filter((o) => !o.claimed).length;
  const claimedCount = textFiltered.filter((o) => o.claimed).length;

  const claimFiltered = textFiltered.filter((o) => {
    if (opts.claimFilter === "unclaimed") return !o.claimed;
    if (opts.claimFilter === "claimed") return Boolean(o.claimed);
    return true;
  });

  const storeIds = ["all", ...new Set(scopedOffers.map((o) => o.store))];
  const chips = storeIds.map((id) => ({
    id,
    label: id === "all" ? "All Stores" : opts.status?.store_labels?.[id] || id,
    count:
      id === "all"
        ? claimFiltered.length
        : claimFiltered.filter((o) => o.store === id).length,
  }));

  const list = claimFiltered.filter(
    (o) => opts.activeStore === "all" || o.store === opts.activeStore,
  );

  return html`
    <div class="gf-toolbar">
      ${renderSegmentedControl(
        [
          { id: "unclaimed", label: `Available (${unclaimedCount})` },
          { id: "all", label: `All (${textFiltered.length})` },
          { id: "claimed", label: `Claimed (${claimedCount})` },
        ],
        opts.claimFilter,
        (id) => opts.onClaimFilterChange(id as "unclaimed" | "all" | "claimed"),
        "Offer claim status filter",
      )}
      ${hasConnected
        ? html`
            <button
              type="button"
              class="ha-subtab ${effectiveConnectedOnly ? "active" : ""}"
              @click=${() => opts.onToggleConnectedOnly(!effectiveConnectedOnly)}
            >
              Connected Only
            </button>
          `
        : nothing}
    </div>
    ${renderSearchFilterBar({
      query: opts.query,
      placeholder: "Search free games or stores...",
      onQueryChange: opts.onQueryChange,
      chips: storeIds.length > 2 ? chips : undefined,
      activeChip: opts.activeStore,
      onChipChange: opts.onActiveStoreChange,
      countLabel: `${list.length} shown`,
    })}
    ${list.length === 0
      ? renderEmptyState({
          title: "No matching free offers",
          subtitle:
            allOffers.length > 0
              ? "Try clearing search or switching filters to view claimed offers or unconnected stores."
              : "Press Refresh to fetch the latest free games across your enabled stores.",
          actionLabel: allOffers.length > 0 ? "Show All Offers" : "Refresh Offers",
          onAction: () => {
            if (allOffers.length > 0) {
              opts.onQueryChange("");
              opts.onClaimFilterChange("all");
              opts.onToggleConnectedOnly(false);
              opts.onActiveStoreChange("all");
            } else {
              opts.onRefresh();
            }
          },
        })
      : html`
          <div class="gf-offer-grid">
            ${list.map((o) => {
              const storeLabel = opts.status?.store_labels?.[o.store] || o.store;
              const canClaimNow = !o.claimed && connectedStores.has(o.store);
              return html`
                <article class="ha-glass-card interactive gf-offer-card">
                  ${o.image_url
                    ? html`
                        <div class="gf-cover-wrap">
                          <img
                            class="gf-cover-img"
                            src=${o.image_url}
                            alt=${o.title}
                            loading="lazy"
                            @error=${(e: Event) => {
                              (e.currentTarget as HTMLElement).parentElement?.remove();
                            }}
                          />
                        </div>
                      `
                    : nothing}
                  <div class="gf-offer-body">
                    <div class="gf-card-head">
                      <strong class="gf-offer-title">${o.title}</strong>
                      ${renderStatusPill(
                        o.claimed ? "Claimed" : "Free",
                        o.claimed ? "pos" : "accent",
                      )}
                    </div>
                    <span class="ha-ui-muted">
                      ${storeLabel}${o.expires_at ? ` · Ends ${o.expires_at.slice(0, 10)}` : ""}
                    </span>
                    <div class="gf-actions">
                      ${canClaimNow
                        ? html`
                            <button
                              type="button"
                              class="ha-ui-btn primary"
                              ?disabled=${opts.busy}
                              @click=${() => opts.onClaimStore(o.store)}
                            >
                              Claim
                            </button>
                          `
                        : nothing}
                      ${safeExternalUrl(o.url)
                        ? html`
                            <a
                              class="gf-link"
                              href=${safeExternalUrl(o.url)}
                              target="_blank"
                              rel="noopener noreferrer"
                            >
                              Store Page ↗
                            </a>
                          `
                        : nothing}
                    </div>
                  </div>
                </article>
              `;
            })}
          </div>
        `}
  `;
}
