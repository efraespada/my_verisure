"""Short-lived authorization for one access-key alias change."""

from dataclasses import dataclass, field
from time import monotonic

from .management import ManagementError


@dataclass(frozen=True)
class KeyRenameIntent:
    """Bind the authorized edit to its original target, state and session."""

    installation_id: str = field(repr=False)
    panel: str
    session_digest: str = field(repr=False)
    key_ref: str = field(repr=False)
    alias: str = field(repr=False)
    original_digest: str = field(repr=False)


@dataclass
class KeyRenameChallenge:
    """Keep the provider challenge in memory and admit one attempt per stage."""

    intent: KeyRenameIntent
    otp_hash: str = field(repr=False)
    destinations: tuple[tuple[int, str], ...] = field(repr=False)
    expires_at: float = field(default_factory=lambda: monotonic() + 300)
    _send_started: bool = field(default=False, init=False)
    _confirm_ready: bool = field(default=False, init=False)

    @property
    def expired(self) -> bool:
        """Check the local validity window using a monotonic clock."""
        return monotonic() >= self.expires_at

    @property
    def phone_options(self) -> dict[str, str]:
        """Return local choice indexes and phone suffixes for the private form."""
        return {str(index): label for index, (_, label) in enumerate(self.destinations)}

    def start_send(self, choice: object) -> int:
        """Select a registered destination and consume the send attempt."""
        if self._send_started or self.expired:
            raise ManagementError("The key verification has expired or was already used")
        if not isinstance(choice, str) or choice not in self.phone_options:
            raise ManagementError("Select an available phone for key verification")
        self._send_started = True
        return self.destinations[int(choice)][0]

    def mark_sent(self) -> None:
        """Accept confirmation only after the SMS send was acknowledged."""
        self._confirm_ready = True

    def start_confirmation(self) -> None:
        """Consume the confirmation attempt before any provider I/O."""
        if not self._confirm_ready or self.expired:
            raise ManagementError("The key verification has expired or was already used")
        self._confirm_ready = False


class KeyRenameVerificationRequired(ManagementError):
    """A provider challenge that only the private configuration flow can use."""

    def __init__(self, challenge: KeyRenameChallenge) -> None:
        super().__init__("Verisure requires SMS verification. Rename the key through Reconfigure.")
        self.challenge = challenge
