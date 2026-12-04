"""Fixed paced packets for reviewed physical key changes.

Generated with ha-integration@aurora-smart-home v1.1.0
https://github.com/tonylofgren/aurora-smart-home
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from time import monotonic
from typing import Any

from ..application.exceptions import MyVerisureAuthenticationError, MyVerisureServiceBlockedError
from ..application.key_assignment import (
    KeyAssignmentRequest, KeyAssignmentResult, KeyAssignmentReview, KeyAssignmentSms, KeyAssignmentVerificationRequired,
)
from ..application.key_tracking import (
    Followup, KeyTrackingBaseline, KeyTrackingRequest, KeyTrackingResult, KeyTrackingSms,
    KeyTrackingVerificationRequired, Stage,
)
from ..application.management import ManagementError
from ..application.otp_code_policy import is_valid_otp_code
from ..application.private_sms import PrivateRequest, RequestSmsVerification
from ..application.protected_key_activation import (
    ActivationStage, KeyActivationBaseline, KeyActivationRequest, KeyActivationResult, KeyActivationScope,
    KeyActivationSms, KeyActivationVerificationRequired, TrackingResult, key_activation_reference,
)
from . import management_queries as q
from .access_keys import key_activation_observation, key_assignment_observation, key_tracking_input, key_tracking_observation
from .private_operation_response import ordinary_otp_metadata, private_result

_UNCONFIRMED = "The key change requires reconciliation. Read the current key state before repeating it."


def _challenge(payload: object, query: q.Query, security: str | None) -> Mapping[str, Any] | None:
    if security is not None or not isinstance(payload, Mapping):
        return None
    metadata = ordinary_otp_metadata(payload, query.root)
    return metadata if metadata is not None and payload["errors"][0].get("path") == [query.root] else None


def _tracking_fields(patch: Mapping[str, Any]) -> dict[str, Any]:
    return {key: patch[key] for key in ("lix", "sendEmail", "sendPush", "controlled")}


class ProtectedKeyClient:
    """Use exact scoped writes followed by independent observation."""

    def __init__(self, wire: Callable[..., Awaitable[object]], clock: Callable[[], float] = monotonic) -> None:
        self._wire = wire
        self._clock = clock

    async def _call(
        self, scope: KeyActivationScope, query: q.Query, values: Mapping[str, Any],
        guard: Callable[[], None], security: str | None = None,
    ) -> object:
        try:
            scope.require_time(self._clock())
            guard()
            value = await self._wire(query, values, security=security, deadline=scope.deadline, guard=guard)
            scope.require_time(self._clock())
            guard()
            return value
        except (ManagementError, MyVerisureAuthenticationError, MyVerisureServiceBlockedError, asyncio.CancelledError):
            raise
        except Exception:
            raise ManagementError(_UNCONFIRMED) from None

    @staticmethod
    def _result(payload: object, query: q.Query) -> Mapping[str, Any]:
        result = private_result(payload, query.root, _UNCONFIRMED)
        if not isinstance(result, Mapping):
            raise ManagementError(_UNCONFIRMED)
        return result

    async def _read(
        self, scope: KeyActivationScope, key_ref: str, guard: Callable[[], None],
    ) -> tuple[KeyActivationBaseline, dict[str, Any]]:
        return key_activation_observation(scope, await self._key_rows(scope, guard), key_ref)

    async def _key_rows(self, scope: KeyActivationScope, guard: Callable[[], None]) -> list[dict[str, Any]]:
        result = self._result(await self._call(scope, q.KEY_ACTIVATION_DETAILS, {}, guard), q.KEY_ACTIVATION_DETAILS)
        rows = result.get("keysList")
        if not isinstance(rows, list) or len(rows) > 256 or any(not isinstance(row, dict) for row in rows):
            raise ManagementError("Verisure returned an invalid key inventory")
        return rows

    async def review(self, scope: KeyActivationScope, key_ref: object, guard: Callable[[], None]) -> KeyActivationBaseline:
        observed, _ = await self._read(scope, key_activation_reference(key_ref), guard)
        return observed

    async def apply(self, request: KeyActivationRequest, guard: Callable[[], None]) -> KeyActivationResult:
        request.begin()
        return await self._dispatch(request, guard)

    async def send_sms(
        self, request: KeyActivationRequest, verification: KeyActivationSms, choice: object, guard: Callable[[], None],
    ) -> None:
        request.require_verification(verification)
        await self._send_sms(request.scope, request, verification, choice, guard)

    async def _send_sms(self, scope: KeyActivationScope, request: PrivateRequest,
                        verification: RequestSmsVerification, choice: object, guard: Callable[[], None]) -> None:
        values = verification.start_send(request, choice, now=self._clock())
        try:
            query = q.SEND_KEY_RENAME_SMS
            if self._result(await self._call(scope, query, values, guard), query).get("res") != "OK":
                raise ManagementError("Verisure did not confirm the private key SMS send")
            verification.mark_sent(request, now=self._clock())
        except BaseException:
            verification.close()
            raise

    async def verify(
        self, request: KeyActivationRequest, verification: KeyActivationSms, code: object, guard: Callable[[], None],
    ) -> KeyActivationResult:
        if not is_valid_otp_code(code):
            raise ManagementError("Enter the current six-digit code for this key activation")
        stage = request.require_verification(verification)
        security = verification.start_confirmation(request, code, now=self._clock())
        try:
            if stage == "tracking":
                return await self._verify_activation_tracking(request, guard, security)
            return await self._dispatch(request, guard, security)
        finally:
            del security
            verification.close()

    def _activation_challenge(
        self, request: KeyActivationRequest, stage: ActivationStage, metadata: object,
    ) -> KeyActivationVerificationRequired:
        return KeyActivationVerificationRequired(stage, request.open_verification(stage, metadata, now=self._clock()))

    async def _dispatch(
        self, request: KeyActivationRequest, guard: Callable[[], None], security: str | None = None,
    ) -> KeyActivationResult:
        scope, key_ref = request.scope, request.baseline.key_ref
        fresh, preserved = await self._read(scope, key_ref, guard)
        request.require_baseline(fresh)
        desired = {**preserved, "activate": 1 if request.desired_active else 2}
        reference = await self._write_key(scope, desired, guard, security,
            lambda metadata: self._activation_challenge(request, "primary", metadata))
        tracking: TrackingResult = "unconfirmed" if scope.legacy_tracking else "not_required"
        accepted = request.retain_result(KeyActivationResult(None, tracking, False))
        try:
            if isinstance(reference, str):
                await self._poll(scope, reference, preserved, guard)
        except ManagementError:
            return accepted
        active = await self._confirm_state(request, guard)
        if active is None:
            return accepted
        if not scope.legacy_tracking:
            return request.retain_result(KeyActivationResult(active, "not_required", True))
        # The tracking operation addresses a slot only. Reaching it requires a
        # fresh post-activation roster that still identifies the same hardware.
        return await self._activation_tracking(request, preserved, guard)

    async def _verify_activation_tracking(
        self, request: KeyActivationRequest, guard: Callable[[], None], security: str,
    ) -> KeyActivationResult:
        try:
            current, preserved = await self._read(request.scope, request.baseline.key_ref, guard)
        except ManagementError:
            pass
        else:
            if request.confirmed_by(current):
                return await self._activation_tracking(request, preserved, guard, security)
        return request.retain_result(KeyActivationResult(request.desired_active, "unconfirmed", False))

    async def _activation_tracking(
        self, request: KeyActivationRequest, preserved: Mapping[str, Any],
        guard: Callable[[], None], security: str | None = None,
    ) -> KeyActivationResult:
        active = request.desired_active
        request.retain_result(KeyActivationResult(active, "unconfirmed", False))
        query = q.KEY_TRACKING_UPDATE
        try:
            packet = await self._call(request.scope, query, {"input": _tracking_fields(preserved)}, guard, security)
        except ManagementError:
            packet = None
        if (metadata := _challenge(packet, query, security)) is not None:
            challenge = self._activation_challenge(request, "tracking", metadata)
            request.retain_result(KeyActivationResult(active, "verification_required", False))
            raise challenge
        try:
            acknowledged = self._result(packet, query).get("res") == "OK"
        except ManagementError:
            acknowledged = False
        tracking: TrackingResult = "acknowledged" if acknowledged else "unconfirmed"
        request.retain_result(KeyActivationResult(active, tracking, False))
        settings_preserved = await self._confirm_state(request, guard) is not None
        return request.retain_result(KeyActivationResult(active, tracking, settings_preserved))

    async def _write_key(self, scope: KeyActivationScope, desired: dict[str, Any], guard: Callable[[], None],
                         security: str | None, issue_proof: Callable[[object], ManagementError]) -> str | None:
        query = q.RENAME_KEY
        packet = await self._call(scope, query, {"input": desired}, guard, security)
        if (metadata := _challenge(packet, query, security)) is not None:
            raise issue_proof(metadata)
        initial = self._result(packet, query)
        reference = initial.get("referenceId")
        if initial.get("res") == "OK" and reference is None:
            return None
        if (initial.get("res") not in ("OK", "WAIT") or not isinstance(reference, str)
                or not 1 <= len(reference) <= 256 or not reference.strip() or not reference.isprintable()):
            raise ManagementError(_UNCONFIRMED)
        return reference

    async def _confirm_state(self, request: KeyActivationRequest, guard: Callable[[], None]) -> bool | None:
        try:
            observed, _ = await self._read(request.scope, request.baseline.key_ref, guard)
        except ManagementError:
            return None
        return observed.active if request.confirmed_by(observed) else None

    async def _poll(
        self, scope: KeyActivationScope, reference: str, preserved: Mapping[str, Any], guard: Callable[[], None],
    ) -> None:
        selector = {key: preserved[key] for key in ("lixCu", "keyType", "serialNumber")}
        query = q.RENAME_KEY_STATUS
        for counter in range(1, 13):
            values = {"referenceId": reference, "counter": counter, "input": {"activate": 1, **selector}}
            status = self._result(await self._call(scope, query, values, guard), query).get("res")
            if status == "OK":
                return
            if status != "WAIT":
                break
        raise ManagementError(_UNCONFIRMED)

    async def _assignment_read(self, scope: KeyActivationScope, key_ref: str,
                               guard: Callable[[], None]) -> tuple[KeyAssignmentReview, dict[str, Any]]:
        if not scope.partitioned:
            raise ManagementError("This panel does not support private key assignment")
        key, preserved = key_assignment_observation(scope, await self._key_rows(scope, guard), key_ref)
        query = q.KEY_ASSIGNMENT_USERS
        # xSUsers returns a collection directly, while xSKeys wraps its rows.
        payload = await self._call(scope, query, {}, guard)
        users = private_result(payload, query.root, _UNCONFIRMED)
        return KeyAssignmentReview.parse(scope, key, users), preserved

    async def assignment_review(self, scope: KeyActivationScope, key_ref: object,
                                guard: Callable[[], None]) -> KeyAssignmentReview:
        review, _ = await self._assignment_read(scope, key_activation_reference(key_ref), guard)
        return review

    async def assignment_apply(self, request: KeyAssignmentRequest, guard: Callable[[], None]) -> KeyAssignmentResult:
        request.begin()
        return await self._assign(request, guard)

    async def assignment_send_sms(self, request: KeyAssignmentRequest, verification: KeyAssignmentSms,
                                  choice: object, guard: Callable[[], None]) -> None:
        request.require_verification(verification)
        await self._send_sms(request.scope, request, verification, choice, guard)

    async def assignment_verify(self, request: KeyAssignmentRequest, verification: KeyAssignmentSms,
                                code: object, guard: Callable[[], None]) -> KeyAssignmentResult:
        if not is_valid_otp_code(code):
            raise ManagementError("Enter the current six-digit code for this key assignment")
        request.require_verification(verification)
        security: str | None = verification.start_confirmation(request, code, now=self._clock())
        try:
            return await self._assign(request, guard, security)
        finally:
            security = None
            verification.close()

    async def _assign(self, request: KeyAssignmentRequest, guard: Callable[[], None],
                      security: str | None = None) -> KeyAssignmentResult:
        scope, key_ref = request.scope, request.original.key.reference
        review, preserved = await self._assignment_read(scope, key_ref, guard)
        request.require_original(review)
        desired = {**preserved, "newUserId": request.destination_id}
        reference = await self._write_key(scope, desired, guard, security,
            lambda metadata: KeyAssignmentVerificationRequired(request.open_verification(metadata, now=self._clock())))
        request.mark_accepted()
        try:
            if reference is not None:
                await self._poll(scope, reference, preserved, guard)
            observed, _ = await self._assignment_read(scope, key_ref, guard)
            return KeyAssignmentResult(request.confirmed_by(observed))
        except ManagementError:
            return KeyAssignmentResult(False)

    async def _tracking_review(self, scope: KeyActivationScope, key_ref: str,
                               guard: Callable[[], None]) -> tuple[KeyTrackingBaseline, dict[str, Any]]:
        return key_tracking_observation(scope, await self._key_rows(scope, guard), key_ref)

    async def tracking_review(self, scope: KeyActivationScope, key_ref: object,
                              guard: Callable[[], None]) -> KeyTrackingBaseline:
        observed, _ = await self._tracking_review(scope, key_activation_reference(key_ref), guard)
        return observed

    async def tracking_apply(self, request: KeyTrackingRequest, guard: Callable[[], None]) -> KeyTrackingResult:
        request.begin()
        return await self._dispatch_tracking(request, guard)

    async def tracking_send_sms(self, request: KeyTrackingRequest, proof: KeyTrackingSms,
                                choice: object, guard: Callable[[], None]) -> None:
        request.require_verification(proof)
        await self._send_sms(request.scope, request, proof, choice, guard)

    async def tracking_verify(self, request: KeyTrackingRequest, proof: KeyTrackingSms,
                              code: object, guard: Callable[[], None]) -> KeyTrackingResult:
        if not is_valid_otp_code(code):
            raise ManagementError("Enter the current six-digit code for this key tracking request")
        stage = request.require_verification(proof)
        security: str | None = proof.start_confirmation(request, code, now=self._clock())
        try:
            if stage == "primary":
                return await self._dispatch_tracking(request, guard, security)
            # A follow-up code never replays the already acknowledged key edit.
            return await self._dispatch_tracking_followup(request, guard, security)
        finally:
            security = None
            proof.close()

    def _tracking_challenge(self, request: KeyTrackingRequest, stage: Stage, metadata: object) -> KeyTrackingVerificationRequired:
        return KeyTrackingVerificationRequired(stage, request.open_verification(stage, metadata, now=self._clock()))

    async def _dispatch_tracking(self, request: KeyTrackingRequest, guard: Callable[[], None],
                                 security: str | None = None) -> KeyTrackingResult:
        scope, key_ref = request.scope, request.baseline.reference
        current, preserved = await self._tracking_review(scope, key_ref, guard)
        request.require_baseline(current)
        patch = key_tracking_input(preserved, request)
        reference = await self._write_key(scope, patch, guard, security,
            lambda metadata: self._tracking_challenge(request, "primary", metadata))
        followup: Followup = "unconfirmed" if scope.legacy_tracking else "not_required"
        accepted = request.retain(followup)
        try:
            if reference is not None:
                await self._poll(scope, reference, patch, guard)
        except ManagementError:
            return accepted
        if not scope.legacy_tracking:
            return await self._finish_tracking(request, followup, guard)
        request.begin_followup()
        return await self._dispatch_tracking_followup(request, guard)

    async def _dispatch_tracking_followup(self, request: KeyTrackingRequest, guard: Callable[[], None],
                                          security: str | None = None) -> KeyTrackingResult:
        scope, key_ref = request.scope, request.baseline.reference
        try:
            current, preserved = await self._tracking_review(scope, key_ref, guard)
            request.require_followup_baseline(current)
        except ManagementError:
            return request.retain("unconfirmed")
        request.retain("unconfirmed", current.settings)
        query = q.KEY_TRACKING_UPDATE
        fields = _tracking_fields(key_tracking_input(preserved, request))
        try:
            packet = await self._call(scope, query, {"input": fields}, guard, security)
            if (metadata := _challenge(packet, query, security)) is not None:
                raise self._tracking_challenge(request, "followup", metadata)
            acknowledged = self._result(packet, query).get("res") == "OK"
        except KeyTrackingVerificationRequired:
            request.retain("verification_required", current.settings)
            raise
        except ManagementError:
            acknowledged = False
        followup: Followup = "acknowledged" if acknowledged else "unconfirmed"
        request.retain(followup, current.settings)
        return await self._finish_tracking(request, followup, guard)

    async def _finish_tracking(self, request: KeyTrackingRequest, followup: Followup,
                               guard: Callable[[], None]) -> KeyTrackingResult:
        try:
            current, _ = await self._tracking_review(request.scope, request.baseline.reference, guard)
        except ManagementError:
            return request.retain(followup)
        return request.retain(followup, current.settings if request.same_key(current) else None, final_read=True)
