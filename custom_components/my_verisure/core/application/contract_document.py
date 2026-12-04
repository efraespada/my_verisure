"""Scope the Spanish installation's explicitly entitled VDoc read."""

from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from secrets import token_hex
from time import monotonic
from typing import Literal, Protocol, TypedDict

from .management import LEGACY_PANELS, PARTITION_PANELS, ManagementContext, ManagementError
from .private_sms import PrivateRequest, RequestSmsVerification, private_time

CONTRACT_UNAVAILABLE = "The Verisure installation contract is unavailable"
CONTRACT_LIFETIME = 300


@dataclass(frozen=True, repr=False)
class ContractAccess:
    binding: str

    @classmethod
    def open(cls, context: ManagementContext, session: object) -> "ContractAccess":
        if (("contractProvider", "vDoc") not in context.attributes("512")
                or context.panel not in LEGACY_PANELS | PARTITION_PANELS
                or not context.capabilities or not isinstance(session, str) or not session):
            raise ManagementError(CONTRACT_UNAVAILABLE)
        material = ("vdoc_contract", context.installation_id, context.panel, context.capabilities, session)
        return cls(sha256(json.dumps(material).encode()).hexdigest())

    def require_context(self, context: ManagementContext, session: object) -> None:
        if self != self.open(context, session):
            raise ManagementError(CONTRACT_UNAVAILABLE)


@dataclass(frozen=True, repr=False)
class ContractScope:
    access: ContractAccess
    opened_at: float
    deadline: float


@dataclass(frozen=True, repr=False)
class ContractRequest(PrivateRequest):
    scope: ContractScope

    def require_time(self, now: float) -> None:
        if not self.scope.opened_at <= now < self.scope.deadline:
            raise ManagementError(CONTRACT_UNAVAILABLE)


class ContractVerification(RequestSmsVerification):
    request_type = ContractRequest
    context_name = "installation contract"


class ContractVerificationRequired(ManagementError):
    def __init__(self, verification: ContractVerification) -> None:
        super().__init__("The installation contract requires private SMS verification")
        self.verification = verification


class ContractRepository(Protocol):
    async def contract_read(
        self, context: ManagementContext, request: ContractRequest, guard: Callable[[], None],
    ) -> bytes | None: ...

    async def contract_send(
        self, context: ManagementContext, request: ContractRequest, proof: ContractVerification,
        choice: str, guard: Callable[[], None],
    ) -> None: ...

    async def contract_verify(
        self, context: ManagementContext, request: ContractRequest, proof: ContractVerification,
        code: str, guard: Callable[[], None],
    ) -> bytes | None: ...


class ContractVerificationView(TypedDict):
    reference: str
    step: Literal["phone", "code"]
    phones: dict[str, str]


class ContractDialogue:
    """Keep one exact provider read and its optional ordinary SMS challenge."""

    def __init__(self, access: ContractAccess, actor: str, clock: Callable[[], float] = monotonic) -> None:
        self._clock = clock
        opened_at = private_time(clock(), CONTRACT_UNAVAILABLE)
        self.actor = actor
        self.reference = token_hex(16)
        self.request = ContractRequest(ContractScope(access, opened_at, opened_at + CONTRACT_LIFETIME))
        self.verification: ContractVerification | None = None
        self.step = "read"

    def close(self) -> None:
        if self.verification is not None:
            self.verification.close()
            self.verification = None
        self.step = "closed"

    def require_live(self) -> None:
        if self.step == "closed":
            raise ManagementError(CONTRACT_UNAVAILABLE)
        self.request.require_time(self._clock())

    async def execute(
        self, command: str, value: str | None, context: ManagementContext, repository: ContractRepository,
        guard: Callable[[], None],
    ) -> bytes | ContractVerificationView | None:
        guard()
        if command == "read" and self.step == "read" and value is None:
            try:
                return await repository.contract_read(context, self.request, guard)
            except ContractVerificationRequired as challenge:
                proof = challenge.verification
                if not isinstance(proof, ContractVerification):
                    raise ManagementError(CONTRACT_UNAVAILABLE)
                try:
                    guard()
                    proof.require_request(self.request, now=self._clock())
                except BaseException:
                    proof.close()
                    raise
                self.verification, self.step = proof, "phone"
                return {"reference": self.reference, "step": "phone", "phones": proof.choices}

        verification = self.verification
        if verification is not None and value is not None:
            if command == "send" and self.step == "phone" and value in verification.choices:
                await repository.contract_send(context, self.request, verification, value, guard)
                guard()
                if not verification.sms_acknowledged:
                    raise ManagementError(CONTRACT_UNAVAILABLE)
                self.step = "code"
                return {"reference": self.reference, "step": "code", "phones": {}}
            if command == "verify" and self.step == "code" and re.fullmatch(r"[0-9]{6,8}", value):
                return await repository.contract_verify(context, self.request, verification, value, guard)
        raise ManagementError(CONTRACT_UNAVAILABLE)
