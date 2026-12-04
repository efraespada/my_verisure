# Connected cameras, live video and media settings

- Status: Draft
- Date: 2026-11-24
- Catalog capability ID: connected-camera-media
- Delivery: Published photo snapshots and FCM baseline. The private connected camera inventory is implemented. Video, gallery and settings remain in research
- Last verified: 2026-12-04, official list and settings contracts and synthetic camera inventory, permissions and privacy. Household hardware provenance has separate 2026-12-02 evidence
- Owners: My Verisure maintainers
- Scope: Connected Verisure and Arlo cameras, clips, streams, SD playback and settings
- Required review gates: behavior, architecture, testing, documentation, security/operations
- Open decisions blocking readiness: Device families, supported authenticated transport, stream lifecycle, codecs, camera permissions and per-device settings

## 1. Executive summary

Add multimedia per camera family and verified entitlement. Preserve the existing photo detector and FCM completion behavior. Use private, bounded sessions for video and historical media.

## 2. Problem, current behavior and evidence

The published integration serves YP/YR photo-detector snapshots and has validated FCM and polling completion for a selected camera. The official client declares connected camera lists, video tokens, linked Arlo authorization, privacy blacklists and detection metadata. Native `xsCameras` calls cover streaming, events, SD playback and settings. The backing transport and hardware behavior still need verification per family. [Photo baseline](installation-cameras-and-entity-identity.md) · [App audit](../docs/technical/2026-11-24-app-capability-audit.md)

The household hardware check identified Reolink Elite WiFi W740 cameras exposed through Reolink and Frigate. The owner confirmed these are the previously reported video cameras and belong to other HA integrations. They provide no target for validating the Verisure/Arlo contracts. An eligible connected Verisure camera, entitlement and supported transport remain unverified. [Hardware readiness](../docs/validation/2026-12-02-connected-hardware-readiness.md)

A private installation inventory now reads the six camera collections scoped
to service 91, the authenticated owner and the installation's camera type
filter. HA displays alias, reported model and individual capability flags. It
distinguishes known empty, unreported and ambiguous rows. The transport omits
credentials, stream URLs, thumbnails, native bridge payloads and private reasons.
Provider identifiers are used only to reject ambiguous rows and stay outside
the HA response. [Connected camera inventory evidence](../docs/validation/2026-12-04-connected-camera-inventory.md)

## 3. Actors, surfaces and terminology

A photo, thumbnail, stored clip, event, live stream and SD recording each have independent identity and timestamps. Separate the alarm session from camera-specific authorization and linked-account authorization.

## 4. Goals, non-goals and fixed invariants

- MEDIA-1. Discover supported families and capabilities explicitly. Keep existing photo detection and completion behavior.
- MEDIA-2. Resolve gallery, clips and detection metadata only under authorized scope. Keep historical media and camera classifications distinct from new captures and alarm state.
- MEDIA-3. Own transient authorization, codecs, stream lifetime and closure. Serve through authenticated private HA surfaces.
- MEDIA-4. Use setting-specific intents for supported detection, schedule, SD, alias, Wi-Fi and privacy controls. Confirm each value independently.
- MEDIA-5. Keep pairing, formatting SD, deleting recordings and revoking access in official interactive workflows pending separate reviews.
- MEDIA-6. Enforce camera, installation, device and linked-account permission boundaries. Respect provider privacy and streaming restrictions.
- MEDIA-7. Bound bytes, duration and retries. Close sessions and discard incomplete media. Preserve committed photos and FCM behavior on failure.

## 5. Current versus intended journey

```mermaid
flowchart LR
    A[Discover camera and permission] --> B[Select a photo, clip or stream]
    B --> C[Authorize supported media operation]
    C --> D[Present private media]
    D --> E[Close session or discard partial data]
```

Start with model and capability reads and the current photo baseline. Add existing media and playback per supported family. Enable physical or credential-bearing settings through separate flows.

## 6. Functional behavior and state model

| Area | Candidate contract and gate |
|---|---|
| Discovery and tokens | The private metadata inventory uses a minimal `mkGetAllCameras` projection. `VC4GenerateToken` and `VerisureCameraGenerateToken` require independent availability, target and expiry evidence |
| Historical Activity still | The private timeline reads `xSGetThumbnail` for one current event with a matching GraphQL detector and signal. Explicit service-529 metadata adds scoped first-image detections to an eligible still. Media Platform playback retains a separate gate. [Activity photo evidence](../docs/validation/2026-12-04-activity-photos.md) · [Detection overlay evidence](../docs/validation/2026-12-04-activity-detections.md) |
| Arlo | Create/confirm authorization, linked installation and revocation. Honor account scope and explicit consent |
| Detection and privacy | Explicit service-529 metadata adds bounded overlays to historical Activity stills and reviewed GraphQL Smart Notifications galleries. Each adapter verifies the exact selection and uses the official frame association. Streaming blacklists and connected-family support retain separate validation. [Activity evidence](../docs/validation/2026-12-04-activity-detections.md) · [Incident evidence](../docs/validation/2026-12-04-incident-detections.md) |
| Native playback | `xsCameras.getEvents`, `startStreaming` and `startSDVideo`. Verify authenticated backing transport and codec |
| Settings | The official Samsung alias path uses `xSUpdateCameraAlias` with a serial and reviewed old alias. The PIR, VC4, Verisure and installation Arlo paths use `xSUpdateDevice`. The camera list checks online status before opening settings. Management requires verified model-specific admission and independent readback |
| Destructive workflows | SD formatting and deletion stay in the official flow pending review |

