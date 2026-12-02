# My Verisure panel

This is the product panel source. Its controller uses the existing administrator
catalog and HA management services. Provider permissions, admission, readback and
shared observations remain in Python. No secrets are accepted by this WebSocket
consumer. HA's protected reconfiguration surface remains the current SMS/Wi-Fi UI.

Reproduce the checked-in bundle using Node 24 and pnpm 10.34.0:

```sh
cd frontend
pnpm install --frozen-lockfile --ignore-scripts
pnpm test
pnpm build
pnpm check
```

The lock pins `@vypdev/ha-ui@0.1.0-next.5`, Lit 3.3.3 and esbuild 0.28.2.
Caller-owned card/button subclasses do not register or overwrite shared `vyp-*`
tags. The shipped asset includes upstream and Lit license notices. CI checks the
compiled bundle against these locked sources. HA serves local assets and an
administrator-only panel; no CDN request is made.

The `demo` files are a synthetic HA transport, excluded from the integration
artifact. To inspect the exact compiled product consumer, copy the demo files and
`custom_components/my_verisure/frontend/panel.js` into one disposable directory,
then serve that directory with a loopback-only HTTP server. The demo has two fake
installations and an explicit fake command counter, theme, failure and permission
toggles. It cannot reach HA or Verisure. This proves rendering and interaction,
not household/provider acceptance.

The first panel slice covers physical-device aliases, partial-mode participation,
chime and an explicit program read. Remaining installation families, embedded
protected flows and eligible household hardware acceptance remain in APP-9.
