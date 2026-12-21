import { describe, expect, it, vi } from "vitest";
import "./index.ts";

const MOCK_STATUS = {
  configured: true,
  auto_claim: true,
  cron_schedule: "10 17 * * 4",
  epic_configured: true,
  steam_online_available: true,
  oauth_urls: {
    epic: "https://www.epicgames.com/id/login",
    gog: "https://auth.gog.com/auth",
  },
  store_labels: { epic: "Epic Games Store", steam: "Steam" },
  stores: [
    {
      store: "epic",
      label: "Epic Games Store",
      configured: true,
      authenticated: true,
      auto_claim: true,
      unclaimed_count: 1,
      claimed_count: 0,
      accounts: [
        {
          store: "epic",
          account_id: "default",
          label: "Primary",
          auto_claim: true,
          has_credentials: true,
          authenticated: true,
          claimed_count: 0,
        },
      ],
    },
    {
      store: "steam",
      label: "Steam",
      configured: false,
      authenticated: false,
      auto_claim: false,
      unclaimed_count: 0,
      claimed_count: 0,
      accounts: [],
    },
  ],
  offers: [
    {
      id: "epic-1",
      title: "Unclaimed Epic Game",
      store: "epic",
      claimed: false,
      url: "https://store.epicgames.com",
    },
    {
      id: "epic-2",
      title: "Claimed Epic Game",
      store: "epic",
      claimed: true,
      url: "https://store.epicgames.com",
    },
    {
      id: "steam-1",
      title: "Unconnected Steam Game",
      store: "steam",
      claimed: false,
      url: "https://store.steampowered.com",
    },
  ],
};

describe("gamesfree-panel", () => {
  it("renders ha-panel-shell topbar, floating nav, and store auth wizard", async () => {
    const el = document.createElement("gamesfree-panel") as any;
    el.hass = {
      callApi: vi.fn(async (method: string, path: string) => {
        if (method === "GET" && path === "gamesfree/status") return MOCK_STATUS;
        if (method === "POST" && path === "gamesfree/auth/steam/qr") {
          return {
            client_id: "cid",
            request_id: "rid",
            challenge_url: "https://s.team/q/1/123",
            qr_svg_data_uri: "data:image/svg+xml;base64,PHN2Zy8+",
          };
        }
        if (method === "POST" && path === "gamesfree/auth/steam/poll") {
          return { status: "pending", authenticated: false };
        }
        return {};
      }),
    };
    document.body.appendChild(el);
    await el.updateComplete;
    await new Promise((r) => setTimeout(r, 20));
    await el.updateComplete;

    expect(el.shadowRoot?.querySelector(".ha-topbar")).not.toBeNull();
    expect(el.shadowRoot?.querySelector(".ha-nav-strip")).not.toBeNull();
    expect(el.shadowRoot?.querySelector(".ha-dock-action")).not.toBeNull();
    expect(el.shadowRoot?.querySelectorAll(".ha-glass-card").length).toBeGreaterThanOrEqual(2);
    expect(el.shadowRoot?.textContent).not.toContain("Offline");
    expect(el.shadowRoot?.textContent).toContain("2 Free Games Available");

    // Switch to Games & Accounts tab and verify default filters (unclaimed + connected stores only)
    const navBtns = Array.from(
      el.shadowRoot?.querySelectorAll(".ha-nav-strip button") || [],
    ) as HTMLButtonElement[];
    navBtns.find((b) => b.textContent?.includes("Games & Accounts"))?.click();
    await el.updateComplete;

    expect(el.shadowRoot?.textContent).toContain("Unclaimed Epic Game");
    expect(el.shadowRoot?.textContent).not.toContain("Claimed Epic Game");
    expect(el.shadowRoot?.textContent).not.toContain("Unconnected Steam Game");

    // Toggle off Connected Only & switch to All
    const filterBtns = Array.from(
      el.shadowRoot?.querySelectorAll("button") || [],
    ) as HTMLButtonElement[];
    filterBtns.find((b) => b.textContent?.includes("Connected Only"))?.click();
    await el.updateComplete;
    expect(el.shadowRoot?.textContent).toContain("Unconnected Steam Game");

    const allBtn = Array.from(
      el.shadowRoot?.querySelectorAll("button") || [],
    ) as HTMLButtonElement[];
    allBtn.find((b) => b.textContent?.trim().startsWith("All ("))?.click();
    await el.updateComplete;
    expect(el.shadowRoot?.textContent).toContain("Claimed Epic Game");

    // Switch back to Overview, open Steam Connect drawer, and verify QR image renders
    navBtns.find((b) => b.textContent?.includes("Overview"))?.click();
    await el.updateComplete;
    const connectBtns = Array.from(
      el.shadowRoot?.querySelectorAll("button") || [],
    ) as HTMLButtonElement[];
    const steamConnect = connectBtns.find((b) => b.textContent?.trim() === "Connect");
    expect(steamConnect).toBeDefined();
    const hrefBefore = window.location.href;
    steamConnect?.click();
    await new Promise((r) => setTimeout(r, 20));
    await el.updateComplete;

    expect(window.location.href).toBe(hrefBefore);
    expect(el.shadowRoot?.querySelector(".gf-qr-img")).not.toBeNull();
    el.remove();
  });

  it("routes ?config_entry=... directly to Integration Settings tab", async () => {
    window.history.replaceState({}, "", "/gamesfree?config_entry=entry-123");
    const el = document.createElement("gamesfree-panel") as any;
    el.hass = {
      callApi: vi.fn(async () => MOCK_STATUS),
      callWS: vi.fn(async () => []),
    };
    document.body.appendChild(el);
    await el.updateComplete;
    await new Promise((r) => setTimeout(r, 20));
    await el.updateComplete;

    expect(el.shadowRoot?.textContent).toContain("Settings");
    expect(el.shadowRoot?.querySelector(".ha-dock-action.active")).not.toBeNull();
    expect(el.shadowRoot?.querySelector(".ha-nav-strip button.active")).toBeNull();
    el.remove();
    window.history.replaceState({}, "", "/");
  });
});
