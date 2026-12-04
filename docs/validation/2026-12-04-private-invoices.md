# Private Verisure invoices

## Public official web source

The Spanish 3.9.0 public bundle maps `BILLS` to service 51. The standard
invoice screen calls `xSInvoiceList` with the selected installation. It later
sends the exact invoice number and contract from the chosen row to
`xSInvoice`, along with the same installation. Both calls omit the optional
bill type in this screen. The PDF helper passes the returned data to
`viewPdfBase64`. A separate Receipts route explicitly supplies bill type
`R`. HA selects only the invoice number, contract identifier and date.
[Official billing help](https://www.verisure.es/cliente/facturacion) · [Official main bundle](https://customers.verisure.es/3.9.0/static/js/main.92db4f09.js) · [Official invoice screen](https://customers.verisure.es/3.9.0/static/js/7044.19a941c0.chunk.js) · [Official receipts screen](https://customers.verisure.es/3.9.0/static/js/2108.605a906c.chunk.js)

| Asset | SHA-256 |
|---|---|
| Main | `08415ec41c6341df5a713a181153dadbf0cda380d3ba50e23f00a30722063b23` |
| Standard invoice screen | `d8faa18f8b858f9b895a7d5b78ce93a75993587986010f5e6bea107fcff08322` |
| Receipts screen | `d5ba5be764b42fb3c3494609af4725033abcd6230ddd6107adb29e1c3a4766c2` |

The included `ContractInfo` operation returns grouped summary fields. The
main bundle maps the separately entitled `/contracts` route to service 512.
Verisure's Spanish help describes SMS verification for a copy under
**Mi contrato**. That is a separate document journey with its own scope
and evidence requirements. [Official contract and billing help](https://www.verisure.es/cliente/facturacion)

## Synthetic candidate acceptance

- The installation device button and My Verisure panel lead to one explicit
  list action, followed by one request for the selected PDF. Tests confirm
  the minimal GraphQL projections and use of the existing roster selection
  for download. The Spanish request uses a fixed origin, bounded reads and
  disabled redirects. It accepts a direct base64 PDF or its explicit PDF envelope.
- The attachment selection is volatile, scoped to the exact HA refresh token,
  installation, Verisure session and observed invoice pair. Unauthorized,
  replaced, expired, concurrent or revoked requests cannot release bytes.
  Malformed and oversized content, service pauses and a verification
  challenge all produce an actionable terminal result. The contract identity,
  invoice number and PDF stay outside the catalog, notifications and logs.
- Chrome exercised the compiled Spanish panel against an invented HA
  response. Opening the native-link route started at zero requests. The
  explicit list showed a localized civil date. The selected attachment
  produced one blob of type `application/pdf` with the generic filename and
  expected synthetic bytes. Hide removed the list, a new challenge displayed
  official verification guidance and administrator revocation removed the
  section.
- The pinned Core 2026.11.2 suite passed 5,828 cases. The invoice application,
  PDF validation, HA views and native button have complete measured line and
  branch coverage. The Node suite passed 301 cases with complete measured
  line, branch and function coverage. Core 2026.11.3 passed 52 compatibility
  cases across invoices, incident history and remote inspection reports.
  An isolated Core 2026.11.3 boot served the
  packaged panel exactly and required authentication on both endpoints. A
  rollback boot served the prior panel and returned HTTP 404 for both routes.
  All 301 runtime files matched the Git index. Candidate ZIP SHA-256
  `8ca481ed7f48217ac1cab9f408bbe52522a7bdc6712305f4bbedf9e0a5c143ca`.

## Household acceptance

Household invoice entitlement, a live PDF and equivalent app/HA timings have
still to be verified. This evidence uses public assets and synthetic data.
