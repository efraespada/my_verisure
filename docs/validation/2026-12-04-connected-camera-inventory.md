# Verisure connected camera inventory

## Public official web source

The 3.9.0 camera list is an installation service-91 screen. It addresses
`xSGetAllCameras` with the selected installation, signed-in user, locale and type
keys from the camera service. When both `Verisure Camera` and `VC4 Camera`
are advertised, the official client omits the VC4 key. The response distinguishes
Samsung, PIR, VC4, Verisure, linked Arlo and installation Arlo. A missing
Verisure family and a returned empty list are distinct data. The official list
also invokes its native camera bridge with credentials and later processes native
camera availability updates. HA uses only the core metadata fields and the
type-filter rule. [Official main bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)
· [Official camera list](https://customers.verisure.es/3.9.0/static/js/3794.890d9d61.chunk.js)
· [Official camera settings](https://customers.verisure.es/3.9.0/static/js/1157.95d141b9.chunk.js)

The main asset SHA-256 is
`08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23`.
The list SHA-256 is
`4a14f82c03de3684f5b79c9bb0cf2385088265a2078f2c64f61e13115fa63522`.
The settings SHA-256 is
`03fe94680bd9ba5d33d7be474c63153f9985c013463608a2bda03a5fd18c7cfe`.

The settings table uses a serial-addressed alias mutation with old and new names
for Samsung, followed by a native camera-name call. PIR, VC4, Verisure and
installation Arlo select the panel device editor with their type and code.
The camera list checks online status before opening settings. The public source
does not establish an independent HA equivalent of that live native preflight
and confirmation. The roster therefore reports the raw configuration grants
and blacklist flag separately from live connection and settings eligibility.

## Synthetic candidate acceptance

- The native installation link opens the same private administrator view as the
  My Verisure panel. Opening the link makes no provider request. One explicit
  `no-store` read is bound to the current Verisure owner, HA administrator,
  installation, session and the entitled type filter.
- Tests assert the exact GraphQL field selection and exclude credentials, native
  session parameters, thumbnails and media URLs from the transport. The selected
  serials or detector identities are used only to reject ambiguous roster rows
  and are excluded from the HA packet. Provider flags retain true, false and
  unknown. Invalid labels and unknown permission names cannot become facts, and
  denied or changed authority cannot publish a stale result.
- The compiled Spanish panel showed an invented Samsung camera and photodetector.
  It displayed the Samsung model and individual positive, negative and unreported
  capabilities, kept an empty VC4 family distinct from an unreported Verisure
  family, and reported the omitted ambiguous rows. The name containing angle
  brackets rendered as literal text. A second explicit read showing a simulated
  verification challenge cleared the prior response. The fixture counted one
  request for each explicit read.
- The pinned HA Core 2026.11.2 suite passed 5,597 cases, including all 38 in the
  focused camera and alias regression run. The new application, HTTP and native
  modules have complete executable line and branch coverage. The frontend passed
  271 cases with complete measured line, branch and function coverage. The
  279-file package passed isolated replacement and rollback to the 188 previous
  runtime files. The synthetic HA configuration was preserved. Candidate ZIP
  SHA-256 `e64ffa6a7d658ab0c3a25fa4b4700e51cc869a4f6ad53683fe4f2efb65bd8f77`.

## Household and settings gates

The household Reolink devices are under other HA integrations. Listing an
eligible Verisure or Arlo device through the authenticated portal, comparing
live timings and verifying the native availability/settings path remain open.
The candidate does not start media, rename cameras or create stream sessions.
The current photo detector entities and completion fallback remain available.
[Household hardware readiness](2026-12-02-connected-hardware-readiness.md)
