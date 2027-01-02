"""Config flow for Joyonway spa controllers."""

from __future__ import annotations

import asyncio
import contextlib
from dataclasses import dataclass
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
)
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .adapters import ADAPTERS, get_adapter
from .adapters.base import format_board_version
from .const import (
    CONF_MODEL,
    DEFAULT_HOST,
    DEFAULT_MODEL,
    DEFAULT_PORT,
    DOMAIN,
)
from .protocol import find_frames_with_indices, is_broadcast, unescape_frame

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST, default=DEFAULT_HOST): str,
        vol.Required(CONF_PORT, default=DEFAULT_PORT): int,
    }
)

# Order in which adapters are probed against an observed broadcast frame.
# P25B85 and P25B37 share the same broadcast signature, so the more common
# P25B85 is tried first; the user can correct this on the confirmation step.
DETECTION_PRIORITY: tuple[str, ...] = ("P25B85", "P25B37", "P23B32", "P20B29")


def _model_schema(default: str | None = None) -> vol.Schema:
    """Build the model selector schema dynamically from available adapters."""
    options = sorted(ADAPTERS.keys())
    selector = SelectSelector(
        SelectSelectorConfig(
            options=options,
            mode=SelectSelectorMode.DROPDOWN,
        )
    )
    field = (
        vol.Required(CONF_MODEL, default=default)
        if default
        else vol.Required(CONF_MODEL)
    )
    return vol.Schema({field: selector})


def _match_model(raw_frame: bytes) -> str | None:
    """Return the model whose adapter claims this raw broadcast frame.

    Uses each adapter's own ``matches_signature`` so that config-flow detection
    and runtime frame parsing can never disagree.
    """
    for model in (*DETECTION_PRIORITY, *sorted(ADAPTERS)):
        try:
            adapter = get_adapter(model)
        except ValueError:  # pragma: no cover - registry mismatch
            continue
        logical = unescape_frame(raw_frame)
        if adapter.matches_signature(logical):
            return model
    return None


def _match_unsupported_board_version(raw_frame: bytes) -> tuple[str, str] | None:
    """Return (model, board version) for a known model on an unverified board."""
    for model in (*DETECTION_PRIORITY, *sorted(ADAPTERS)):
        try:
            adapter = get_adapter(model)
        except ValueError:  # pragma: no cover - registry mismatch
            continue
        logical = unescape_frame(raw_frame)
        version = adapter.unsupported_board_version(logical)
        if version is not None:
            return model, format_board_version(version)
    return None


@dataclass(frozen=True)
class DetectionResult:
    """Outcome of probing the bridge for a broadcast frame."""

    connected: bool
    no_data: bool = False
    model: str | None = None
    unsupported_model: str | None = None
    board_version: str | None = None


async def _detect_model(host: str, port: int, timeout: float = 5.0) -> DetectionResult:
    """Probe the bridge and identify the controller from a broadcast frame."""
    try:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port), timeout=timeout
        )
    except (OSError, asyncio.TimeoutError) as err:
        _LOGGER.debug("Connection test and detect %s:%s failed: %s", host, port, err)
        return DetectionResult(connected=False)

    try:
        # Read stream until we find a full broadcast frame
        buf = bytearray()
        end_time = asyncio.get_running_loop().time() + timeout

        while asyncio.get_running_loop().time() < end_time:
            time_left = end_time - asyncio.get_running_loop().time()
            if time_left <= 0:
                break

            chunk = await asyncio.wait_for(reader.read(1024), timeout=time_left)
            if not chunk:
                break

            buf.extend(chunk)
            frames = find_frames_with_indices(bytes(buf))
            for raw_frame, _ in frames:
                if not is_broadcast(raw_frame):
                    continue
                detected_model = _match_model(raw_frame)
                result = DetectionResult(connected=True, model=detected_model)
                if detected_model is None:
                    unsupported = _match_unsupported_board_version(raw_frame)
                    if unsupported is not None:
                        model, version = unsupported
                        _LOGGER.error(
                            "Unsupported controller board version %s on a '%s' from "
                            "%s:%s. Please open an issue at "
                            "https://github.com/alexbde/ha-joyonway/issues "
                            "including this frame → %s",
                            version,
                            model,
                            host,
                            port,
                            raw_frame.hex(),
                        )
                        result = DetectionResult(
                            connected=True,
                            unsupported_model=model,
                            board_version=version,
                        )
                    else:
                        _LOGGER.warning(
                            "Received an RS485 broadcast frame from %s:%s that matches "
                            "no known controller model. Please report this frame at "
                            "https://github.com/alexbde/ha-joyonway/issues → %s",
                            host,
                            port,
                            raw_frame.hex(),
                        )
                return result

        _LOGGER.debug(
            "Connected to bridge %s:%s, but received no RS485 broadcast frame (%d bytes read)",
            host,
            port,
            len(buf),
        )
        return DetectionResult(connected=True, no_data=True)
    except (OSError, asyncio.TimeoutError) as err:
        _LOGGER.debug(
            "Connected to bridge %s:%s, but RS485 read timed out or failed: %s",
            host,
            port,
            err,
        )
        return DetectionResult(connected=True, no_data=True)
    finally:
        writer.close()
        with contextlib.suppress(OSError):
            await writer.wait_closed()


class JoyonwayConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Joyonway spa controllers."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._host = ""
        self._port = DEFAULT_PORT
        self._detected_model: str | None = None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step — bridge IP and port."""
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST]
            port = user_input[CONF_PORT]

            await self.async_set_unique_id(f"{host}:{port}")
            self._abort_if_unique_id_configured()

            detection = await _detect_model(host, port)
            if detection.board_version is not None:
                return self.async_abort(
                    reason="unsupported_board_version",
                    description_placeholders={
                        "model": detection.unsupported_model or "",
                        "version": detection.board_version,
                        "issues_url": "https://github.com/alexbde/ha-joyonway/issues",
                    },
                )
            if not detection.connected:
                await self.async_set_unique_id(None)
                errors["base"] = "cannot_connect"
            elif detection.no_data:
                await self.async_set_unique_id(None)
                errors["base"] = "no_rs485_data"
            else:
                self._host = host
                self._port = port
                if detection.model in ADAPTERS:
                    self._detected_model = detection.model
                    return await self.async_step_model_confirm()
                self._detected_model = None
                return await self.async_step_model_confirm_manual()

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )

    async def async_step_model_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm the auto-detected spa model."""
        if user_input is not None:
            return self._create_entry_for_model(user_input[CONF_MODEL])

        return self.async_show_form(
            step_id="model_confirm",
            data_schema=_model_schema(default=self._detected_model),
            description_placeholders={
                "model": self._detected_model or "",
                "readme_url": "https://github.com/alexbde/ha-joyonway/blob/main/README.md",
                "issues_url": "https://github.com/alexbde/ha-joyonway/issues",
            },
        )

    async def async_step_model_confirm_manual(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manually select the spa model when auto-detection fails."""
        if user_input is not None:
            return self._create_entry_for_model(user_input[CONF_MODEL])

        return self.async_show_form(
            step_id="model_confirm_manual",
            data_schema=_model_schema(default=None),
            description_placeholders={
                "readme_url": "https://github.com/alexbde/ha-joyonway/blob/main/README.md",
                "issues_url": "https://github.com/alexbde/ha-joyonway/issues",
            },
        )

    def _create_entry_for_model(self, model: str) -> ConfigFlowResult:
        """Create the config entry for the selected model."""
        return self.async_create_entry(
            title=f"Joyonway Spa ({self._host})",
            data={
                CONF_HOST: self._host,
                CONF_PORT: self._port,
                CONF_MODEL: model,
            },
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle reconfiguration of the spa model."""
        entry = self._get_reconfigure_entry()
        current_model = entry.data.get(CONF_MODEL, DEFAULT_MODEL)

        if user_input is not None:
            return self.async_update_reload_and_abort(
                entry,
                data_updates={CONF_MODEL: user_input[CONF_MODEL]},
            )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_model_schema(default=current_model),
            description_placeholders={
                "readme_url": "https://github.com/alexbde/ha-joyonway/blob/main/README.md",
                "issues_url": "https://github.com/alexbde/ha-joyonway/issues",
            },
        )
