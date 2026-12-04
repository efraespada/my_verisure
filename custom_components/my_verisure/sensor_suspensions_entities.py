"""Open reported suspension information from the installation and detectors."""

from .coordinator import MyVerisureDataUpdateCoordinator
from .core.application.sensor_suspensions import SENSOR_SUSPENSIONS_UNAVAILABLE
from .private_installation_entities import PrivateInstallationDeviceLinkButton


class SensorSuspensionsButton(PrivateInstallationDeviceLinkButton):
    _attr_translation_key = "open_sensor_suspensions"
    _attr_icon = "mdi:sensor"
    unauthenticated = "Open reported Verisure sensor suspensions as a Home Assistant administrator"
    unavailable = SENSOR_SUSPENSIONS_UNAVAILABLE
    anchor = "#sensor-suspensions"
    notification = "sensor_suspensions"
    titles = ("Verisure sensor suspensions", "Suspensiones de sensores Verisure")
    labels = ("Open sensor suspensions in My Verisure", "Abrir las suspensiones en My Verisure")

    @staticmethod
    def supported(coordinator: MyVerisureDataUpdateCoordinator) -> bool:
        return coordinator.sensor_suspensions_scope() is not None

    @staticmethod
    def references(coordinator: MyVerisureDataUpdateCoordinator) -> tuple[str, ...]:
        scope = coordinator.sensor_suspensions_scope()
        return tuple(target.reference for target in scope.targets) if scope is not None else ()

    @property
    def available(self) -> bool:
        return self.supported(self.coordinator) if self._reference is None else super().available

    def link_anchor(self) -> str:
        return self.anchor if self._reference is None else f"{self.anchor}-{self._reference.removeprefix('physical_')}"