A stream progresses from authorized to preparing, playing, expired or closed. A photo remains a static snapshot. Talkback, night vision and other settings need their own evidence. Receiving a camera notification does not initiate a new image or stream.

An eligible photo detector already registered as a FAST/FSW physical device
uses the shared device-name control in HA. The control confirms the requested
name in a fresh inventory of the same device. The service-91 camera inventory
remains an on-demand metadata view. Native Samsung synchronization and the
other connected-camera settings require their own availability and readback
evidence. [Device alias readback evidence](../docs/validation/2026-12-04-device-alias-readback.md)

## 7. User-facing configuration

Current photo configuration stays available. Proposed media is opt-in and on demand. Use private streams or downloads with expiry and a provisional cap of 64 MiB/120 seconds per download, subject to the verified media format. Use a typed settings screen per camera.

**Open Verisure camera inventory** on the installation device links to the same
administrator view as the panel. The explicit read makes one paced request and
the catalog contains only its scope. The panel retains the inventory in memory
for at most five minutes and clears it on hide, entry or scope change. Positive
and negative flags describe what the provider reports. Active video and online
status rely on a separately verified runtime transport.

## 8. Clean Architecture design

Propose semantic camera media, settings and stream-session ports. Isolate photo detector, connected camera and Arlo adapters. Keep tokens, codec and HTTP details at the provider boundary. Evaluate HA camera, stream or WebRTC presentation after the runtime contract is known.

## 9. UI/UX and content contract

Identify “Photo”, “Clip”, “Live video” and “SD playback” with source, age and availability. Show “Link account in the official app” or “Camera permission expired” where appropriate. Display the latest valid image with its true capture time when live playback fails.

## 10. Failure, recovery and cleanup

Close expired and revoked sessions. Seek specific reauthorization. Discard partial downloads and leave committed images available privately. Close streams and release buffers on unload. Use bounded reconnection and token renewal.

## 11. Security, permissions and privacy

Require scope and permissions for the exact media request. Validate HTTPS hosts, types, expiry and limits. Keep signed URLs, tokens, private actor fields, frames and media out of diagnostics and Recorder. Require explicit user intent for sharing and linked-camera authorization.

## 12. Observability and operations

Start with one active playback per camera and none at startup. Record duration and local start, renewal and closure outcomes without URLs or images. Keep background media work within shared admission and preserve security-command priority.

## 13. Compatibility, migration, rollout and rollback

Validate one available connected-camera family at a time. Preserve original photo identity, polling fallback, FCM and committed media across errors and rollback. Ensure unloading a family does not affect camera authorizations or unrelated devices.

## 14. Testing strategy and numeric budget

Plan at least 28 cases over seven risk families. Include unsupported capability or codec, expiry, revoked access, truncated bytes, disconnect, unload, duplicate requests and camera/entry isolation. Use synthetic media and a deterministic clock in CI. Household Verisure video acceptance needs eligible hardware; the identified Reolink cameras cannot establish that contract.

## 15. Documentation and discoverability

Document supported camera families, how to distinguish snapshots and streams, privacy and timing, format limits and official-only actions. [Capability catalog](CATALOG.md)

## 16. Acceptance scenarios

| Requirement | Given / When / Then |
|---|---|
| MEDIA-1 | A photo-only detector exposes the photo capability and no live stream |
| MEDIA-2 | Reading an archived photo emits no new-photo completion |
| MEDIA-3 | An expired stream closes once and uses only its scoped renewal path |
| MEDIA-4 | A setting stays unconfirmed until the provider's actual value is read |
| MEDIA-5 | Discovering a full SD card sends no delete or format requests |
| MEDIA-6 | A user with alarm access and no camera permission receives no media |
| MEDIA-7 | Cancellation removes temporary bytes and keeps the previous committed image |

## 17. Requirements traceability

| Requirements | Ownership and evidence |
|---|---|
| MEDIA-1, MEDIA-7 | Existing photo and FCM adapters and [snapshot evidence](installation-cameras-and-entity-identity.md) |
| MEDIA-2–6, connected variants of MEDIA-1 and MEDIA-7 | Proposed media, settings and session policies. Validate by family against §16 |

## 18. Implementation or maintenance sequence

Identify the available camera model and observe authorized playback and closure. Verify codec, media bounds and access. Implement a read-only media slice, then live-stream lifecycle and settings one capability at a time. Map gallery and SD playback separately.

## 19. Definition of Done

- [ ] Each exposed capability has model, scope and protocol evidence.
- [ ] Lifecycle tests cover stream creation, renewal, revocation, closing and cleanup.
- [ ] Photo fallback, FCM and existing entity identity pass regressions.
- [ ] Privacy, limits, authorization and rollout evidence are documented.

## 20. References and decisions

[Snapshot and identity baseline](installation-cameras-and-entity-identity.md) · [FCM photo completion](linux-push-photo-completion.md) · [Official My Verisure guide](https://www.securitasdirect.es/alarmas/clientes/my-verisure-uso/) · [Management foundation](app-management-foundation.md)
