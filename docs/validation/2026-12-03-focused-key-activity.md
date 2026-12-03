# Focused key activity in Home Assistant

## Official-client evidence

The public Verisure web build 3.9.0 links an active, controlled key from a
non-partitioned Keyring to the official timeline. The route carries the selected
key. `ActV2Timeline` sends its `lix` and alias with the `keysAndRemotes` signal
group. The query projects `keyname` and paginates at 30 results. The default
period is `LASTMONTH`. Static inspection establishes the request contract. Live
event attribution, old aliases and offsets on the household provider remain to
be observed.
[Keyring](https://customers.verisure.es/3.9.0/static/js/7139.d23812a7.chunk.js)
· [Timeline](https://customers.verisure.es/3.9.0/static/js/2656.dc21f5a7.chunk.js)
· [Signal mapping](https://customers.verisure.es/3.9.0/static/js/7251.b8a6743f.chunk.js)

## Home Assistant behavior

One administrator-only WebSocket read serves the focused Keyring panel and the
native child link. The native button opens the focused panel without a provider
request. `LIST_KEYRING` and `LIST_ACTIVITY` require active visible services 40
and 506, the installation owner and a compatible legacy panel. An explicit
Keyring inventory provides a current device observation. A fresh provider read
must resolve the same physical identity or unique legacy slot, with active
tracking, a clear lost-key observation, a unique slot and an unambiguous exact
alias. Authorization, device registry identity and session are checked before
and after each provider request.

Each explicit page costs one bounded key inventory request and one focused
`xSActV2` request. The response exposes only the verified key alias, bounded
literal event title and time, typed signal fields and an opaque event reference.
Only recognized key signals with an exact matching `keyname` are attributed.
Other rows count as unattributed and their details stay private. Old alias
coverage and provider records with missing attribution can therefore be partial.
Pagination uses the raw page size so an unattributed page can still continue.
The cursor binds the next offset to installation, session, and current key and
alias; an alias change will invalidate it. One page is visible at a time.

The panel clears the page when its scope changes, on close, and after five
minutes. The flow sends no SMS and resolves a provider challenge as intervention
required, without a retry. The private payload stays out of entity states, live
events and the shared installation history cache. This increment leaves tracking
and notification setting changes for separate admission and validation.

## Synthetic evidence and rollout boundary

Actual HA registry and authenticated WebSocket tests use invented provider
records. The unit and HA suites cover fresh targeting, replayed or foreign
cursors, ambiguous key observations, verification required and authority changes
in flight. The isolated compiled Chrome fixture opened the same key from a
native-style link, rendered a notice for an unattributed row, navigated to the
next page and back, and cleared results when access was revoked. It produced no
SMS, ordinary service call or console error. The fixture tab and server closed.

No authenticated household session or deployment was used. Live acceptance of
the focused key query, live event attribution, equivalent official-app and HA
timings, other panel variants and historical tracking writes remain open.

## Release checks

Pinned Home Assistant Core and test harness 2026.11.2 under Python 3.14.6 passed
4,605 tests, including 38 new focused activity cases. The 66 gated modules cover
all 8,177 executable statements and 2,770 branches. All 191 Node tests passed with
full line, branch and function coverage in the measured modules. Mypy checked
468 files. Critical lint, architecture, documentation and frozen frontend checks
passed. The distribution includes frontend SHA-256
`1c9ee6082118869b16f225f1049b444adb365cf3c15971134513f3f9ea4f00c5`.
