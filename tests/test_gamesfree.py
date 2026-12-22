"""Unit tests for GamesFree store clients, migration, and helpers."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.gamesfree.const import (
    ALL_STORES,
    STORE_EPIC,
    STORE_GOG,
    STORE_PRIME,
    STORE_STEAM,
    STORE_UNREAL,
)
from custom_components.gamesfree.migration import detect_legacy_addon, stop_legacy_addon
from custom_components.gamesfree.stores import FreeGame, create_store_client
from custom_components.gamesfree.stores.base import parse_cookie_header


def _mock_response(
    status: int = 200, json_data: object = None, text_data: str = ""
) -> MagicMock:
    resp = MagicMock()
    resp.status = status
    resp.raise_for_status = MagicMock()
    resp.json = AsyncMock(return_value=json_data)
    resp.text = AsyncMock(return_value=text_data)
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=resp)
    cm.__aexit__ = AsyncMock(return_value=False)
    return cm


def test_parse_cookie_header() -> None:
    """Test parsing raw cookie headers and JSON dicts."""
    assert parse_cookie_header("a=1; b=hello=world") == {"a": "1", "b": "hello=world"}
    assert parse_cookie_header('{"session-id": "123"}') == {"session-id": "123"}
    assert parse_cookie_header("") == {}


@pytest.mark.asyncio
async def test_epic_fetch_and_claim() -> None:
    """Test Epic Games Store free games fetch and claim."""
    session = MagicMock()
    epic_payload = {
        "data": {
            "Catalog": {
                "searchStore": {
                    "elements": [
                        {
                            "id": "offer-1",
                            "namespace": "ns-1",
                            "title": "Test Epic Game",
                            "productSlug": "test-epic-game",
                            "keyImages": [
                                {"type": "OfferImageWide", "url": "https://img/1.jpg"}
                            ],
                            "price": {
                                "totalPrice": {"fmtPrice": {"originalPrice": "€19.99"}}
                            },
                            "promotions": {
                                "promotionalOffers": [
                                    {
                                        "promotionalOffers": [
                                            {
                                                "startDate": "2026-12-10T16:00:00Z",
                                                "endDate": "2026-12-17T16:00:00Z",
                                                "discountSetting": {
                                                    "discountPercentage": 0
                                                },
                                            }
                                        ]
                                    }
                                ]
                            },
                        }
                    ]
                }
            }
        }
    }
    session.get = MagicMock(return_value=_mock_response(200, json_data=epic_payload))
    session.post = MagicMock(
        return_value=_mock_response(200, text_data='{"syncToken":"ok"}')
    )

    client = create_store_client(
        STORE_EPIC, session, {"token": "epic_tok", "account_id": "acc-1"}
    )
    games = await client.fetch_free_games()
    assert len(games) == 1
    assert games[0].title == "Test Epic Game"
    assert games[0].store == STORE_EPIC

    res = await client.claim_game(games[0])
    assert res.success is True


@pytest.mark.asyncio
async def test_prime_gog_steam_unreal_fetch() -> None:
    """Test fetching free games across Prime, GOG, Steam, and Unreal."""
    session = MagicMock()

    # Prime Gaming
    session.post = MagicMock(
        return_value=_mock_response(
            200,
            json_data={
                "data": {
                    "primeOffers": [
                        {
                            "id": "p1",
                            "title": "Prime Game",
                            "offerSelfConnection": {
                                "eligibility": {"isClaimed": False},
                                "claimedOffer": {"claimCode": "ABCD-1234"},
                            },
                            "assets": [
                                {"type": "CARD_COVER", "location": "https://img/p.jpg"}
                            ],
                            "endTime": "2026-12-31T00:00:00Z",
                        }
                    ]
                }
            },
        )
    )
    prime_client = create_store_client(STORE_PRIME, session, {"cookie": "session-id=1"})
    prime_games = await prime_client.fetch_free_games()
    assert len(prime_games) == 1
    assert prime_games[0].redeem_code == "ABCD-1234"

    # GOG
    session.get = MagicMock(
        return_value=_mock_response(
            200,
            json_data={
                "products": [
                    {
                        "id": "g1",
                        "slug": "gog-freebie",
                        "title": "GOG Freebie",
                        "price": {"discountPercentage": 100, "base": "$9.99"},
                        "coverHorizontal": "//images.gog.com/1.jpg",
                    }
                ]
            },
        )
    )
    gog_client = create_store_client(STORE_GOG, session, {"cookie": "gog-al=xyz"})
    gog_games = await gog_client.fetch_free_games()
    assert len(gog_games) == 1
    assert gog_games[0].image_url == "https://images.gog.com/1.jpg"

    # Steam
    session.get = MagicMock(
        return_value=_mock_response(
            200,
            json_data={
                "items": [
                    {
                        "name": "Steam Freebie",
                        "logo": "https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/12345/capsule.jpg",
                    }
                ]
            },
        )
    )
    steam_client = create_store_client(
        STORE_STEAM, session, {"cookie": "steamLoginSecure=abc; sessionid=def"}
    )
    steam_games = await steam_client.fetch_free_games()
    assert len(steam_games) == 1
    assert steam_games[0].id == "12345"

    # Unreal / Fab
    session.get = MagicMock(
        return_value=_mock_response(
            200,
            json_data={
                "results": [
                    {
                        "uid": "u1",
                        "title": "Unreal Free Pack",
                        "thumbnails": [{"mediaUrl": "https://fab.com/t.jpg"}],
                    }
                ]
            },
        )
    )
    unreal_client = create_store_client(STORE_UNREAL, session, {"cookie": "fab=1"})
    unreal_games = await unreal_client.fetch_free_games()
    assert len(unreal_games) == 1
    assert unreal_games[0].title == "Unreal Free Pack"


@pytest.mark.asyncio
async def test_legacy_addon_migration_and_stop(tmp_path: Path) -> None:
    """Test detecting legacy epicgamesfree add-on and stopping it."""
    session_file = tmp_path / "session.json"
    session_file.write_text(
        json.dumps({"token": "tok123", "username": "fabian"}), encoding="utf-8"
    )

    session = MagicMock()
    session.get = MagicMock(
        return_value=_mock_response(
            200,
            json_data={
                "data": {
                    "version": "0.1.3",
                    "state": "started",
                    "options": {"auto_claim": True, "cron_schedule": "15 18 * * 4"},
                }
            },
        )
    )
    session.post = MagicMock(
        return_value=_mock_response(200, json_data={"result": "ok"})
    )

    with (
        patch.dict("os.environ", {"SUPERVISOR_TOKEN": "sup-tok"}),
        patch(
            "custom_components.gamesfree.migration._read_session_files",
            return_value=("tok123", "fabian"),
        ),
    ):
        data = await detect_legacy_addon(session)
        assert data.found is True
        assert data.running is True
        assert data.cron_schedule == "15 18 * * 4"
        assert data.epic_token == "tok123"
        assert data.epic_username == "fabian"

        stopped = await stop_legacy_addon(session, data.slug)
        assert stopped is True


def test_all_stores_registered() -> None:
    """Ensure all 5 stores are instantiated by factory."""
    session = MagicMock()
    for store_id in ALL_STORES:
        client = create_store_client(store_id, session)
        assert client.store_id == store_id
        game = FreeGame(id="1", store=store_id, title="G", url="https://example.com")
        assert game.to_dict()["store"] == store_id


@pytest.mark.asyncio
async def test_ensure_marketplace_repo() -> None:
    """Test automatic Marketplace repository registration."""
    from custom_components.gamesfree import async_ensure_marketplace_repo

    manager = MagicMock()
    manager.repositories = {}
    manager.async_register_repository = AsyncMock()
    hass = MagicMock()
    hass.data = {"marketplace": manager}

    assert await async_ensure_marketplace_repo(hass) is True
    manager.async_register_repository.assert_awaited_once_with(
        "FaserF/ha-gamesfree", "integration"
    )


def test_gamesfree_entity_device_hierarchy() -> None:
    """Test GamesFreeEntity resolves parent devices via async_get_device_by_identifier."""
    import importlib
    import sys

    import custom_components.gamesfree.entity as ent_mod

    class _DummyCoordEntity:
        def __class_getitem__(cls, _item: object) -> type:
            return cls

        def __init__(self, coordinator: object) -> None:
            self.coordinator = coordinator

    coord = MagicMock()
    coord.entry.entry_id = "entry1"
    parent_dev = MagicMock()
    parent_dev.id = "dev_parent_1"
    dev_reg = MagicMock()
    dev_reg.async_get_device_by_identifier.return_value = parent_dev

    uc_mod = sys.modules["homeassistant.helpers.update_coordinator"]
    with patch.object(uc_mod, "CoordinatorEntity", _DummyCoordEntity, create=True):
        importlib.reload(ent_mod)
        with patch.object(ent_mod.dr, "async_get", return_value=dev_reg):
            ent_mod.GamesFreeEntity(coord)
            dev_reg.async_get_device_by_identifier.assert_not_called()

            ent_mod.GamesFreeEntity(coord, store_id="epic")
            dev_reg.async_get_device_by_identifier.assert_called_with(
                ("gamesfree", "entry1"), "entry1"
            )

            ent_mod.GamesFreeEntity(
                coord, store_id="epic", account_id="default", account_label="Primary"
            )
            dev_reg.async_get_device_by_identifier.assert_called_with(
                ("gamesfree", "entry1_epic"), "entry1"
            )
    importlib.reload(ent_mod)


def test_upsert_and_remove_account_in_entry() -> None:
    """Test account upsert and removal helpers in auth_helpers."""
    from custom_components.gamesfree.auth_helpers import (
        remove_account_from_entry,
        upsert_account_in_entry,
    )

    hass = MagicMock()
    entry = MagicMock()
    entry.options = {}
    entry.data = {}

    upsert_account_in_entry(
        hass,
        entry,
        "epic",
        "alt",
        "Alt Account",
        [{"id": "default", "label": "Primary", "auto_claim": False, "credentials": {}}],
        {"token": "tok_alt"},
        {"epic": {"token": "tok_primary"}},
        auto_claim=True,
    )
    opts = hass.config_entries.async_update_entry.call_args.kwargs["options"]
    assert len(opts["accounts"]["epic"]) == 2
    assert opts["accounts"]["epic"][1]["id"] == "alt"
    assert opts["accounts"]["epic"][1]["auto_claim"] is True

    remove_account_from_entry(
        hass,
        entry,
        "epic",
        "alt",
        opts["accounts"]["epic"],
        opts["credentials"],
    )
    opts2 = hass.config_entries.async_update_entry.call_args.kwargs["options"]
    assert [a["id"] for a in opts2["accounts"]["epic"]] == ["default"]
