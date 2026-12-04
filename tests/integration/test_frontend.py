"""Integrationstests: Die Dashboard-Karte wird automatisch bereitgestellt."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.core import HomeAssistant

from custom_components.hauswacht.frontend import (
    CARD_FILE,
    CARD_FILES,
    DATA_KEY,
    EDITOR_FILE,
    PANEL_FILE,
    PANEL_FILES,
    PANEL_URL_PATH,
    SHARED_FILE,
    TEST_CARD_FILE,
    async_register_card,
    async_register_panel,
)


async def test_card_registered_once(hass: HomeAssistant) -> None:
    hass.config.components.add("frontend")
    http = MagicMock()
    http.async_register_static_paths = AsyncMock()
    with (
        patch.object(hass, "http", http),
        patch("homeassistant.components.frontend.add_extra_js_url") as add_js,
    ):
        await async_register_card(hass, "1.2.3")
        await async_register_card(hass, "1.2.3")  # zweiter Aufruf: nichts doppelt

    assert http.async_register_static_paths.await_count == 1
    configs = http.async_register_static_paths.await_args.args[0]
    assert [c.url_path for c in configs] == [
        f"/hauswacht/{name}" for name in (SHARED_FILE, *CARD_FILES, *PANEL_FILES)
    ]
    assert all(Path(c.path).is_file() for c in configs)
    urls = [call.args[1] for call in add_js.call_args_list]
    assert urls == [f"/hauswacht/{name}?v=1.2.3" for name in CARD_FILES]
    assert hass.data[DATA_KEY] is True


async def test_card_skipped_without_frontend(hass: HomeAssistant) -> None:
    await async_register_card(hass, "1.0.0")
    assert DATA_KEY not in hass.data


def _source(name: str) -> str:
    folder = Path(__file__).resolve().parents[2] / "custom_components" / "hauswacht" / "frontend"
    return (folder / name).read_text(encoding="utf-8")


def test_test_card_only_simulates() -> None:
    source = _source(TEST_CARD_FILE)
    assert 'customElements.define("hauswacht-test-card"' in source
    # Die Testkarte ruft nur Hauswacht-Dienste und den Testmodus-Schalter auf – nie direkt
    # Sirenen. Der Sirenentest läuft über hauswacht.siren_test (Guard, nur Administratoren).
    assert '"siren"' not in source
    assert "siren." not in source
    assert "formatEntityName(" not in source


def test_card_file_defines_custom_element() -> None:
    source = _source(CARD_FILE)
    assert 'customElements.define("hauswacht-einstellungen-card"' in source
    assert "window.customCards" in source
    # Regression 0.15.0: formatEntityName lieferte je nach Version nur "entity"
    assert "formatEntityName(" not in source


def test_every_card_has_visual_editor() -> None:
    assert CARD_FILES[0] == EDITOR_FILE  # gemeinsamer Editor zuerst
    for name in CARD_FILES[1:]:
        source = _source(name)
        assert "static getConfigElement()" in source, name
        assert "static editorSchema(" in source, name
    assert 'customElements.define("hauswacht-card-editor"' in _source(EDITOR_FILE)


def test_alarm_card_editor_keeps_safety_out_of_card_config() -> None:
    """Unscharf/Alarm beenden nicht ausblendbar, PIN-Regeln nicht in der Karte."""
    source = _source("hauswacht-alarm-card.js")
    start = source.index("const DEFAULTS = {")
    defaults = source[start : source.index("};", start)]
    for forbidden in ("pin", "unscharf_knopf", "alarm_beenden", "end_alarm"):
        assert forbidden not in defaults, forbidden


async def test_panel_registered_for_admins(hass: HomeAssistant) -> None:
    hass.config.components.add("frontend")
    with (
        patch.object(hass, "http", MagicMock()),
        patch(
            "homeassistant.components.panel_custom.async_register_panel", new=AsyncMock()
        ) as register,
    ):
        await async_register_panel(hass, "1.2.3")
    kwargs = register.await_args.kwargs
    assert kwargs["frontend_url_path"] == PANEL_URL_PATH
    assert kwargs["require_admin"] is True
    assert kwargs["module_url"] == f"/hauswacht/{PANEL_FILE}?v=1.2.3"


async def test_hidden_panel_stays_reachable(hass: HomeAssistant) -> None:
    """0.61: „In der Seitenleiste zeigen“ aus – die Seite gibt es weiter, nur ohne Eintrag."""
    hass.config.components.add("frontend")
    with (
        patch.object(hass, "http", MagicMock()),
        patch(
            "homeassistant.components.panel_custom.async_register_panel", new=AsyncMock()
        ) as register,
    ):
        await async_register_panel(hass, "1.2.3", sidebar=False)
    kwargs = register.await_args.kwargs
    assert kwargs["frontend_url_path"] == PANEL_URL_PATH
    assert kwargs["sidebar_title"] is None
    assert kwargs["sidebar_icon"] is None
    assert kwargs["require_admin"] is True


def test_device_page_links_to_settings_page() -> None:
    from custom_components.hauswacht.entity import PAGE_URL  # noqa: PLC0415

    assert f"homeassistant://{PANEL_URL_PATH}" == PAGE_URL


async def test_panel_skipped_without_frontend(hass: HomeAssistant) -> None:
    with patch(
        "homeassistant.components.panel_custom.async_register_panel", new=AsyncMock()
    ) as register:
        await async_register_panel(hass, "1.2.3")
    register.assert_not_awaited()


def test_panel_file_exists() -> None:
    import custom_components.hauswacht.frontend as fe  # noqa: PLC0415

    assert (Path(fe.__file__).parent / PANEL_FILE).is_file()
