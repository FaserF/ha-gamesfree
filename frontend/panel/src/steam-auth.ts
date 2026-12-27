import { formatApiError } from "./helpers.ts";
import type { AuthModalState } from "./types.ts";

export interface SteamAuthCtx {
  api: <T>(path: string, method: string, body?: Record<string, unknown>) => Promise<T>;
  getAuth: () => AuthModalState;
  setAuth: (next: AuthModalState) => void;
  startPoll: () => void;
  pollOnce: () => Promise<void>;
}

export async function startSteamCredentialsFlow(ctx: SteamAuthCtx): Promise<void> {
  const auth = ctx.getAuth();
  ctx.setAuth({ ...auth, busy: true, error: "", info: "Signing in to Steam..." });
  try {
    const res = await ctx.api<{
      client_id?: string;
      request_id?: string;
      steam_id?: string;
      error?: string;
    }>("/api/gamesfree/auth/steam/credentials", "POST", {
      username: auth.username,
      password: auth.password,
    });
    if (!res?.client_id || !res?.request_id) {
      ctx.setAuth({ ...ctx.getAuth(), busy: false, info: "", error: res?.error || "Steam login failed." });
      return;
    }
    ctx.setAuth({
      ...ctx.getAuth(),
      busy: false,
      steamClientId: res.client_id,
      steamRequestId: res.request_id,
      steamId: res.steam_id || "",
      steamNeedGuard: true,
      info: "Enter your Steam Guard / Email 2FA code or approve in the Steam Mobile App.",
    });
    ctx.startPoll();
  } catch (err: unknown) {
    ctx.setAuth({ ...ctx.getAuth(), busy: false, info: "", error: formatApiError(err) });
  }
}

export async function submitSteamGuardFlow(ctx: SteamAuthCtx): Promise<void> {
  const auth = ctx.getAuth();
  ctx.setAuth({ ...auth, busy: true, error: "", info: "Verifying Steam Guard code..." });
  try {
    const res = await ctx.api<{ submitted?: boolean; error?: string }>(
      "/api/gamesfree/auth/steam/credentials",
      "POST",
      {
        client_id: auth.steamClientId,
        steam_id: auth.steamId,
        guard_code: auth.guardCode,
      },
    );
    if (!res?.submitted) {
      ctx.setAuth({ ...ctx.getAuth(), busy: false, info: "", error: res?.error || "Invalid Steam Guard code." });
      return;
    }
    ctx.setAuth({ ...ctx.getAuth(), busy: false, info: "Code accepted, completing login..." });
    await ctx.pollOnce();
  } catch (err: unknown) {
    ctx.setAuth({ ...ctx.getAuth(), busy: false, info: "", error: formatApiError(err) });
  }
}
