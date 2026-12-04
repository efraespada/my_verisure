# Private Activity CSV export

## Official source

The public 3.9.0 Spanish timeline offers CSV from a non-empty timeline. The
country predicate excludes France. The handler repeats its offset-zero
`xSActV2` search with the current filter and a 300-row request. The shared
formatter writes the reported date, alias, device, user and source in that
order, separated by semicolons with a UTF-8 byte order mark.
[Timeline](https://customers.verisure.es/3.9.0/static/js/2656.dc21f5a7.chunk.js)
· [CSV formatter](https://customers.verisure.es/3.9.0/static/js/7251.b8a6743f.chunk.js)
· [Country predicate](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js)

The retained Timeline and formatter digests are
`257ff7dc63c9aee5baf87a474a88c904ae9d8cf3b694b04158dfc4f4f889d221` and
`99421b8f9bc2752327db806065a665b64867ac8c77bf8678397fbdb063861037`.
The shared main digest is recorded with the
[timeline contract](2026-12-02-private-history-contracts.md).

## Home Assistant contract

The installation-device link and My Verisure sidebar open the same Activity
view. A download is available for a non-empty, current Activity receipt and
the current HA administrator and Verisure owner with active service 506.
It uses the integration's Spanish provider transport. The server resolves
the dates and signal selection from the current receipt, checks it again
around dispatch and publication, and reads once from offset zero with a
300-row bound. The export follows the HA Activity filters. The official
client's additional country, panel and entitlement display exclusions
retain their own parity gate.

The authenticated attachment uses a fixed filename and cache control. It
quotes fields, escapes embedded delimiters and quotes, and neutralizes
formula prefixes in provider text. The five selected columns exclude
provider event identifiers and media. Content stays outside the HA
management catalog and service results. The browser only saves while the
same installation, actor, route and current Activity receipt are visible.
New pages and expiry invalidate prior selections. A provider challenge or
pause shows an explicit status and ends the attempt without retry.

## Synthetic validation

- All 6,339 pinned Python tests passed. The project and notification
  coverage gates passed.
- The 57 focused application and HA tests passed. The export projection and
  scope covered all 47 executable lines and 16 branches. The private
  attachment view covered all 18 executable lines and 4 branches.
- HA tests verified the same date and signal filters, one export with no
  extra page read or login, the exact CSV attachment, wrong and expired
  receipts, concurrent requests, revoked authority, pauses and challenges.
- All 352 frontend tests passed with full measured line, branch and function
  coverage. Chrome opened the compiled panel through the native-style link
  with zero export requests. One click sent the test CSV to browser downloads.
  The second click reported a simulated provider pause. Removing the
  administrator admission removed the control at the same request count.
- Core 2026.11.3 passed all 62 selected export, photo, history and native
  entity cases.
- The 334 ZIP entries matched the staged runtime files. Isolated Core
  2026.11.3 served exact panel bytes for the candidate and household
  rollback. The unauthenticated export returned HTTP 401 on the candidate
  and HTTP 404 on the rollback.
  Candidate SHA-256 `172a6dcd4ad40936a2e89cbf18a7f7c6cc0f2387a12de135e81318733229537b`.
  Panel SHA-256 `6600e243ef48aa6f9dd69fb52c5f8e6b46e508e12bde68cbf2d9230a40ffc423`.
  [Draft review](https://github.com/efraespada/my_verisure/pull/12)

## Household acceptance

An authenticated household export and equivalent official-app and HA timings
remain pending. This checkpoint makes no household query or configuration
change.
