import asyncio
import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady

from .api import Air352ApiClient, Air352AuthError, Air352ConnectionError, Air352ApiError
from .const import DOMAIN, CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)


class Air352Coordinator(DataUpdateCoordinator):

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: Air352ApiClient) -> None:
        super().__init__(
            hass, _LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(
                seconds=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ),
        )
        self.api = api
        self.devices: list[dict] = []
        self.device_infos: dict[str, dict] = {}
        self.control_locks: dict[str, asyncio.Lock] = {}

    async def async_setup(self) -> None:
        """Log in and fetch the device list.

        Network failures raise ConfigEntryNotReady so Home Assistant retries the
        setup on its own instead of leaving the entry in a failed state.
        """
        try:
            await self.api.authenticate()
            self.devices = await self.api.get_device_list()
            tasks = [self.api.get_device_info(d["iotId"]) for d in self.devices]
            infos = await asyncio.gather(*tasks, return_exceptions=True)
            for dev, info in zip(self.devices, infos):
                if isinstance(info, dict):
                    self.device_infos[dev["iotId"]] = info
        except Air352AuthError as e:
            raise ConfigEntryAuthFailed(str(e)) from e
        except (Air352ConnectionError, Air352ApiError) as e:
            raise ConfigEntryNotReady(f"352 cloud unavailable: {e}") from e

    async def _async_update_data(self) -> dict[str, dict]:
        try:
            tasks = [self.api.get_device_properties(d["iotId"]) for d in self.devices]
            results = await asyncio.gather(*tasks, return_exceptions=True)
        except Air352AuthError as e:
            raise ConfigEntryAuthFailed(str(e)) from e
        except (Air352ConnectionError, Air352ApiError) as e:
            raise UpdateFailed(str(e)) from e

        if results and all(isinstance(r, Exception) for r in results):
            if any(isinstance(r, Air352AuthError) for r in results):
                raise ConfigEntryAuthFailed(str(results[0]))
            raise UpdateFailed(f"All devices failed to update: {results[0]}")

        data = {}
        for dev, result in zip(self.devices, results):
            iot_id = dev["iotId"]
            if isinstance(result, Exception):
                _LOGGER.warning("Failed to get properties for %s: %s", iot_id, result)
                data[iot_id] = {}
            else:
                # Raw property dump, to find out which properties a model reports.
                # Enable debug logging for the integration to see it.
                _LOGGER.debug("Raw properties for %s (%s): %s",
                              iot_id, dev.get("categoryKey"), result)
                data[iot_id] = result
        return data
