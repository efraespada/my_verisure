"""Config flow for My Verisure integration."""

from __future__ import annotations

import asyncio
from collections import Counter
from hashlib import sha256
from pathlib import Path
from time import monotonic
from typing import Any

import probatio

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.data_entry_flow import UnknownFlow
from homeassistant.helpers.selector import (
    SelectSelector, SelectSelectorConfig, SelectSelectorMode,
    TextSelector, TextSelectorConfig, TextSelectorType,
)

from .core.application.exceptions import (
    MyVerisureAuthenticationError,
    MyVerisureConnectionError,
    MyVerisureDeviceAuthorizationError,
    MyVerisureError,
    MyVerisureOTPError,
    MyVerisurePersistenceError,
    MyVerisureServiceBlockedError,
    MyVerisureTimeoutError,
)
from homeassistant.helpers.storage import STORAGE_DIR

from .core.dependency_injection.composition_root import (
    CompositionRoot,
    build_my_verisure_composition_root,
)
from .core.file_manager import FileManager
from .core.use_cases.interfaces.auth_use_case import AuthUseCase
from .core.use_cases.interfaces.installation_use_case import InstallationUseCase
from .core.use_cases.interfaces.create_dummy_camera_images_use_case import CreateDummyCameraImagesUseCase
from .core.session_manager import SessionManager
from .core.application.otp_code_policy import is_valid_otp_code
from .core.application.polling import (
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    is_valid_scan_interval,
    normalize_scan_interval,
)
from .core.application.auth_flow_transactions import AuthFlowTransactionService
from .core.application.key_rename import KeyRenameChallenge, KeyRenameVerificationRequired
from .core.application.management import ManagementAction, ManagementError, validate_key_alias
from .wifi_config_flow import WifiConfigFlow
from .codewords_config_flow import CodewordsConfigFlow
from . import user_pin_config_flow as pin_forms
from .user_pin_config_flow import UserPinConfigFlow
from .terminals_config_flow import TerminalsConfigFlow
from .visits_config_flow import VisitsConfigFlow
from .batteries_config_flow import BatteriesConfigFlow
from .keyring import async_key_rename_options, key_device_identity
from .key_activation_config_flow import KeyActivationConfigFlow
from .key_assignment_config_flow import KeyAssignmentConfigFlow
from .key_tracking_config_flow import KeyTrackingConfigFlow
from .inbox_read_config_flow import InboxReadConfigFlow
from .core.application.inbox_read_state import InboxSelection
from .core.application.management_access import (
    AUTOMATION_WRITE_ACTIONS, ManagementAccess, parse_automation_actions,
)
from .core.application.models.camera_refresh import CameraRefresh
from .coordinator import MyVerisureDataUpdateCoordinator
from .core.const import (
    CONF_USER,
    CONF_PASSWORD,
    CONF_INSTALLATION_ID,
    CONF_PHONE_ID,
    CONF_OTP_CODE,
    DOMAIN,
    LOGGER,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    CONF_AUTO_ARM_PERIMETER_WITH_INTERNAL,
    CONF_DEV_MODE,
    CONF_PUSH_ENABLED,
    CONF_NOTIFICATION_OBSERVATION,
    CONF_PUSH_STATE_REFRESH,
    CONF_EXTERNAL_PHOTO_UPDATES,
    CONF_ADVANCED_EVENT_BUS,
    CONF_MANAGEMENT_ENABLED,
    CONF_AUTOMATION_ACTIONS,
)


