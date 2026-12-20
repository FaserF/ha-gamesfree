export interface StoreAccount {
  store: string;
  account_id: string;
  label: string;
  auto_claim: boolean;
  has_credentials: boolean;
  authenticated: boolean;
  auth_mode?: string;
  can_claim?: boolean;
  error?: string;
  claimed_count: number;
}

export interface StoreStatus {
  store: string;
  label?: string;
  configured?: boolean;
  authenticated?: boolean;
  auth_mode?: string;
  can_claim?: boolean;
  auto_claim?: boolean;
  unclaimed_count?: number;
  claimed_count?: number;
  error?: string;
  auth_error?: string;
  accounts?: StoreAccount[];
}

export interface OfferItem {
  id?: string;
  title: string;
  store: string;
  claimed?: boolean;
  url?: string;
  expires_at?: string;
  image_url?: string;
}

export interface GamesFreeStatus {
  configured?: boolean;
  entry_id?: string;
  auto_claim?: boolean;
  cron_schedule?: string;
  browserless_url?: string;
  browserless_configured?: boolean;
  epic_configured?: boolean;
  steam_online_available?: boolean;
  oauth_urls?: Record<string, string>;
  store_labels?: Record<string, string>;
  stores?: StoreStatus[];
  offers?: OfferItem[];
  legacy_addon_detected?: boolean;
}

export type CustomSubTab = "offers" | "accounts";

export interface TestAuthResult {
  ok: boolean;
  store: string;
  account_id: string;
  auth_mode?: string;
  can_claim?: boolean;
  username?: string;
  error?: string;
}

export interface AuthModalState {
  open: boolean;
  store: string;
  label: string;
  accountId: string;
  accountLabel: string;
  autoClaim: boolean;
  method: string;
  oauthCode: string;
  username: string;
  password: string;
  guardCode: string;
  cookie: string;
  showAdvancedCookie: boolean;
  busy: boolean;
  error: string;
  info: string;
  steamQrUrl: string;
  steamQrImage: string;
  steamClientId: string;
  steamRequestId: string;
  steamId: string;
  steamNeedGuard: boolean;
}

export function createInitialAuthModalState(): AuthModalState {
  return {
    open: false,
    store: "",
    label: "",
    accountId: "default",
    accountLabel: "Primary",
    autoClaim: true,
    method: "oauth",
    oauthCode: "",
    username: "",
    password: "",
    guardCode: "",
    cookie: "",
    showAdvancedCookie: false,
    busy: false,
    error: "",
    info: "",
    steamQrUrl: "",
    steamQrImage: "",
    steamClientId: "",
    steamRequestId: "",
    steamId: "",
    steamNeedGuard: false,
  };
}
