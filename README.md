<p align="center">
  <img src="assets/hero-banner.svg" alt="Product Hunt Connector — Read-Only Product Hunt GraphQL v2 Listing Auditor & URL Drift Cockpit" width="100%" />
</p>

<h1 align="center">Product Hunt Connector (<code>zoth-ph</code>)</h1>

<p align="center">Zero-dependency Python 3.10+ read-only Product Hunt GraphQL v2 client, website/GitHub URL drift auditor, badge snippet generator, and loopback cockpit.</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-%3E%3D3.10-blue?style=flat-square" alt="Python >=3.10" />
  <img src="https://img.shields.io/badge/version-0.1.0-informational?style=flat-square" alt="Version 0.1.0" />
  <img src="https://img.shields.io/badge/deps-0%20stdlib%20only-lightgrey?style=flat-square" alt="Zero runtime dependencies" />
  <img src="https://img.shields.io/badge/license-MIT-green?style=flat-square" alt="MIT license" />
</p>

| Runtime deps | Default endpoint | Python | License |
| --- | --- | --- | --- |
| 0 (stdlib only) | `http://127.0.0.1:8139` | `>=3.10` | MIT |

- **Zoth Studio v2 Dossier**: [https://zoth.nullai.tech/tools/producthunt-connector](https://zoth.nullai.tech/tools/producthunt-connector)
- **Default Loopback Endpoint**: `http://127.0.0.1:8139`
- **Runtime Dependencies**: Zero external Python runtime packages (100% Python `stdlib`)
- **License**: MIT (100% free and open-source)

---

## What It Does

`producthunt-connector` (`zoth-ph`) reads live Product Hunt post metadata via GraphQL v2 (votes, weekly/monthly rank, comments, reviews, and `productLinks`), normalizes URLs (stripping `?ref=producthunt` and trailing slashes), and diffs the live listing against desired website and GitHub release URLs. Because Product Hunt developer tokens are read-only for listing links, the tool never auto-posts or mutates listings — when drift is detected, it outputs exact maker-dashboard remediation steps. Developer tokens are stored locally in `~/.config/zothos/producthunt.secret.json` with `0600` file permissions (or read from `PRODUCTHUNT_DEVELOPER_TOKEN`).

## 30-Second Quickstart

```bash
git clone https://github.com/1nc0gn30/producthunt-connector.git
cd producthunt-connector
python3 -m pip install -e .

# Start the loopback cockpit on http://127.0.0.1:8139
python3 server.py --host 127.0.0.1 --port 8139
```

Or run via the installed CLI entrypoint:

```bash
zoth-ph serve --host 127.0.0.1 --port 8139
```

```mermaid
flowchart LR
    CLI["zoth-ph CLI"] --> GQL["Product Hunt GraphQL v2 (read-only)"]
    GQL --> DIFF["URL drift diff (website / GitHub)"]
    DIFF --> OUT["Terminal report / JSON"]
    DIFF --> COCKPIT["Loopback cockpit :8139"]
    COCKPIT --> API["/api/status, /api/badges, /api/health"]
```

## CLI & API

Installed entrypoints: `zoth-ph` and `producthunt-connector`.

| Command | Description |
| :--- | :--- |
| `zoth-ph --help` | View CLI help |
| `zoth-ph login` | Prompt for a Product Hunt Developer Token (saved to `~/.config/zothos/producthunt.secret.json`, mode `0600`) |
| `zoth-ph whoami` | Verify the authenticated Product Hunt account |
| `zoth-ph status` / `zoth-ph status --json` | Fetch live listing metrics and diff website / GitHub release URLs |
| `zoth-ph comments --json` | Read recent post comments (read-only; never posts replies) |
| `zoth-ph badges --json` | Print official Featured and Review HTML embed snippets |
| `zoth-ph serve --host 127.0.0.1 --port 8139` | Start the loopback web cockpit on port `8139` |

### ZothOS v3.4.0 CLI Integration

On ZothOS v3.4.0 workstations, `producthunt-connector` is installed in `/usr/local/bin/producthunt-connector`:

```bash
producthunt-connector --json
producthunt-connector status --json
producthunt-connector serve --port 8139
```

When running on `http://127.0.0.1:8139`:

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health`, `/api/health` | Service health status, port, uptime, and token configuration boolean |
| `GET` | `/api/stats` | Request counters, uptime, and configuration summary |
| `GET` | `/api/status` | Live Product Hunt post metrics and website/GitHub URL drift report |
| `GET` | `/api/badges` | Featured and Review HTML badge snippets |
| `POST` | `/api/login` | Save a developer token (`{"developer_token": "..."}`) with local origin validation |

<details>
<summary>Repository layout</summary>

```text
src/producthunt_connector/
├── client.py       # Stdlib Product Hunt GraphQL v2 client, URL drift analyzer & HTML badge builder
├── config.py       # Desired-state config loader, URL normalizer & 0600 token storage (~/.config/zothos/)
├── cockpit.py      # Loopback ThreadingHTTPServer REST API + HTML cockpit (127.0.0.1:8139)
└── cli.py          # CLI entrypoint (`zoth-ph` / `producthunt-connector`)
server.py            # Cockpit launcher (defaults: --host 127.0.0.1 --port 8139)
bin/                 # `zoth-ph`, `producthunt-connector`, `producthunt-connector-tui` launchers
tests/               # `test_api.py`, `test_drift.py`, `test_loopback_guards.py`, `test_ph_share.mjs`
public/              # Static cockpit assets served by the loopback server
assets/hero-banner.svg  # README hero banner
```

</details>

## Testing & Verification

```bash
# Run unit and loopback HTTP cockpit tests
PYTHONPATH=src python3 -m pytest -q

# Or run with stdlib unittest
PYTHONPATH=src python3 -m unittest discover -s tests -v

# Scan repository with gitleaks
gitleaks detect --source . --no-banner --redact
```

## Support

Product Hunt Connector is **100% free and open-access software** with zero paywalls or feature gates. Optional community support:

- [☕ Buy Us a Coffee (Stripe)](https://buy.stripe.com/3cIfZg27PdKo2D64Ocfw40X)
- **Solana Tip Address**: `GG2eQbVh8ut1BK6j1A2tz7pSySdLpD38BgyEhGcxdXoK` (`solana:GG2eQbVh8ut1BK6j1A2tz7pSySdLpD38BgyEhGcxdXoK`)

## License & Attribution

MIT License — Engineered by **Neal Frazier Tech (`@1nc0gn30`) • [NullAI Platform](https://nullai.tech)** ([nealfrazier.tech](https://nealfrazier.tech)). See [LICENSE](LICENSE) for full text.
