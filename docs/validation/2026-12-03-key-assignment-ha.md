# Protected physical key assignment in Home Assistant

## Provider contract

The public versioned Verisure editor supplies the old and new user in the key
mutation and keeps the activation and tracking selectors at zero for an
assignment-only change. The earlier adapter checkpoint `6b54841` verified that
contract with synthetic first assignment and transfer to a free compatible slot,
including authorization and independent readback.
[Public editor and synthetic adapter evidence](2026-12-03-protected-key-assignment.md)

## Home Assistant integration

The owner reviews one identified key. The panel and the native card use the same
administrator-only WebSocket start and HA reconfiguration flow. A recent explicit
Keyring inventory supplies the eligible native hardware references. The device
registry, installation, owner grant and live provider session must still agree
at each step. Activation and assignment share one review lease and provider
lock per entry. Opening a native card link sends no provider request.

A fresh key/user review offers users with a free compatible slot. Users with
missing or ambiguous labels are ineligible for selection. Selection displays the
old and new holder before any write, and a distinct confirmation submits that
assignment. The private form can request delivery to a selected masked phone
and displays a password field only after send acknowledgement. The adapter sends
only the reviewed key mutation and confirms both rosters before reporting success.
An acknowledgement without verified preservation leaves the result unconfirmed.

## Synthetic evidence

The pinned HA test harness uses its device registry, authenticated WebSocket and
REST config-entry flow. Invented rows verify native button access, owner and
session admission, roster rejection, duplicate confirmation, cancellation,
send failure, a late challenge during dismissal, and verified and unconfirmed
results. The mutation confirms a transfer and an initial assignment without
changing activation. The challenged success uses one explicit inventory read,
two review reads, two preflight reads, the first mutation attempt, one SMS send,
two replay preflight reads, the exact mutation replay and two readback reads.
User selection and re-rendering the review add no provider requests.

In isolated Chrome loopback, the compiled panel opened from an invented native
key link. It showed both holders before the explicit confirmation, offered one
masked destination, exposed zero password fields before acknowledgement and one
after it, then displayed success. Reopening from the same Keyring showed the new
holder. The fixture recorded one simulated SMS, zero ordinary service calls and
zero console errors. The test form and tab were closed.

## Rollout boundary

Compatible partitioned household hardware, live activation and recovery, live
assignment, transfers into occupied slots, and comparable official-app and HA
elapsed timings remain open. No real account, installation or household HA
deployment was involved in this increment. Requests and browser observations
above refer to invented fixtures. The existing verified household FAST alias and
restoration remain separate evidence.
[Household alias validation](2026-12-02-protected-key-alias-ha.md)

## Release checks

Pinned Home Assistant Core and test harness 2026.11.2 under Python 3.14.6 passed
4,567 tests, including 17 new HA assignment cases. The 65 gated modules cover
all 8,032 executable statements and 2,728 branches. All 188 Node tests passed
with full statement, branch and function coverage in the measured modules.
Mypy checked 465 files. Critical lint, architecture, documentation and frozen
frontend checks passed. The frontend SHA-256 is
`8f141a895de3110b57f45071e8ed4f95bc098d187e00f872f22bb7239929be33`.
