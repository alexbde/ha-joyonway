# ruff: noqa: E402
"""Tests for the Joyonway config flow and options flow."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
import sys
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

pytest.importorskip("homeassistant")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from custom_components.joyonway.config_flow import (
    DetectionResult,
    JoyonwayConfigFlow,
    _detect_model,
)
from custom_components.joyonway.const import (
    CONF_MODEL,
)
from homeassistant.const import CONF_HOST, CONF_PORT


@pytest.mark.asyncio
async def test_detect_model_success() -> None:
    """Test connection helper when TCP connection succeeds."""
    from unittest.mock import AsyncMock

    mock_reader = MagicMock()
    mock_reader.read = AsyncMock(
        return_value=bytes([0x1A, 0xFF, 0x01, 0x3C, 0xD2, 0xB4, 0xFF, 0x08, 0x03, 0x1D])
    )
    mock_writer = MagicMock()
    mock_writer.close = MagicMock()
    mock_writer.wait_closed = AsyncMock()

    with patch(
        "asyncio.open_connection", return_value=(mock_reader, mock_writer)
    ) as mock_open:
        result = await _detect_model("127.0.0.1", 8899)
        assert result.model == "P25B85"
        mock_open.assert_called_once_with("127.0.0.1", 8899)
        mock_writer.close.assert_called_once()
        mock_writer.wait_closed.assert_awaited_once()


@pytest.mark.asyncio
async def test_detect_model_failure() -> None:
    """Test connection helper when TCP connection fails."""
    with patch(
        "asyncio.open_connection", side_effect=OSError("connection refused")
    ) as mock_open:
        result = await _detect_model("127.0.0.1", 8899)
        assert result.connected is False
        mock_open.assert_called_once_with("127.0.0.1", 8899)


@pytest.mark.asyncio
async def test_detect_model_empty_stream() -> None:
    """Test connection helper when connection succeeds but stream returns no data."""
    mock_reader = MagicMock()
    mock_reader.read = AsyncMock(return_value=b"")
    mock_writer = MagicMock()
    mock_writer.close = MagicMock()
    mock_writer.wait_closed = AsyncMock()

    with patch(
        "asyncio.open_connection", return_value=(mock_reader, mock_writer)
    ) as mock_open:
        result = await _detect_model("127.0.0.1", 8899)
        assert result.connected is True
        assert result.no_data is True
        mock_open.assert_called_once_with("127.0.0.1", 8899)
        mock_writer.close.assert_called_once()
        mock_writer.wait_closed.assert_awaited_once()


@pytest.mark.asyncio
async def test_detect_model_read_timeout_closes_writer() -> None:
    """Test TCP socket is closed cleanly when RS485 read times out."""
    mock_reader = MagicMock()
    mock_reader.read = AsyncMock(side_effect=asyncio.TimeoutError)
    mock_writer = MagicMock()
    mock_writer.close = MagicMock()
    mock_writer.wait_closed = AsyncMock(side_effect=OSError("closed"))

    with patch(
        "asyncio.open_connection", return_value=(mock_reader, mock_writer)
    ) as mock_open:
        result = await _detect_model("127.0.0.1", 8899)
        assert result.connected is True
        assert result.no_data is True
        mock_open.assert_called_once_with("127.0.0.1", 8899)
        mock_writer.close.assert_called_once()
        mock_writer.wait_closed.assert_awaited_once()


@pytest.mark.asyncio
async def test_config_flow_user_step_init() -> None:
    """Test config flow step user initializes with correct schema."""
    flow = JoyonwayConfigFlow()
    flow.hass = MagicMock()

    result = await flow.async_step_user()
    assert result["type"] == "form"
    assert result["step_id"] == "user"
    assert not result["errors"]


@pytest.mark.asyncio
async def test_config_flow_user_step_success() -> None:
    """Test config flow step user transitions to confirmation step on valid connection."""
    flow = JoyonwayConfigFlow()
    flow.hass = MagicMock()

    # Mock unique ID methods
    flow.async_set_unique_id = AsyncMock(return_value="127.0.0.1:8899")
    flow._abort_if_unique_id_configured = MagicMock()

    user_input = {
        CONF_HOST: "127.0.0.1",
        CONF_PORT: 8899,
    }

    with patch(
        "custom_components.joyonway.config_flow._detect_model",
        return_value=DetectionResult(connected=True, model="P25B85"),
    ) as mock_test:
        result = await flow.async_step_user(user_input)

        assert result["type"] == "form"
        assert result["step_id"] == "model_confirm"
        assert flow._host == "127.0.0.1"
        assert flow._port == 8899
        assert flow._detected_model == "P25B85"
        assert result["description_placeholders"]["model"] == "P25B85"
        assert (
            result["description_placeholders"]["readme_url"]
            == "https://github.com/alexbde/ha-joyonway/blob/main/README.md"
        )
        assert (
            result["description_placeholders"]["issues_url"]
            == "https://github.com/alexbde/ha-joyonway/issues"
        )
        mock_test.assert_called_once_with("127.0.0.1", 8899)
        flow.async_set_unique_id.assert_called_once_with("127.0.0.1:8899")
        flow._abort_if_unique_id_configured.assert_called_once()


@pytest.mark.asyncio
async def test_config_flow_user_step_cannot_connect() -> None:
    """Test config flow step user returns error on connection failure."""
    flow = JoyonwayConfigFlow()
    flow.hass = MagicMock()

    flow.async_set_unique_id = AsyncMock()
    flow._abort_if_unique_id_configured = MagicMock()

    user_input = {
        CONF_HOST: "127.0.0.1",
        CONF_PORT: 8899,
    }

    with patch(
        "custom_components.joyonway.config_flow._detect_model",
        return_value=DetectionResult(connected=False),
    ):
        result = await flow.async_step_user(user_input)

        assert result["type"] == "form"
        assert result["step_id"] == "user"
        assert result["errors"] == {"base": "cannot_connect"}
        assert [c.args[0] for c in flow.async_set_unique_id.await_args_list] == [
            "127.0.0.1:8899",
            None,
        ]


@pytest.mark.asyncio
async def test_config_flow_user_step_no_rs485_data() -> None:
    """Test config flow step user reports no_rs485_data and clears unique_id on silent bus."""
    flow = JoyonwayConfigFlow()
    flow.hass = MagicMock()

    flow.async_set_unique_id = AsyncMock()
    flow._abort_if_unique_id_configured = MagicMock()

    user_input = {
        CONF_HOST: "127.0.0.1",
        CONF_PORT: 8899,
    }

    with patch(
        "custom_components.joyonway.config_flow._detect_model",
        return_value=DetectionResult(connected=True, no_data=True),
    ):
        result = await flow.async_step_user(user_input)

        assert result["type"] == "form"
        assert result["step_id"] == "user"
        assert result["errors"] == {"base": "no_rs485_data"}
        assert [c.args[0] for c in flow.async_set_unique_id.await_args_list] == [
            "127.0.0.1:8899",
            None,
        ]


@pytest.mark.asyncio
async def test_detect_model_p23b32() -> None:
    """Test connection helper when TCP connection succeeds and signature is P23B32."""
    mock_reader = MagicMock()
    mock_reader.read = AsyncMock(
        return_value=bytes([0x1A, 0xFF, 0x01, 0x3C, 0xD2, 0xB4, 0xFF, 0x08, 0x02, 0x1D])
    )
    mock_writer = MagicMock()
    mock_writer.close = MagicMock()
    mock_writer.wait_closed = AsyncMock()

    with patch(
        "asyncio.open_connection", return_value=(mock_reader, mock_writer)
    ) as mock_open:
        result = await _detect_model("127.0.0.1", 8899)
        assert result.model == "P23B32"
        mock_open.assert_called_once_with("127.0.0.1", 8899)
        mock_writer.close.assert_called_once()
        mock_writer.wait_closed.assert_awaited_once()


@pytest.mark.asyncio
async def test_detect_model_unknown_signature() -> None:
    """Test connection helper when connection succeeds but signature is unrecognized."""
    mock_reader = MagicMock()
    mock_reader.read = AsyncMock(
        return_value=bytes([0x1A, 0xFF, 0x01, 0x3C, 0xD2, 0xB4, 0xFF, 0x08, 0x09, 0x1D])
    )
    mock_writer = MagicMock()
    mock_writer.close = MagicMock()
    mock_writer.wait_closed = AsyncMock()

    with patch(
        "asyncio.open_connection", return_value=(mock_reader, mock_writer)
    ) as mock_open:
        result = await _detect_model("127.0.0.1", 8899)
        assert result.connected is True
        assert result.model is None
        assert result.board_version is None
        mock_open.assert_called_once_with("127.0.0.1", 8899)
        mock_writer.close.assert_called_once()
        mock_writer.wait_closed.assert_awaited_once()


@pytest.mark.asyncio
async def test_config_flow_model_confirm_creates_entry() -> None:
    """Test model confirmation step successfully creates config entry."""
    flow = JoyonwayConfigFlow()
    flow.hass = MagicMock()

    flow._host = "127.0.0.1"
    flow._port = 8899

    user_input = {
        CONF_MODEL: "P25B85",
    }

    result = await flow.async_step_model_confirm(user_input)
    assert result["type"] == "create_entry"
    assert result["title"] == "Joyonway Spa (127.0.0.1)"
    assert result["data"] == {
        CONF_HOST: "127.0.0.1",
        CONF_PORT: 8899,
        CONF_MODEL: "P25B85",
    }


@pytest.mark.asyncio
async def test_config_flow_model_confirm_unknown_signature() -> None:
    """Test model confirmation manual step is shown if signature was unknown."""
    flow = JoyonwayConfigFlow()
    flow.hass = MagicMock()

    flow.async_set_unique_id = AsyncMock(return_value="127.0.0.1:8899")
    flow._abort_if_unique_id_configured = MagicMock()

    user_input = {
        CONF_HOST: "127.0.0.1",
        CONF_PORT: 8899,
    }

    with patch(
        "custom_components.joyonway.config_flow._detect_model",
        return_value=DetectionResult(connected=True),
    ) as mock_detect:
        result = await flow.async_step_user(user_input)

        assert result["type"] == "form"
        assert result["step_id"] == "model_confirm_manual"
        assert flow._detected_model is None
        mock_detect.assert_called_once_with("127.0.0.1", 8899)


@pytest.mark.asyncio
async def test_config_flow_model_confirm_manual_creates_entry() -> None:
    """Test manual model confirmation step successfully creates config entry."""
    flow = JoyonwayConfigFlow()
    flow.hass = MagicMock()

    flow._host = "127.0.0.1"
    flow._port = 8899

    user_input = {
        CONF_MODEL: "P23B32",
    }

    result = await flow.async_step_model_confirm_manual(user_input)
    assert result["type"] == "create_entry"
    assert result["title"] == "Joyonway Spa (127.0.0.1)"
    assert result["data"] == {
        CONF_HOST: "127.0.0.1",
        CONF_PORT: 8899,
        CONF_MODEL: "P23B32",
    }


@pytest.mark.asyncio
async def test_reconfigure_flow_shows_current_model() -> None:
    """Test reconfigure flow step shows the form with the current model as default."""
    flow = JoyonwayConfigFlow()
    flow.hass = MagicMock()

    mock_entry = MagicMock()
    mock_entry.data = {CONF_MODEL: "P23B32"}
    flow._get_reconfigure_entry = MagicMock(return_value=mock_entry)

    result = await flow.async_step_reconfigure()
    assert result["type"] == "form"
    assert result["step_id"] == "reconfigure"
    assert CONF_MODEL in result["data_schema"].schema


@pytest.mark.asyncio
async def test_reconfigure_flow_updates_model() -> None:
    """Test reconfigure flow updates entry data and aborts."""
    flow = JoyonwayConfigFlow()
    flow.hass = MagicMock()

    mock_entry = MagicMock()
    mock_entry.data = {CONF_MODEL: "P23B32"}
    flow._get_reconfigure_entry = MagicMock(return_value=mock_entry)

    flow.async_update_reload_and_abort = MagicMock(
        return_value={"type": "abort", "reason": "reconfigure_successful"}
    )

    user_input = {CONF_MODEL: "P25B85"}
    result = await flow.async_step_reconfigure(user_input)

    assert result["type"] == "abort"
    assert result["reason"] == "reconfigure_successful"
    flow.async_update_reload_and_abort.assert_called_once_with(
        mock_entry,
        data_updates={CONF_MODEL: "P25B85"},
    )


def _collect_key_paths(obj: dict, prefix: str = "") -> set[str]:
    paths: set[str] = set()
    for key, value in obj.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            paths |= _collect_key_paths(value, path)
        else:
            paths.add(path)
    return paths


def test_translations_match_strings_json() -> None:
    """Ensure all locale translation files match strings.json keys (including abort/error keys)."""
    comp_dir = ROOT / "custom_components" / "joyonway"
    strings = json.loads((comp_dir / "strings.json").read_text(encoding="utf-8"))
    expected_keys = _collect_key_paths(strings)

    assert "config.abort.already_in_progress" in expected_keys
    assert "config.error.no_rs485_data" in expected_keys

    for locale in ("en", "de", "fr", "pl"):
        locale_path = comp_dir / "translations" / f"{locale}.json"
        locale_data = json.loads(locale_path.read_text(encoding="utf-8"))
        assert _collect_key_paths(locale_data) == expected_keys, (
            f"Translation keys mismatch in {locale}.json"
        )
