# Keyring child devices and protected alias entry point

An administrator explicitly reads **Keyring → Read keys and remotes**. The
existing entry's owner, current management access and service 40 are required.
One paced key inventory packet supplies the private view and registers HA child
devices. The panel links to the group and its child cards. Native registration
uses the device registry introduced before the supported minimum Core 2026.11.2.
The general panel alias and native Reconfigure entry points remain available.

Full identities are scoped to installation, type, slot and hardware fields. A
legacy record can provide a unique logical slot using its installation, type,
position and work order with explicit null hardware fields. The display identity
excludes the alias. Aliases and reorderings therefore preserve the registry ID.
Ambiguous rows remain readable with no device link. The edit reference retains
the existing exact legacy alias binding. The registry uses generic names and
opaque references. The authenticated view alone returns aliases and activation.

The owner selected the explicit **Name in Verisure** control. Main registry
devices have a configuration URL. Child devices do not expose that field, so
the child button creates a local notification with a link containing only HA
registry IDs. The panel is available immediately from that link. The user
explicitly opens the editor, which requires current administrator and owner
permissions and a newly resolved matching record. It offers one key and reuses
the existing confirmation, masked phone, acknowledged SMS, password input and
confirmed readback. Renaming a device through HA's normal registry control keeps
its local override independent. Following the link alone performs no lookup or
write. [HA child device API](https://contributors.home-assistant.io/blog/2026/08/19/device-registry-websocket-api-changes/)

The HA harness covers actual registry registration, linked child IDs, local
rename, fresh managed reads, administrator denial, revoked permission, wrong or
removed target, session change, form expiry and a singleton alias form through
actual HA WebSocket and HTTP REST. An invented SMS challenge exercises the
existing state machine. A malformed roster cannot register a replacement for a
missing collection. Local button presses create links without provider calls.

Compiled Chrome acceptance uses bundle SHA256
`5655092417df480cf3eac4e869449914de0f8eaa86dd532fbb8bd38be19b2256` and the
independent local fixtures. It renders active, inactive and unknown observations,
literal alias characters and links to identified devices. The simulated native
link opens a single-key editor without a selector for other keys. Keyboard
confirmation, masked phone and a single simulated SMS complete the alias form.
No password input appears before send acknowledgement and none remains after
completion. A new inventory shows the changed alias on the same pair of device
links. The browser reports zero captured console errors. The evidence supports
the compiled panel and native-to-panel route, not rendering a household HA
device card. The test tab and loopback server were closed.

Pinned Home Assistant Core and its official harness 2026.11.2 under Python
3.14.6 passed 4,397 tests. The 60 gated modules cover all 7,136 executable
statements and 2,514 branches. This includes the key identity projection,
private WebSocket admission and registry adapter. The Node suite passed 175
tests with complete line, branch and function coverage in 15 measured modules.
Mypy checked 455 files. Architecture, documentation, critical lint and frozen
frontend checks passed. The installable ZIP verified all 233 runtime files.
The routed alias cycle is synthetic. The earlier real FAST SMS cycle is
recorded in [household alias validation](2026-12-02-protected-key-alias-ha.md).

## Activation and further validation

Anonymous public source `3809.48487030.chunk.js` (8,638 bytes, SHA256
`f2f67d0ae0f5db3cf72bbafde216231873a9bba11da075d2cdb3d4da76c5f600`) confirms
the editor derives `activate` as 0 unchanged, 1 activate or 2 deactivate,
independently of `controlled`. It supplies a fixed status-selector flag of 1.
The editor uses its panel predicate to require a user for an active key and
conditionally runs a separate tracking stage. That evidence does not establish
reactivation rights for a legacy inactive slot or permission on every panel.
Activation controls require their own fixed intents, baseline preservation,
partial outcome handling and fresh readback before enablement. No activation,
deactivation, provider call from the test fixture, or household rollout occurred.
[Public versioned source](https://customers.verisure.es/3.9.0/static/js/3809.48487030.chunk.js)
