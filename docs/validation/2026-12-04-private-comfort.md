# Private Comfort from the panel and installation card

## Contract and scope

The official welcome-screen observation and the earlier household read showed
an outdoor forecast alongside an empty list of indoor environmental devices.
The outdoor locality was supplied by the provider. It did not establish the
location of an indoor HA device. [Correlated observation](2026-12-02-comfort-observation.json)
· [Official and synthetic presentation evidence](2026-12-02-comfort-panel.md)

The installation-device button opens the same Confort y clima section as the
dashboard. Opening it makes zero provider requests. Both routes require an
active HA administrator, an enabled installation device, enabled management,
an authenticated Verisure owner and active visible service 68.

An explicit read uses authenticated, uncacheable HTTP in HA and issues one
bounded `xSComfort` query. The query selects indoor display names, temperature
and humidity, and the outdoor readings and forecast days. The result omits
provider locality, device references, air-quality codes and forecast codes.
The distinct automation action `my_verisure.get_comfort` retains its existing
response. No discovery, polling or retry was added.

The catalog carries an opaque binding to the installation and Verisure session.
The response is scoped to the current HA refresh token and discarded if either
session, the permission or the selected entry changes. Provider verification
or a service pause stops the read. The panel retains the separately dated last
successful result on a recoverable failure, clears it when verification is
required, and marks observations stale after five monotonic minutes. The
receipt time does not establish when the provider measured a reading.

## Synthetic verification

The HA HTTP and native-link cases use a synthetic forecast-only fixture with
6 °C and 100% humidity. Tests check one request per explicit read, the exact
minimal GraphQL projection, absence of the locality from the HTTP and catalog
responses, and authorization, duplicate reads, revocation, provider pauses and
verification. Indoor fixtures preserve real zeroes and keep unavailable
measurements separate from a reported empty list. Frontend tests confirm that
the transport uses one private POST and that mismatched or late results do
not become current observations.

The compiled Spanish panel in isolated Chrome at 390 × 844 opened and scrolled
to Comfort from the native anchor. Enter started one POST and displayed the
empty indoor list and outdoor forecast separately. Simulated revocation
removed the whole section. The case produced zero page errors or horizontal
overflow. Core 2026.11.3 passed 558 focused cases across management, transport
and panel compatibility.

## Household gate

The shared native link and HTTP transport have synthetic evidence. The
household forecast-only evidence is from the earlier read. A new household
deployment, paired official/HA timing and a live eligible indoor sensor
remain open. No provider mutation or SMS was used for this slice.
