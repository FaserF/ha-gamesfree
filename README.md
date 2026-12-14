# GamesFree for Home Assistant

[![Home Assistant Marketplace](https://img.shields.io/badge/Home_Assistant-Marketplace-41BDF5.svg)](https://www.home-assistant.io)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2026.12%2B-blue.svg)](https://www.home-assistant.io/)

Native Home Assistant integration to automatically track and claim free games & assets — replacing the legacy `FaserF/hassio-addons/epicgamesfree` add-on and bringing multi-store parity with [`vogler/free-games-claimer`](https://github.com/vogler/free-games-claimer).

## Supported Platforms

- **Epic Games Store** (promotional free games)
- **Amazon Prime Gaming** (offers & redeem code extraction)
- **GOG** (100%-off giveaways)
- **Steam** (free-to-keep packages via `AddFreeLicense`)
- **Unreal Engine / Fab** (free monthly assets)

## Features

- **Embedded Home Assistant 2026.12 Panel**: Native Lit/WebComponent sidebar panel (`GamesFree`) with store tabs, game cards, one-click claiming, redeem codes, and credential management.
- **Automatic Add-on Migration**: Detects `epicgamesfree` add-on installations via Supervisor API / `/addon_configs/`, imports `auto_claim`, `cron_schedule`, and `session.json`, and stops the legacy add-on automatically.
- **Optional Browserless / Playwright Fallback**: Configure a remote Browserless URL for interactive CAPTCHA/challenge fallback while keeping the integration lightweight and pure-Python by default.
- **Full Entity Suite**:
  - `sensor`: Total claimed games, next scheduled claim, per-store available free games count (with game list & redeem codes attributes)
  - `binary_sensor`: Per-store authentication status
  - `switch`: Global & per-store auto-claim toggles
  - `button`: Claim All, Refresh, and per-store Claim buttons
  - `calendar`: Active free-game claim windows
- **Services & Events**: `gamesfree.claim_games`, `gamesfree.refresh_games`, `gamesfree.import_addon_data`, and `gamesfree_game_claimed` event.
- **Repairs**: Automatic repair issues if store authentication expires or the legacy `epicgamesfree` add-on is still running.

## Installation (Home Assistant Marketplace / Manual)

1. Add `https://github.com/FaserF/ha-gamesfree` as a **Custom Repository** (Integration) in **Home Assistant Marketplace**, or copy `custom_components/gamesfree` into `/config/custom_components/gamesfree`.
2. Restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration → GamesFree**.