class MyVerisureConfigFlowHandler(
    ConfigFlow, domain=DOMAIN  # type: ignore[call-arg]  # HA registers domain via __init_subclass__
):
    """Handle a config flow for My Verisure."""

    VERSION = 1

    user: str
    password: str
    auth_use_case: Any
    session_manager: Any
    installation_use_case: Any
    composition_root: CompositionRoot | None = None
    _otp_error: bool = False
    _otp_phones: list[dict[str, Any]] = []
    _installations: list[Any] = []
    _reauth_mode: bool = False

    def __init__(self) -> None:
        """Initialize isolated mutable state for one config flow instance."""
        super().__init__()
        self._otp_phones = []
        self._installations = []
        self._reauth_session_snapshot: dict[str, object] | None = None
        self._reauth_session_bytes: bytes | None = None
        self._reauth_entry_data: dict[str, Any] | None = None
        self._auth_flow_transactions = AuthFlowTransactionService()
        self._key_rename_options: dict[str, str] = {}
        self._key_rename_challenge: KeyRenameChallenge | None = None
        self._key_rename_expiry: asyncio.TimerHandle | None = None
        self._key_device_id: str | None = None
        self._key_device_deadline = 0.0
        self._key_device_session: bytes | None = None
        self._key_device_expiry: asyncio.TimerHandle | None = None
        self._key_activation_flow: KeyActivationConfigFlow | None = None
        self._key_assignment_flow: KeyAssignmentConfigFlow | None = None
        self._key_tracking_flow: KeyTrackingConfigFlow | None = None
        self._inbox_read_flow: InboxReadConfigFlow | None = None
        self._wifi_flow: WifiConfigFlow | None = None
        self._codewords_flow: CodewordsConfigFlow | None = None
        self._user_pin_flow: UserPinConfigFlow | None = None
        self._terminals_flow: TerminalsConfigFlow | None = None
        self._visits_flow: VisitsConfigFlow | None = None
        self._batteries_flow: BatteriesConfigFlow | None = None

    @staticmethod
    def _mask_phone(phone: str) -> str:
        """Expose only a short suffix of a phone in the HA form."""
        digits = "".join(character for character in phone if character.isdigit())
        return f"••••{digits[-2:]}" if len(digits) >= 2 else "[REDACTED]"

    async def _async_cleanup_initial_flow(self) -> bool:
        """Delegate entry-scoped cleanup to the application transaction service."""
        if self.context.get("entry_id") is not None or self.composition_root is None:
            return True
        file_manager = self.composition_root.get(FileManager)
        session_manager = getattr(self, "session_manager", None)
        return await self._auth_flow_transactions.cleanup_initial_flow(
            file_manager, session_manager
        )

    async def _async_abort_with_cleanup(self, reason: str) -> ConfigFlowResult:
        """Verify cleanup before returning a terminal flow result."""
        if not await self._async_cleanup_initial_flow():
            LOGGER.error("Could not confirm initial-flow cleanup")
            reason = "cannot_persist"
        return super().async_abort(reason=reason)

    async def _async_cleanup_after_initial_error(self) -> ConfigFlowResult | None:
        """Confirm cleanup before redisplaying an initial-flow form."""
        if self.context.get("entry_id") is not None:
            return None
        if not await self._async_cleanup_initial_flow():
            LOGGER.error("Could not confirm initial-flow cleanup")
            return await self._async_abort_with_cleanup(reason="cannot_persist")
        return None

    def _reset_initial_flow_runtime(self) -> None:
        """Drop references to an entry-scoped runtime after initial cleanup."""
        self.composition_root = None
        self.auth_use_case = None
        self.session_manager = None
        self.installation_use_case = None

    def _ensure_composition(self) -> CompositionRoot:
        """Create the isolated composition used by this configuration flow."""
        if self.composition_root is None:
            entry_id = self.context.get("entry_id")
            session_identity = (
                str(entry_id) if entry_id else f"flow_{self.flow_id}"
            )
            project_root = Path(self.hass.config.path(STORAGE_DIR)) / f"my_verisure_{session_identity}"
            self.composition_root = build_my_verisure_composition_root(
                project_root=project_root,
            )
        return self.composition_root

    async def _async_ensure_composition(self) -> CompositionRoot:
        """Build the composition without blocking the Home Assistant event loop."""
        return await self.hass.async_add_executor_job(self._ensure_composition)

    async def _async_get_available_phones(self) -> list[dict[str, Any]]:
        """Read phone destinations off the Home Assistant event loop."""
        try:
            return await self.hass.async_add_executor_job(
                self.auth_use_case.get_available_phones
            )
        except BaseException:
            self.auth_use_case.invalidate_otp_challenge()
            raise

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> MyVerisureOptionsFlowHandler:
        """Get the options flow for this handler."""
        return MyVerisureOptionsFlowHandler()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self.user = user_input[CONF_USER]
            self.password = user_input[CONF_PASSWORD]
            
            root = await self._async_ensure_composition()
            self.auth_use_case = root.get(AuthUseCase)
            self.session_manager = root.get(SessionManager)
            self.installation_use_case = root.get(InstallationUseCase)

            try:
                # Perform login using auth use case
                auth_result = await self.auth_use_case.login(self.user, self.password)
                
                if auth_result.success:
                    return await self.async_step_installation()
                else:
                    errors["base"] = "invalid_auth"

            except MyVerisureAuthenticationError:
                LOGGER.warning("Invalid credentials for My Verisure")
                errors["base"] = "invalid_auth"
            except MyVerisureTimeoutError:
                LOGGER.warning("Authentication request timed out")
                errors["base"] = "cannot_connect"
            except MyVerisureConnectionError:
                LOGGER.warning("Connection error to My Verisure")
                errors["base"] = "cannot_connect"
            except MyVerisurePersistenceError:
                LOGGER.error("Authentication session could not be persisted")
                errors["base"] = "cannot_persist"
            except MyVerisureOTPError:
                LOGGER.warning("OTP authentication required")
                self._otp_error = True
                return await self.async_step_phone_selection()
            except MyVerisureError:
                LOGGER.warning("Unexpected authentication error")
                errors["base"] = "unknown"
            # Authentication errors must clear temporary flow artifacts before retry.
            if errors:
                cleanup_result = await self._async_cleanup_after_initial_error()
                if cleanup_result is not None:
                    return cleanup_result
                self._reset_initial_flow_runtime()

            # Don't clear dependencies here - they're needed for the next step

        return self.async_show_form(
            step_id="user",
            data_schema=probatio.Schema(
                {
                    probatio.Required(CONF_USER): str,
                    probatio.Required(CONF_PASSWORD): str,
                }
            ),
            errors=errors,
        )

    async def async_step_phone_selection(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle phone selection for OTP."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                phone_id = int(user_input[CONF_PHONE_ID])
                phones = self._otp_phones or [
                    dict(phone)
                    for phone in await self._async_get_available_phones()
                ]
                selected_phone = next(
                    (phone for phone in phones if int(phone.get("id", -1)) == phone_id),
                    None,
                )
                if selected_phone is None:
                    errors["base"] = "otp_invalid_phone"
                elif not self.auth_use_case.select_phone(phone_id):
                    errors["base"] = "otp_invalid_phone"
                else:
                    record_id = selected_phone.get("record_id")
                    if (
                        isinstance(record_id, bool)
                        or not isinstance(record_id, int)
                        or record_id < 0
                    ):
                        errors["base"] = "otp_data_missing"
                    elif await self.auth_use_case.send_otp(record_id):
                        return await self.async_step_otp_verification()
                    else:
                        errors["base"] = "otp_failed"
            except asyncio.CancelledError:
                self.auth_use_case.invalidate_otp_challenge()
                raise
            except MyVerisureTimeoutError:
                self.auth_use_case.invalidate_otp_challenge()
                LOGGER.warning("Authentication request timed out")
                errors["base"] = "cannot_connect"
            except MyVerisureConnectionError:
                self.auth_use_case.invalidate_otp_challenge()
                errors["base"] = "cannot_connect"
            except MyVerisureOTPError:
                self.auth_use_case.invalidate_otp_challenge()
                errors["base"] = "otp_failed"
            except (TypeError, ValueError, KeyError):
                self.auth_use_case.invalidate_otp_challenge()
                errors["base"] = "otp_invalid_phone"
            except Exception:
                self.auth_use_case.invalidate_otp_challenge()
                LOGGER.error("OTP phone selection failed")
                errors["base"] = "unknown"

        try:
            phones = [
                dict(phone)
                for phone in await self._async_get_available_phones()
            ]
            self._otp_phones = phones
            if not phones:
                LOGGER.error("No phone numbers available for required OTP")
                return self.async_show_form(
                    step_id="phone_selection",
                    data_schema=probatio.Schema({}),
                    errors={"base": "otp_no_phone_destinations"},
                )

            phone_options = {
                str(phone["id"]): self._mask_phone(str(phone.get("phone", "")))
                for phone in phones
                if phone.get("id") is not None
            }
            if not phone_options:
                return self.async_show_form(
                    step_id="phone_selection",
                    data_schema=probatio.Schema({}),
                    errors={"base": "otp_no_phone_destinations"},
                )
        except asyncio.CancelledError:
            self.auth_use_case.invalidate_otp_challenge()
            raise
        except MyVerisureConnectionError:
            return self.async_show_form(
                step_id="phone_selection",
                data_schema=probatio.Schema({}),
                errors={"base": "cannot_connect"},
            )
        except MyVerisureError:
            return self.async_show_form(
                step_id="phone_selection",
                data_schema=probatio.Schema({}),
                errors={"base": "unknown"},
            )
        except Exception:
            LOGGER.error("OTP phone lookup failed")
            return self.async_show_form(
                step_id="phone_selection",
                data_schema=probatio.Schema({}),
                errors={"base": "unknown"},
            )

        return self.async_show_form(
            step_id="phone_selection",
            data_schema=probatio.Schema(
                {
                    probatio.Required(CONF_PHONE_ID): probatio.In(phone_options),
                }
            ),
            errors=errors,
        )

    async def async_step_otp_verification(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle OTP verification."""
        errors: dict[str, str] = {}

        if user_input is not None:
            otp_code = user_input[CONF_OTP_CODE]

            if not is_valid_otp_code(otp_code):
                self.auth_use_case.invalidate_otp_challenge()
                errors["base"] = "otp_invalid"
                return self.async_show_form(
                    step_id="otp_verification",
                    data_schema=probatio.Schema({probatio.Required(CONF_OTP_CODE): str}),
                    errors=errors,
                )

            try:
                auth_result = await self.auth_use_case.verify_otp(otp_code)
                if auth_result.success:
                    self.session_manager = (await self._async_ensure_composition()).get(
                        SessionManager
                    )
                    if self._reauth_mode:
                        return await self._finish_reauthentication()
                    if not self.session_manager.is_session_valid():
                        if not await self._auth_flow_transactions.async_fail_closed_reauthentication(
                            self.session_manager
                        ):
                            errors["base"] = "cannot_persist"
                        else:
                            errors["base"] = "authentication_required"
                    else:
                        return await self.async_step_installation()
                else:
                    errors["base"] = "otp_invalid"
            except MyVerisureAuthenticationError:
                rollback_result = await self._rollback_or_abort_reauthentication() if self._reauth_mode else None
                if rollback_result is not None:
                    return rollback_result
                errors["base"] = "authentication_required"
            except MyVerisureDeviceAuthorizationError:
                rollback_result = await self._rollback_or_abort_reauthentication() if self._reauth_mode else None
                if rollback_result is not None:
                    return rollback_result
                errors["base"] = "authentication_required"
            except MyVerisureOTPError as error:
                if self._reauth_mode and not error.retryable:
                    rollback_result = await self._rollback_or_abort_reauthentication()
                    if rollback_result is not None:
                        return rollback_result
                errors["base"] = "otp_invalid"
            except MyVerisureTimeoutError:
                rollback_result = await self._rollback_or_abort_reauthentication() if self._reauth_mode else None
                if rollback_result is not None:
                    return rollback_result
                LOGGER.warning("Authentication request timed out")
                errors["base"] = "cannot_connect"
            except MyVerisureConnectionError:
                rollback_result = await self._rollback_or_abort_reauthentication() if self._reauth_mode else None
                if rollback_result is not None:
                    return rollback_result
                errors["base"] = "cannot_connect"
            except MyVerisurePersistenceError:
                rollback_result = await self._rollback_or_abort_reauthentication() if self._reauth_mode else None
                if rollback_result is not None:
                    return rollback_result
                LOGGER.error("Authentication session could not be persisted")
                errors["base"] = "cannot_persist"
                if not self._reauth_mode:
                    cleanup_result = await self._async_cleanup_after_initial_error()
                    if cleanup_result is not None:
                        return cleanup_result
                    self._reset_initial_flow_runtime()
                    return await self.async_step_user()
            except asyncio.CancelledError as cancellation:
                if self._reauth_mode:
                    try:
                        await self._rollback_or_abort_reauthentication(
                            preserve_cancellation=True
                        )
                    except BaseException as rollback_error:
                        raise cancellation from rollback_error
                else:
                    try:
                        if not await self._async_cleanup_initial_flow():
                            raise RuntimeError("initial-flow cleanup could not be confirmed")
                        self._reset_initial_flow_runtime()
                    except BaseException as cleanup_error:
                        raise cancellation from cleanup_error
                raise
            except Exception:
                rollback_result = await self._rollback_or_abort_reauthentication() if self._reauth_mode else None
                if rollback_result is not None:
                    return rollback_result
                LOGGER.error("OTP verification failed")
                errors["base"] = "unknown"

        return self.async_show_form(
            step_id="otp_verification",
            data_schema=probatio.Schema(
                {
                    probatio.Required(CONF_OTP_CODE): str,
                }
            ),
            errors=errors,
        )

    async def async_step_installation(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle installation selection after confirmed authentication."""
        errors: dict[str, str] = {}
        session_manager = (await self._async_ensure_composition()).get(SessionManager)
        self.session_manager = session_manager
        self.installation_use_case = (await self._async_ensure_composition()).get(
            InstallationUseCase
        )

        if not session_manager.is_session_valid():
            return self.async_show_form(
                step_id="installation",
                data_schema=probatio.Schema({}),
                errors={"base": "authentication_required"},
            )

        if user_input is not None:
            installation_id = user_input[CONF_INSTALLATION_ID]
            try:
                installations = await self.installation_use_case.get_installations()
                self._installations = list(installations)
                installation = next(
                    (inst for inst in installations if inst.numinst == installation_id),
                    None,
                )

                if installation:
                    create_dummy_camera_images_use_case = (await self._async_ensure_composition()).get(
                        CreateDummyCameraImagesUseCase
                    )
                    camera_refresh = (
                        await create_dummy_camera_images_use_case.create_dummy_camera_images(
                            installation_id=installation_id,
                        )
                    )
                    if not (
                        isinstance(camera_refresh, CameraRefresh)
                        and camera_refresh.failed_refreshes == 0
                        and camera_refresh.successful_refreshes
                        == camera_refresh.total_cameras
                    ):
                        LOGGER.error("Initial camera persistence was incomplete")
                        cleanup_result = await self._async_cleanup_after_initial_error()
                        if cleanup_result is not None:
                            return cleanup_result
                        if self.context.get("entry_id") is None:
                            self._reset_initial_flow_runtime()
                            return await self.async_step_user()
                        errors["base"] = "cannot_persist"
                    elif self.context.get("entry_id") is None:
                        if not await self._async_cleanup_initial_flow():
                            LOGGER.error("Could not confirm initial-flow cleanup")
                            return await self._async_abort_with_cleanup(
                                reason="cannot_persist"
                            )
                        return self.async_create_entry(
                            title="My Verisure",
                            data={
                                CONF_USER: self.user,
                                CONF_PASSWORD: self.password,
                                CONF_INSTALLATION_ID: installation_id,
                                CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL,
                            },
                        )
                    elif self.context.get("entry_id") is not None:
                        return self.async_create_entry(
                            title="My Verisure",
                            data={
                                CONF_USER: self.user,
                                CONF_PASSWORD: self.password,
                                CONF_INSTALLATION_ID: installation_id,
                                CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL,
                            },
                        )
                if not installation:
                    errors["base"] = "installation_not_found"
            except MyVerisureTimeoutError:
                cleanup_result = await self._async_cleanup_after_initial_error()
                if cleanup_result is not None:
                    return cleanup_result
                LOGGER.warning("Authentication request timed out")
                errors["base"] = "cannot_connect"
            except MyVerisureConnectionError:
                cleanup_result = await self._async_cleanup_after_initial_error()
                if cleanup_result is not None:
                    return cleanup_result
                errors["base"] = "cannot_connect"
            except MyVerisureError:
                cleanup_result = await self._async_cleanup_after_initial_error()
                if cleanup_result is not None:
                    return cleanup_result
                errors["base"] = "unknown"
            except Exception:
                cleanup_result = await self._async_cleanup_after_initial_error()
                if cleanup_result is not None:
                    return cleanup_result
                LOGGER.error("Installation selection failed")
                errors["base"] = "unknown"

        try:
            installations = await self.installation_use_case.get_installations()
            self._installations = list(installations)
        except MyVerisureConnectionError:
            installations = []
            errors["base"] = "cannot_connect"
        except MyVerisureError:
            installations = []
            errors["base"] = "unknown"
        except Exception:
            LOGGER.error("Installation lookup failed")
            installations = []
            errors["base"] = "unknown"

        installation_options = {
            inst.numinst: f"Instalación {index + 1}"
            for index, inst in enumerate(installations)
        }

        return self.async_show_form(
            step_id="installation",
            data_schema=probatio.Schema(
                {
                    probatio.Required(CONF_INSTALLATION_ID): probatio.In(installation_options),
                }
            ),
            errors=errors,
        )

    async def _rollback_reauthentication(
        self, existing_entry: ConfigEntry, previous_data: dict[str, Any]
    ) -> None:
        """Delegate reauthentication rollback and confirmation."""
        await self._auth_flow_transactions.rollback_reauthentication(
            entry=existing_entry,
            previous_data=dict(self._reauth_entry_data or previous_data),
            session=self.session_manager,
            session_snapshot=self._reauth_session_snapshot,
            session_bytes=self._reauth_session_bytes,
            update_entry=self.hass.config_entries.async_update_entry,
            reload_entry=self.hass.config_entries.async_reload,
            get_entry=self.hass.config_entries.async_get_entry,
        )

    async def _rollback_or_abort_reauthentication(
        self, *, preserve_cancellation: bool = False
    ) -> ConfigFlowResult | None:
        """Rollback a reauth failure, using confirmed cleanup if needed."""
        existing_entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        if existing_entry is None:
            if preserve_cancellation:
                raise RuntimeError("reauthentication entry is unavailable")
            return await self._async_abort_with_cleanup(reason="cannot_persist")
        try:
            await asyncio.shield(
                self._rollback_reauthentication(existing_entry, dict(existing_entry.data))
            )
        except asyncio.CancelledError:
            raise
        except BaseException as rollback_error:
            try:
                safe = await asyncio.shield(
                    self._auth_flow_transactions.async_fail_closed_reauthentication(
                        self.session_manager
                    )
                )
            except BaseException:
                if preserve_cancellation:
                    raise
                LOGGER.error("Could not confirm reauthentication cleanup")
                return await self._async_abort_with_cleanup(reason="cannot_persist")
            if not safe:
                if preserve_cancellation:
                    raise RuntimeError(
                        "Reauthentication cleanup could not be confirmed"
                    ) from rollback_error
                LOGGER.error("Could not confirm reauthentication cleanup")
                return await self._async_abort_with_cleanup(reason="cannot_persist")
            if preserve_cancellation:
                return None
            LOGGER.error("Could not confirm reauthentication rollback")
            return await self._async_abort_with_cleanup(reason="cannot_persist")
        return None

    async def _finish_reauthentication(self) -> ConfigFlowResult:
        """Commit reauthentication through the application transaction service."""
        session_manager = (await self._async_ensure_composition()).get(SessionManager)
        existing_entry = self.hass.config_entries.async_get_entry(
            self.context["entry_id"]
        )
        if existing_entry is None:
            return await self._async_abort_with_cleanup(reason="cannot_persist")
        if not session_manager.is_session_valid():
            try:
                await asyncio.shield(
                    self._rollback_reauthentication(existing_entry, dict(existing_entry.data))
                )
            except asyncio.CancelledError:
                raise
            except BaseException:
                LOGGER.error("Could not confirm invalid-session rollback")
                return await self._async_abort_with_cleanup(reason="cannot_persist")
            return self.async_show_form(
                step_id="reauth_confirm",
                data_schema=probatio.Schema(
                    {
                        probatio.Required(CONF_USER, default=self.user): str,
                        probatio.Required(CONF_PASSWORD): str,
                    }
                ),
                errors={"base": "authentication_required"},
            )

        previous_data = dict(self._reauth_entry_data or existing_entry.data)
        updated_data = {
            **previous_data,
            CONF_USER: self.user,
            CONF_PASSWORD: self.password,
        }
        try:
            committed = await self._auth_flow_transactions.commit_reauthentication(
                entry=existing_entry,
                updated_data=updated_data,
                previous_data=previous_data,
                session=session_manager,
                session_snapshot=self._reauth_session_snapshot,
                session_bytes=self._reauth_session_bytes,
                update_entry=self.hass.config_entries.async_update_entry,
                reload_entry=self.hass.config_entries.async_reload,
                get_entry=self.hass.config_entries.async_get_entry,
            )
        except asyncio.CancelledError:
            raise
        except BaseException:
            LOGGER.error("Could not confirm reauthentication rollback")
            return await self._async_abort_with_cleanup(reason="cannot_persist")
        if not committed:
            return self.async_show_form(
                step_id="reauth_confirm",
                data_schema=probatio.Schema(
                    {
                        probatio.Required(CONF_USER, default=self.user): str,
                        probatio.Required(CONF_PASSWORD): str,
                    }
                ),
                errors={"base": "cannot_persist"},
            )
        return await self._async_abort_with_cleanup(reason="reauth_successful")

    def _management_coordinator(self) -> MyVerisureDataUpdateCoordinator | None:
        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        if (
            entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED
            or not isinstance(coordinator := getattr(entry, "runtime_data", None), MyVerisureDataUpdateCoordinator)
            or coordinator.config_entry is not entry
            or coordinator.installation_id != entry.data.get("installation_id")
            or getattr(coordinator, "_closing", False)
        ):
            return None
        return coordinator

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Open the private installation configuration for an active entry."""
        coordinator = self._management_coordinator()
        if coordinator is None:
            return self.async_abort(reason="wifi_installation_unavailable")
        if coordinator.config_entry.options.get(CONF_MANAGEMENT_ENABLED) is not True:
            return self.async_abort(reason="management_disabled")
        if user_input is None:
            selection = dict(self.context).get("my_verisure_inbox_selection")
            if isinstance(selection, InboxSelection):
                user_id = dict(self.context).get("my_verisure_inbox_user")
                user = await self.hass.auth.async_get_user(user_id) if isinstance(user_id, str) else None
                if user is None:
                    return self.async_abort(reason="inbox_read_unavailable")
                self._inbox_read_flow = InboxReadConfigFlow(
                    coordinator, user, selection, self.async_show_form, self.async_abort, self._expire_key_device_flow,
                )
                return self._inbox_read_flow.start()
            tracking_target = dict(self.context).get("my_verisure_key_tracking_device_id")
            if isinstance(tracking_target, str):
                self._key_tracking_flow = KeyTrackingConfigFlow(
                    coordinator, tracking_target, self.async_show_form, self.async_abort, self._expire_key_device_flow,
                )
                return await self._key_tracking_flow.start()
            assignment_target = dict(self.context).get("my_verisure_key_assignment_device_id")
            if isinstance(assignment_target, str):
                self._key_assignment_flow = KeyAssignmentConfigFlow(
                    coordinator, assignment_target, self.async_show_form, self.async_abort, self._expire_key_device_flow,
                )
                return await self._key_assignment_flow.start()
            activation_target = dict(self.context).get("my_verisure_key_activation_device_id")
            if isinstance(activation_target, str):
                self._key_activation_flow = KeyActivationConfigFlow(
                    coordinator, activation_target, self.async_show_form, self.async_abort, self._expire_key_device_flow,
                )
                return await self._key_activation_flow.start()
            target = dict(self.context).get("my_verisure_key_device_id")
            if isinstance(target, str):
                self._key_device_id = target
                self._key_device_deadline = self.hass.loop.time() + 300
                return await self.async_step_key_rename()
            return await self.async_step_installation_management()
        return await self._async_manage_wifi(coordinator, "reconfigure", user_input)

    async def async_step_installation_management(self) -> ConfigFlowResult:
        """Choose an available private configuration flow."""
        coordinator = self._management_coordinator()
        if coordinator is None or coordinator.last_update_success is not True:
            return self.async_abort(reason="management_unavailable")
        if coordinator.config_entry.options.get(CONF_MANAGEMENT_ENABLED) is not True:
            return self.async_abort(reason="management_disabled")
        options = [step for step, action in (
            ("wifi_status", ManagementAction.GET_WIFI_CONFIGURATION),
            ("alarm_wifi", ManagementAction.SET_WIFI_CONFIGURATION),
            ("key_rename", ManagementAction.RENAME_KEY),
        ) if coordinator.management_action_available(action)]
        try:
            coordinator.codewords_form_context()
        except ManagementError:
            pass
        else:
            options.append("codewords")
        try:
            coordinator.user_pin_form_context()
        except ManagementError:
            pass
        else:
            options.append("user_pin")
        try:
            coordinator.terminals_form_context()
        except ManagementError:
            pass
        else:
            options.append("terminals")
        try:
            coordinator.visit_form_context()
        except ManagementError:
            pass
        else:
            options.append("visits")
        try:
            coordinator.battery_form_context()
        except ManagementError:
            pass
        else:
            options.append("batteries")
        if not options:
            return self.async_abort(reason="management_unavailable")
        return self.async_show_menu(step_id="installation_management", menu_options=options)

    async def async_step_codewords(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        coordinator = self._management_coordinator()
        if coordinator is None:
            return self.async_abort(reason="codewords_unavailable")
        try:
            coordinator.codewords_form_context()
        except ManagementError:
            return self.async_abort(reason="codewords_unavailable")
        return self.async_show_menu(step_id="codewords", menu_options=["codewords_read", "codewords_change"])

    @callback
    def _expire_codewords_flow(self) -> None:
        try:
            self.hass.config_entries.flow.async_abort(self.flow_id)
        except UnknownFlow:
            pass

    async def _codewords_step(self, command: str, user_input: dict[str, Any] | None, mode: str | None = None) -> ConfigFlowResult:
        coordinator = self._management_coordinator()
        if coordinator is None:
            return self.async_abort(reason="codewords_unavailable")
        if self._codewords_flow is None:
            self._codewords_flow = CodewordsConfigFlow(self.hass, coordinator, self.async_show_form, self.async_abort, self._expire_codewords_flow)
        return await self._codewords_flow.async_step(coordinator, command, user_input, mode=mode)

    async def async_step_codewords_read(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._codewords_step("read", user_input, "read")

    async def async_step_codewords_change(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._codewords_step("change", user_input, "change")

    async def async_step_codewords_view(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._codewords_step("view", user_input)

    async def async_step_codewords_read_phone(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._codewords_step("send", user_input)

    async_step_codewords_preflight_phone = async_step_codewords_read_phone
    async_step_codewords_write_phone = async_step_codewords_read_phone
    async_step_codewords_readback_phone = async_step_codewords_read_phone

    async def async_step_codewords_read_verify(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._codewords_step("verify", user_input)

    async_step_codewords_preflight_verify = async_step_codewords_read_verify
    async_step_codewords_write_verify = async_step_codewords_read_verify
    async_step_codewords_readback_verify = async_step_codewords_read_verify
    async_step_codewords_write_resume = async_step_codewords_read_verify

    async def async_step_terminals(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        coordinator = self._management_coordinator()
        if coordinator is None:
            return self.async_abort(reason="terminals_unavailable")
        try:
            coordinator.terminals_form_context()
        except ManagementError:
            return self.async_abort(reason="terminals_unavailable")
        return self.async_show_menu(step_id="terminals", menu_options=["terminals_read"])

    @callback
    def _expire_terminals_flow(self) -> None:
        try:
            self.hass.config_entries.flow.async_abort(self.flow_id)
        except UnknownFlow:
            pass

    async def _terminals_step(self, command: str, user_input: dict[str, Any] | None) -> ConfigFlowResult:
        coordinator = self._management_coordinator()
        if coordinator is None:
            return self.async_abort(reason="terminals_unavailable")
        if self._terminals_flow is None:
            self._terminals_flow = TerminalsConfigFlow(self.hass, coordinator, self.async_show_form, self.async_abort, self._expire_terminals_flow)
        return await self._terminals_flow.async_step(coordinator, command, user_input)

    async def async_step_terminals_read(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._terminals_step("read", user_input)

    async def async_step_terminals_select(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._terminals_step("select", user_input)

    async def async_step_terminals_view(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._terminals_step("view", user_input)

    async def async_step_terminals_read_phone(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._terminals_step("send", user_input)

    async def async_step_terminals_read_verify(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._terminals_step("verify", user_input)

    async def async_step_batteries(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        coordinator = self._management_coordinator()
        if coordinator is None:
            return self.async_abort(reason='batteries_unavailable')
        try:
            coordinator.battery_form_context()
        except ManagementError:
            return self.async_abort(reason='batteries_unavailable')
        return self.async_show_menu(step_id='batteries', menu_options=['batteries_read'])

    @callback
    def _expire_batteries_flow(self) -> None:
        try:
            self.hass.config_entries.flow.async_abort(self.flow_id)
        except UnknownFlow:
            pass

    async def _batteries_step(self, command: str, user_input: dict[str, Any] | None) -> ConfigFlowResult:
        coordinator = self._management_coordinator()
        if coordinator is None:
            return self.async_abort(reason='batteries_unavailable')
        if self._batteries_flow is None:
            self._batteries_flow = BatteriesConfigFlow(self.hass, coordinator, self.async_show_form, self.async_abort, self._expire_batteries_flow)
        return await self._batteries_flow.async_step(coordinator, command, user_input)

    async def async_step_batteries_read(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._batteries_step('read', user_input)

    async def async_step_batteries_overview(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._batteries_step('overview', user_input)

    async def async_step_batteries_select(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._batteries_step('select', user_input)

    async def async_step_batteries_view(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._batteries_step('view', user_input)

    async def async_step_batteries_delivery(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._batteries_step('delivery', user_input)

    async def async_step_batteries_history(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._batteries_step('history', user_input)

    async def async_step_batteries_phone(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._batteries_step('send', user_input)

    async def async_step_batteries_verify(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._batteries_step('verify', user_input)

    async_step_batteries_nested_verify = async_step_batteries_verify

    async def async_step_visits(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        coordinator = self._management_coordinator()
        if coordinator is None:
            return self.async_abort(reason="visits_unavailable")
        try:
            coordinator.visit_form_context()
        except ManagementError:
            return self.async_abort(reason="visits_unavailable")
        return self.async_show_menu(step_id="visits", menu_options=["visits_read"])

    @callback
    def _expire_visits_flow(self) -> None:
        try:
            self.hass.config_entries.flow.async_abort(self.flow_id)
        except UnknownFlow:
            pass

    async def _visits_step(self, command: str, user_input: dict[str, Any] | None) -> ConfigFlowResult:
        coordinator = self._management_coordinator()
        if coordinator is None:
            return self.async_abort(reason="visits_unavailable")
        if self._visits_flow is None:
            self._visits_flow = VisitsConfigFlow(self.hass, coordinator, self.async_show_form, self.async_abort, self._expire_visits_flow)
        return await self._visits_flow.async_step(coordinator, command, user_input)

    async def async_step_visits_read(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._visits_step("read", user_input)

    async def async_step_visits_select(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._visits_step("select", user_input)

    async def async_step_visits_view(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._visits_step("view", user_input)

    async def async_step_visits_date(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._visits_step("date", user_input)

    async def async_step_visits_cancel(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._visits_step("cancel", user_input)

    async def async_step_visits_slots(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._visits_step("slots", user_input)

    async def async_step_visits_review(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._visits_step("review", user_input)

    async def async_step_visits_phone(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._visits_step("send", user_input)

    async def async_step_visits_verify(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._visits_step("verify", user_input)

    async_step_visits_nested_verify = async_step_visits_verify
    async_step_visits_readback_phone = async_step_visits_phone
    async_step_visits_readback_verify = async_step_visits_verify

    async def async_step_user_pin(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        coordinator = self._management_coordinator()
        if coordinator is None:
            return self.async_abort(reason="user_pin_unavailable")
        try:
            coordinator.user_pin_form_context()
        except ManagementError:
            return self.async_abort(reason="user_pin_unavailable")
        options = ["user_pin_read"]
        if pin_forms.PIN_CHANGE_CONFIRMATION_APPROVED is True:
            options.append("user_pin_change")
        return self.async_show_menu(step_id="user_pin", menu_options=options)

    @callback
    def _expire_user_pin_flow(self) -> None:
        try:
            self.hass.config_entries.flow.async_abort(self.flow_id)
        except UnknownFlow:
            pass

    async def _user_pin_step(self, command: str, user_input: dict[str, Any] | None, mode: str | None = None) -> ConfigFlowResult:
        coordinator = self._management_coordinator()
        if coordinator is None:
            return self.async_abort(reason="user_pin_unavailable")
        if self._user_pin_flow is None:
            self._user_pin_flow = UserPinConfigFlow(self.hass, coordinator, self.async_show_form, self.async_abort,
                self._expire_user_pin_flow, lambda: pin_forms.PIN_CHANGE_CONFIRMATION_APPROVED)
        return await self._user_pin_flow.async_step(coordinator, command, user_input, mode=mode)

    async def async_step_user_pin_read(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._user_pin_step("read", user_input, "read")

    async def async_step_user_pin_change(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._user_pin_step("change", user_input, "change")

    async def async_step_user_pin_select(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._user_pin_step("select", user_input)

    async def async_step_user_pin_view(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._user_pin_step("view", user_input)

    async def async_step_user_pin_edit(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._user_pin_step("edit", user_input)

    async def async_step_user_pin_review(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._user_pin_step("review", user_input)

    async def async_step_user_pin_read_phone(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._user_pin_step("send", user_input)

    async_step_user_pin_preflight_phone = async_step_user_pin_read_phone
    async_step_user_pin_write_phone = async_step_user_pin_read_phone
    async_step_user_pin_status_phone = async_step_user_pin_read_phone
    async_step_user_pin_readback_phone = async_step_user_pin_read_phone

    async def async_step_user_pin_read_verify(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._user_pin_step("verify", user_input)

    async_step_user_pin_preflight_verify = async_step_user_pin_read_verify
    async_step_user_pin_write_verify = async_step_user_pin_read_verify
    async_step_user_pin_status_verify = async_step_user_pin_read_verify
    async_step_user_pin_readback_verify = async_step_user_pin_read_verify
    async_step_user_pin_write_resume = async_step_user_pin_read_verify

    def _wifi_private_flow(self) -> WifiConfigFlow:
        if self._wifi_flow is None:
            coordinator = self._management_coordinator()
            assert coordinator is not None
            self._wifi_flow = WifiConfigFlow(self.hass, self.async_show_form, self.async_abort, self._expire_wifi_flow, coordinator.config_entry)
        return self._wifi_flow

    @callback
    def _expire_wifi_flow(self) -> None:
        try:
            self.hass.config_entries.flow.async_abort(self.flow_id)
        except UnknownFlow:
            pass

    async def async_step_wifi_status(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        coordinator = self._management_coordinator()
        if coordinator is None:
            return self.async_abort(reason="wifi_installation_unavailable")
        return await self._wifi_private_flow().async_read(coordinator, user_input)

    async def async_step_alarm_wifi(
        self, user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Change the panel Wi-Fi network without persisting its password."""
        coordinator = self._management_coordinator()
        if coordinator is None:
            return self.async_abort(reason="wifi_installation_unavailable")
        return await self._async_manage_wifi(coordinator, "alarm_wifi", user_input)

    async def _async_manage_wifi(
        self, coordinator: MyVerisureDataUpdateCoordinator, step_id: str, user_input: dict[str, Any] | None,
    ) -> ConfigFlowResult:
        return await self._wifi_private_flow().async_step(coordinator, step_id, user_input)

    def _key_device_available(self, coordinator: MyVerisureDataUpdateCoordinator) -> bool:
        if self._key_device_id is None:
            return True
        if self.hass.loop.time() >= self._key_device_deadline:
            return False
        try:
            coordinator.keyring_form_context(rename=True)
        except ManagementError:
            return False
        token = coordinator.get_session_hash()
        return (key_device_identity(self.hass, coordinator.config_entry, self._key_device_id) is not None
                and isinstance(token, str) and bool(token)
                and (self._key_device_session is None or self._key_device_session == sha256(token.encode()).digest()))

    @callback
    def _expire_key_device_flow(self) -> None:
        try:
            self.hass.config_entries.flow.async_abort(self.flow_id)
        except UnknownFlow:
            pass

    async def _key_activation_step(self, step: str, values: dict[str, Any] | None) -> ConfigFlowResult:
        if self._key_activation_flow is None:
            return self.async_abort(reason="key_activation_expired")
        return await self._key_activation_flow.step(step, values)

    async def async_step_key_activation_enable(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._key_activation_step("key_activation_enable", user_input)

    async def async_step_key_activation_disable(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._key_activation_step("key_activation_disable", user_input)

    async def async_step_key_activation_phone(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._key_activation_step("key_activation_phone", user_input)

    async def async_step_key_activation_verify(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._key_activation_step("key_activation_verify", user_input)

    async def async_step_key_activation_tracking_phone(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._key_activation_step("key_activation_tracking_phone", user_input)

    async def async_step_key_activation_tracking_verify(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._key_activation_step("key_activation_tracking_verify", user_input)

    async def _key_assignment_step(self, step: str, values: dict[str, Any] | None) -> ConfigFlowResult:
        if self._key_assignment_flow is None:
            return self.async_abort(reason="key_assignment_expired")
        return await self._key_assignment_flow.step(step, values)

    async def async_step_key_assignment_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._key_assignment_step("key_assignment_user", user_input)

    async def async_step_key_assignment_review(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._key_assignment_step("key_assignment_review", user_input)

    async def async_step_key_assignment_phone(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._key_assignment_step("key_assignment_phone", user_input)

    async def async_step_key_assignment_verify(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._key_assignment_step("key_assignment_verify", user_input)

    async def _key_tracking_step(self, step: str, values: dict[str, Any] | None) -> ConfigFlowResult:
        if self._key_tracking_flow is None:
            return self.async_abort(reason="key_tracking_expired")
        return await self._key_tracking_flow.step(step, values)

    async def _inbox_read_step(self, step: str, values: dict[str, Any] | None) -> ConfigFlowResult:
        if self._inbox_read_flow is None:
            return self.async_abort(reason="inbox_read_expired")
        return await self._inbox_read_flow.step(step, values)

    async def async_step_inbox_mark_read(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._inbox_read_step("inbox_mark_read", user_input)

    async def async_step_inbox_mark_unread(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._inbox_read_step("inbox_mark_unread", user_input)

    async def async_step_inbox_read_phone(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._inbox_read_step("inbox_read_phone", user_input)

    async def async_step_inbox_read_verify(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._inbox_read_step("inbox_read_verify", user_input)

    async def async_step_key_tracking_review(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._key_tracking_step("key_tracking_review", user_input)

    async def async_step_key_tracking_phone(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._key_tracking_step("key_tracking_phone", user_input)

    async def async_step_key_tracking_verify(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._key_tracking_step("key_tracking_verify", user_input)

    async def async_step_key_tracking_followup_phone(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._key_tracking_step("key_tracking_followup_phone", user_input)

    async def async_step_key_tracking_followup_verify(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return await self._key_tracking_step("key_tracking_followup_verify", user_input)

    async def async_step_key_rename(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose a supported key and submit a private alias edit."""
        coordinator = self._management_coordinator()
        if coordinator is None:
            return self.async_abort(reason="wifi_installation_unavailable")
        if coordinator.config_entry.options.get(CONF_MANAGEMENT_ENABLED) is not True:
            return self.async_abort(reason="management_disabled")
        if not self._key_device_available(coordinator):
            return self.async_abort(reason="key_rename_expired")
        errors: dict[str, str] = {}
        try:
            if not self._key_rename_options:
                if self._key_device_id is None:
                    listing = await coordinator.async_manage_installation(ManagementAction.LIST_KEYS, frozenset(), {})
                    labels = {item["key_ref"]: item["alias"] for item in listing["items"] if "key_ref" in item}
                    counts = Counter(labels.values())
                    self._key_rename_options = {
                        ref: f"{label} ({ref[:8]})" if counts[label] > 1 else label for ref, label in labels.items()
                    }
                else:
                    self._key_rename_options = await async_key_rename_options(coordinator, self._key_device_id)
                    token = coordinator.get_session_hash()
                    if not isinstance(token, str) or not self._key_device_available(coordinator):
                        return self.async_abort(reason="key_rename_expired")
                    self._key_device_session = sha256(token.encode()).digest()
                    self._key_device_expiry = self.hass.loop.call_at(self._key_device_deadline, self._expire_key_device_flow)
                if not self._key_rename_options:
                    return self.async_abort(reason="key_rename_unavailable")
            if user_input is not None:
                reference = user_input.get("key_ref")
                if not isinstance(reference, str) or reference not in self._key_rename_options:
                    return self.async_abort(reason="key_rename_unavailable")
                try:
                    alias = validate_key_alias(user_input["key_alias"])
                except ManagementError:
                    errors["key_alias"] = "key_alias_invalid"
                else:
                    if user_input["key_confirm"] is not True:
                        errors["key_confirm"] = "key_confirm_required"
                    else:
                        await coordinator.async_manage_installation(ManagementAction.RENAME_KEY, frozenset(), {
                            "key_ref": reference, "alias": alias,
                        })
                        return self.async_abort(reason="key_rename_successful")
        except KeyRenameVerificationRequired as required:
            self._key_rename_challenge = required.challenge
            remaining = max(0, required.challenge.expires_at - monotonic())
            self._key_rename_expiry = self.hass.loop.call_later(remaining, self._clear_key_verification)
            return await self.async_step_key_rename_phone()
        except MyVerisureServiceBlockedError:
            return self.async_abort(reason="key_rename_provider_blocked")
        except MyVerisureError:
            return self.async_abort(reason="key_rename_unconfirmed")
        return self.async_show_form(
            step_id="key_rename",
            data_schema=probatio.Schema({
                probatio.Required("key_ref"): probatio.In(self._key_rename_options),
                probatio.Required("key_alias"): TextSelector(),
                probatio.Required("key_confirm", default=False): bool,
            }),
            errors=errors,
        )

    async def async_step_key_rename_phone(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Send a single SMS to a masked destination from this operation."""
        challenge = self._key_rename_challenge
        if challenge is None or challenge.expired:
            return self.async_abort(reason="key_rename_expired")
        coordinator = self._management_coordinator()
        if self._key_device_id is not None and (coordinator is None or not self._key_device_available(coordinator)):
            return self.async_abort(reason="key_rename_expired")
        if user_input is not None:
            result = await self._async_finish_key_verification(
                ManagementAction.SEND_KEY_RENAME_SMS, challenge, {"phone": user_input[CONF_PHONE_ID]},
            )
            if result is not None:
                return result
            return await self.async_step_key_rename_verify()
        return self.async_show_form(
            step_id="key_rename_phone",
            data_schema=probatio.Schema({probatio.Required(CONF_PHONE_ID): probatio.In(challenge.phone_options)}),
        )

    async def async_step_key_rename_verify(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Use the code only in the pending alias operation."""
        challenge = self._key_rename_challenge
        if challenge is None or challenge.expired:
            return self.async_abort(reason="key_rename_expired")
        coordinator = self._management_coordinator()
        if self._key_device_id is not None and (coordinator is None or not self._key_device_available(coordinator)):
            return self.async_abort(reason="key_rename_expired")
        errors: dict[str, str] = {}
        if user_input is not None:
            code = user_input[CONF_OTP_CODE]
            if is_valid_otp_code(code):
                result = await self._async_finish_key_verification(
                    ManagementAction.CONFIRM_KEY_RENAME, challenge, {"code": code},
                )
                return result if result is not None else self.async_abort(reason="key_rename_successful")
            errors[CONF_OTP_CODE] = "otp_invalid"
        return self.async_show_form(
            step_id="key_rename_verify",
            data_schema=probatio.Schema({
                probatio.Required(CONF_OTP_CODE): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
            }),
            errors=errors,
        )

    async def _async_finish_key_verification(
        self, action: ManagementAction, challenge: KeyRenameChallenge, values: dict[str, Any],
    ) -> ConfigFlowResult | None:
        coordinator = self._management_coordinator()
        if coordinator is None:
            return self.async_abort(reason="wifi_installation_unavailable")
        try:
            await coordinator.async_manage_installation(action, frozenset(), {"challenge": challenge, **values})
        except MyVerisureServiceBlockedError:
            return self.async_abort(reason="key_rename_provider_blocked")
        except MyVerisureError:
            reason = "key_rename_sms_unconfirmed" if action is ManagementAction.SEND_KEY_RENAME_SMS else "key_rename_unconfirmed"
            return self.async_abort(reason=reason)
        return None

    @callback
    def _clear_key_verification(self) -> None:
        self._key_rename_challenge = None
        if self._key_rename_expiry is not None:
            self._key_rename_expiry.cancel()
            self._key_rename_expiry = None

    @callback
    def async_remove(self) -> None:
        """Discard the private challenge when the flow closes."""
        self._clear_key_verification()
        if self._key_activation_flow is not None:
            self._key_activation_flow.close()
            self._key_activation_flow = None
        if self._key_assignment_flow is not None:
            self._key_assignment_flow.close()
            self._key_assignment_flow = None
        if self._key_tracking_flow is not None:
            self._key_tracking_flow.close()
            self._key_tracking_flow = None
        if self._inbox_read_flow is not None:
            self._inbox_read_flow.close()
            self._inbox_read_flow = None
        self._key_rename_options.clear()
        self._key_device_session = None
        if self._key_device_expiry is not None:
            self._key_device_expiry.cancel()
            self._key_device_expiry = None
        if self._wifi_flow is not None:
            self._wifi_flow.close()
        if self._codewords_flow is not None:
            self._codewords_flow.close()
        if self._user_pin_flow is not None:
            self._user_pin_flow.close()
        if self._terminals_flow is not None:
            self._terminals_flow.close()
        if self._visits_flow is not None:
            self._visits_flow.close()
        if self._batteries_flow is not None:
            self._batteries_flow.close()
        super().async_remove()

    async def async_step_reauth(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Start the re-authentication form for an existing entry."""
        existing_entry = self.hass.config_entries.async_get_entry(
            self.context["entry_id"]
        )
        if existing_entry is None:
            return await self._async_abort_with_cleanup(reason="unknown")

        self.user = existing_entry.data[CONF_USER]
        self.password = existing_entry.data[CONF_PASSWORD]
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Authenticate updated credentials, including the complete OTP flow."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self.user = user_input[CONF_USER]
            self.password = user_input[CONF_PASSWORD]
            self._reauth_mode = True
            root = await self._async_ensure_composition()
            self.auth_use_case = root.get(AuthUseCase)
            self.session_manager = root.get(SessionManager)
            await self.session_manager.async_load_session_from_disk()

            entry_for_snapshot = self.hass.config_entries.async_get_entry(
                self.context["entry_id"]
            )
            if entry_for_snapshot is None:
                return await self._async_abort_with_cleanup(reason="cannot_persist")
            self._reauth_entry_data = dict(entry_for_snapshot.data)
            try:
                (
                    self._reauth_session_snapshot,
                    self._reauth_session_bytes,
                ) = await self.session_manager.async_capture_transaction_state()
                auth_result = await self.auth_use_case.login(self.user, self.password)
                if auth_result.success:
                    if self.session_manager.is_session_valid():
                        return await self._finish_reauthentication()
                    existing_entry = self.hass.config_entries.async_get_entry(
                        self.context["entry_id"]
                    )
                    if existing_entry is None:
                        return await self._async_abort_with_cleanup(reason="cannot_persist")
                    try:
                        await asyncio.shield(
                            self._rollback_reauthentication(
                                existing_entry, self._reauth_entry_data or {}
                            )
                        )
                    except asyncio.CancelledError:
                        raise
                    except BaseException:
                        LOGGER.error("Could not confirm invalid-session rollback")
                        return await self._async_abort_with_cleanup(reason="cannot_persist")
                    errors["base"] = "authentication_required"
                else:
                    rollback_result = await self._rollback_or_abort_reauthentication()
                    if rollback_result is not None:
                        return rollback_result
                    errors["base"] = "invalid_auth"
            except asyncio.CancelledError as cancellation:
                try:
                    rollback_result = await self._rollback_or_abort_reauthentication(
                        preserve_cancellation=True
                    )
                except BaseException as rollback_error:
                    raise cancellation from rollback_error
                if rollback_result is not None:
                    return rollback_result
                raise
            except MyVerisureAuthenticationError:
                rollback_result = await self._rollback_or_abort_reauthentication()
                if rollback_result is not None:
                    return rollback_result
                errors["base"] = "invalid_auth"
            except MyVerisureTimeoutError:
                rollback_result = await self._rollback_or_abort_reauthentication()
                if rollback_result is not None:
                    return rollback_result
                LOGGER.warning("Authentication request timed out")
                errors["base"] = "cannot_connect"
            except MyVerisureConnectionError:
                rollback_result = await self._rollback_or_abort_reauthentication()
                if rollback_result is not None:
                    return rollback_result
                errors["base"] = "cannot_connect"
            except MyVerisureOTPError:
                self._otp_error = True
                return await self.async_step_phone_selection()
            except MyVerisurePersistenceError:
                rollback_result = await self._rollback_or_abort_reauthentication()
                if rollback_result is not None:
                    return rollback_result
                LOGGER.error("Authentication session could not be persisted")
                errors["base"] = "cannot_persist"
            except MyVerisureError:
                rollback_result = await self._rollback_or_abort_reauthentication()
                if rollback_result is not None:
                    return rollback_result
                LOGGER.warning("Unexpected error during reauthentication")
                errors["base"] = "unknown"
            except Exception:
                rollback_result = await self._rollback_or_abort_reauthentication()
                if rollback_result is not None:
                    return rollback_result
                LOGGER.error("Reauthentication failed")
                errors["base"] = "unknown"

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=probatio.Schema(
                {
                    probatio.Required(CONF_USER, default=self.user): str,
                    probatio.Required(CONF_PASSWORD): str,
                }
            ),
            errors=errors,
        )


class MyVerisureOptionsFlowHandler(OptionsFlow):
    """Handle My Verisure options."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        options = dict(self.config_entry.options)
        errors: dict[str, str] = {}
        if user_input is not None:
            options.update(user_input)
            interval = options.get(
                CONF_SCAN_INTERVAL,
                self.config_entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
            )
            needs_push = options.get(CONF_PUSH_STATE_REFRESH, False) or options.get(
                CONF_EXTERNAL_PHOTO_UPDATES, False
            )
            invalid_push = needs_push and not options.get(CONF_PUSH_ENABLED, False)
            invalid_bus = options.get(CONF_ADVANCED_EVENT_BUS, False) and not options.get(
                CONF_NOTIFICATION_OBSERVATION, True
            )
            if invalid_push or invalid_bus or not is_valid_scan_interval(interval):
                errors["base"] = "invalid_options"
            else:
                try:
                    selected = parse_automation_actions(options.get(CONF_AUTOMATION_ACTIONS, []))
                except ManagementError:
                    errors["base"] = "invalid_automation_actions"
                else:
                    options[CONF_AUTOMATION_ACTIONS] = sorted(action.value for action in selected)
                    return self.async_create_entry(title="", data=options)

        return self.async_show_form(
            step_id="init",
            data_schema=probatio.Schema(
                {
                    probatio.Optional(
                        CONF_SCAN_INTERVAL,
                        default=normalize_scan_interval(
                            options.get(
                                CONF_SCAN_INTERVAL,
                                self.config_entry.data.get(
                                    CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
                                ),
                            )
                        ),
                    ): probatio.All(
                        int,
                        probatio.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL),
                    ),
                    probatio.Optional(
                        CONF_AUTO_ARM_PERIMETER_WITH_INTERNAL,
                        default=options.get(CONF_AUTO_ARM_PERIMETER_WITH_INTERNAL, False),
                    ): bool,
                    probatio.Optional(
                        CONF_PUSH_ENABLED,
                        default=options.get(CONF_PUSH_ENABLED, False),
                    ): bool,
                    probatio.Optional(
                        CONF_NOTIFICATION_OBSERVATION,
                        default=options.get(CONF_NOTIFICATION_OBSERVATION, True),
                    ): bool,
                    probatio.Optional(
                        CONF_PUSH_STATE_REFRESH,
                        default=options.get(CONF_PUSH_STATE_REFRESH, False),
                    ): bool,
                    probatio.Optional(
                        CONF_EXTERNAL_PHOTO_UPDATES,
                        default=options.get(CONF_EXTERNAL_PHOTO_UPDATES, False),
                    ): bool,
                    probatio.Optional(
                        CONF_ADVANCED_EVENT_BUS,
                        default=options.get(CONF_ADVANCED_EVENT_BUS, False),
                    ): bool,
                    probatio.Optional(
                        CONF_MANAGEMENT_ENABLED,
                        default=options.get(CONF_MANAGEMENT_ENABLED, False),
                    ): bool,
                    probatio.Optional(
                        CONF_AUTOMATION_ACTIONS,
                        default=sorted(action.value for action in ManagementAccess.from_settings(
                            True, options.get(CONF_AUTOMATION_ACTIONS, []),
                        ).automation_actions),
                    ): SelectSelector(SelectSelectorConfig(
                        options=sorted(action.value for action in AUTOMATION_WRITE_ACTIONS),
                        multiple=True, mode=SelectSelectorMode.DROPDOWN,
                        translation_key="automation_management_actions",
                    )),
                    probatio.Optional(
                        CONF_DEV_MODE,
                        default=options.get(CONF_DEV_MODE, False),
                    ): bool,
                }
            ),
            errors=errors,
        )
