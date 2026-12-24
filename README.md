<!-- readme:header-start -->
<!-- ha-marketplace:exclude-start -->
<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=03a9f4&height=200&section=header&text=GamesFree&fontSize=44&fontColor=ffffff&fontAlignY=40&desc=Home%20Assistant%20custom%20integration%20to%20automatically%20track%20and%20claim%20free%20games%20from%20Epic...&descAlignY=68&descSize=18" alt="GamesFree Banner" width="100%">
</p>
<!-- ha-marketplace:exclude-end -->

# GamesFree

<!-- ha-marketplace:exclude-start -->
[![CI](https://github.com/FaserF/ha-gamesfree/actions/workflows/ci.yml/badge.svg)](https://github.com/FaserF/ha-gamesfree/actions/workflows/ci.yml)
[![Downloads (Current release)](https://img.shields.io/github/downloads/FaserF/ha-gamesfree/latest/gamesfree.zip?label=Downloads%20(Current%20release)&style=flat-square)](https://github.com/FaserF/ha-gamesfree/releases)
[![GitHub Release](https://img.shields.io/github/v/release/FaserF/ha-gamesfree?style=flat-square)](https://github.com/FaserF/ha-gamesfree/releases)
[![License](https://img.shields.io/github/license/FaserF/ha-gamesfree.svg?style=flat-square)](LICENSE)
[![Home Assistant Marketplace (fka HACS)](https://img.shields.io/badge/HA-Marketplace-blue.svg?style=flat-square)](https://my.home-assistant.io/redirect/marketplace_repository/?repository=FaserF/ha-gamesfree&category=integration)
[![Add to Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=gamesfree)
[![Documentation](https://img.shields.io/badge/docs-Astro_Starlight-blue.svg?style=flat-square)](https://faserf.github.io/ha-gamesfree/)
<!-- ha-marketplace:exclude-end -->

Home Assistant custom integration to automatically track and claim free games from Epic Games, Amazon Prime Gaming, GOG, Steam, and Unreal Engine / Fab.

## 🧭 Quick Links

| | | | |
| :--- | :--- | :--- | :--- |
| [📖 Docs](https://faserf.github.io/ha-gamesfree/) | [✨ Features](#-features) | [📦 Installation](#-installation) | [🐛 Issues](https://github.com/FaserF/ha-gamesfree/issues) |
| [🏠 All HA Projects](https://fabiseitz.de/ha) | [🤝 Contributing](#-contributing) | [❤️ Support](#-support-this-project) | [📄 License](#-license) |
<!-- readme:header-end -->

<!-- readme:docs-start -->
## 📖 Website, Live Demo & Documentation

> Explore the website & interactive documentation at **[https://faserf.github.io/ha-gamesfree/](https://faserf.github.io/ha-gamesfree/)** — featuring full-text search, dark/light mode, configuration guides, and FAQ.

[🛡️ Security](https://faserf.github.io/ha-gamesfree/security/)
<!-- readme:docs-end -->

<!-- readme:auto-start -->

## 🏗️ Architecture Overview

Home Assistant custom integration to automatically track and claim free games from Epic Games, Amazon Prime Gaming, GOG, Steam, and Unreal Engine / Fab. (`v0.1.0`)

- **Type:** `ha-integration`
- **Repository:** `https://github.com/FaserF/ha-gamesfree`
- **HA Domain:** `gamesfree` (`cloud_polling`)

## 📋 Prerequisites

- Home Assistant `2026.12.0+`
- HACS / Home Assistant Marketplace (recommended) or manual copy

## 🚀 Quickstart

1. Install via **Home Assistant Marketplace (fka HACS)** or copy `custom_components/gamesfree` into your HA `/config/custom_components/`.
2. Restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration** and select **GamesFree**.

## ⚙️ Configuration

| Key | Scope | Type | Description |
| :--- | :--- | :--- | :--- |
| `stores` | `config:user, options:general` | `string/auto` | Enabled stores |
| `auto_claim` | `config:user, options:general, options:auth_epic, options:auth_prime, options:auth_gog, options:auth_steam, options:auth_unreal` | `string/auto` | Enable automatic claiming |
| `cron_schedule` | `config:user, options:general` | `string/auto` | Claim schedule (cron expression) |
| `browserless_url` | `config:user, options:general` | `string/auto` | Optional Browserless/Playwright URL |
| `notify_service` | `config:user, options:general` | `string/auto` | Optional notification service (e.g. notify.mobile_app_pixel) |
| `show_panel` | `config:user, options:general` | `string/auto` | Show GamesFree in Home Assistant sidebar |
| `configure_auth_now` | `config:user` | `string/auto` | Configure store logins right now |
| `auth_method` | `config:auth_epic, config:auth_prime, config:auth_gog, config:auth_steam, config:auth_unreal, options:auth_epic, options:auth_prime, options:auth_gog, options:auth_steam, options:auth_unreal` | `string/auto` | Login Method |
| `oauth_code` | `config:auth_epic, config:auth_gog, config:auth_unreal, options:auth_epic, options:auth_gog, options:auth_unreal, options:auth_submit` | `string/auto` | Epic Authorization Code (or JSON) |
| `cookie` | `config:auth_epic, config:auth_prime, config:auth_gog, config:auth_steam, config:auth_unreal, options:auth_epic, options:auth_prime, options:auth_gog, options:auth_steam, options:auth_unreal, options:auth_submit` | `string/auto` | Advanced: Manual Cookie Header (optional) |
| `email` | `config:auth_prime, options:auth_prime, options:auth_submit` | `string/auto` | Amazon Email |
| `password` | `config:auth_prime, config:auth_steam, options:auth_prime, options:auth_steam, options:auth_submit` | `string/auto` | Password |
| `otp` | `config:auth_prime, options:auth_prime, options:auth_submit` | `string/auto` | 2FA / OTP Code (optional) |
| `username` | `config:auth_steam, options:auth_steam, options:auth_submit` | `string/auto` | Steam Username (for Password login) |
| `guard_code` | `config:auth_steam, options:auth_steam, options:auth_submit` | `string/auto` | Steam Guard 2FA Code (if prompted) |
| `privacy_accepted` | `config:privacy` | `string/auto` | I understand and accept this data processing |
| `sentinel_issues_opt_in` | `config:privacy` | `string/auto` | Optional: Share redacted error & diagnostic reports via HA Sentinel |
| `sentinel_analytics_opt_in` | `config:privacy` | `string/auto` | Optional: Share anonymous usage counters via HA Sentinel |
| `account_id` | `options:auth_epic, options:auth_prime, options:auth_gog, options:auth_steam, options:auth_unreal` | `option` | Account ID (e.g. default, alt) |
| `account_label` | `options:auth_epic, options:auth_prime, options:auth_gog, options:auth_steam, options:auth_unreal` | `option` | Account Display Name |

## 🔌 Services & Endpoints

**Home Assistant Services:** `gamesfree.claim_games`, `gamesfree.import_addon_data`, `gamesfree.refresh_games`, `gamesfree.set_account_auto_claim`

## 🔗 Automatic FaserF Ecosystem Connectors

| Connector | Protocol | Integration |
| :--- | :--- | :--- |
| **Home Assistant Supervisor / Core** | `native` | Standardized `faserf-ha-templates` / `faserf-addon-sdk` lifecycle & repairs |

## 🛠️ Troubleshooting

- `browserless_required`: Amazon Prime Gaming requires a Browserless URL in Options (Amazon has no public OAuth/QR login).
- `cannot_connect`: Failed to connect. Please check host, network, or service availability.
- `epic_not_configured`: Epic Games account is not connected yet. Connect Epic Games first or choose Separate Epic Login.
- `invalid_auth`: Authentication failed. Please verify your code or credentials.
- `invalid_cron`: Invalid cron expression (expected 5 fields, e.g. `10 17 * * 4`).
- `invalid_url`: Invalid URL format.
- `no_results`: No matching results found. Please adjust your search.
- `privacy_required`: Please confirm the data processing notice to continue.
- `qr_expired`: QR code expired. A fresh QR code has been generated — please scan again.
- `qr_pending`: QR code not scanned/confirmed yet. Scan it with the Steam Mobile App, then click Submit.
- `steam_guard_required`: Please enter your Steam Guard 2FA code (or confirm in the Steam Mobile App) and click Submit.
- `timeout`: Connection timed out. Please try again.

<!-- readme:auto-end -->

<!-- readme:install-start -->
<!-- ha-marketplace:exclude-start -->
## 📦 Installation

### Home Assistant Marketplace (fka HACS) (Recommended)

1. Open **Home Assistant Marketplace** (or **HACS**) in Home Assistant.
2. Search for **ha-gamesfree** (or add `https://github.com/FaserF/ha-gamesfree` as a custom repository).
3. Download the integration and restart Home Assistant.
4. Add the integration via **Settings → Devices & Services → Add Integration** (`gamesfree`).

> 💡 **Browse all FaserF Home Assistant integrations & add-ons:** [https://fabiseitz.de/ha](https://fabiseitz.de/ha)

<!-- ha-marketplace:exclude-end -->
<!-- readme:install-end -->

<!-- readme:support-start -->
## ❤️ Support This Project

> I maintain this project in my **free time** — bug hunting, new features, and testing on real hardware. Every donation helps keep open-source projects independent and 100% free.

<div align="center">

[![GitHub Sponsors](https://img.shields.io/badge/Sponsor%20on-GitHub-%23EA4AAA?style=for-the-badge&logo=github-sponsors&logoColor=white)](https://github.com/sponsors/FaserF)&nbsp;&nbsp;
[![PayPal](https://img.shields.io/badge/Donate%20via-PayPal-%2300457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/FaserF)

</div>

More sponsorship options: [https://github.com/sponsors/FaserF](https://github.com/sponsors/FaserF)
<!-- readme:support-end -->

<!-- readme:footer-start -->
## 🤖 Autonomous Agent Commands

Interact with `faserf-hermes-agent[bot]` in issues and pull requests:

- `@faserf-hermes-agent review` — Request an on-demand automated code review.
- `@faserf-hermes-agent resolve` — Request autonomous investigation and bugfix PR generation.
- `@faserf-hermes-agent help` — Display supported commands and capabilities.

## 🤝 Contributing

Contributions, issues, and feature requests are welcome via the [issues page](https://github.com/FaserF/ha-gamesfree/issues).

## 📄 License

Distributed under the [MIT License](LICENSE).
<!-- readme:footer-end -->
