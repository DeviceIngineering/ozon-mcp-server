# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[semantic versioning](https://semver.org/).

Русская версия истории изменений живёт в README.ru.md и в заметках проекта.

## [Unreleased]

Every Seller API call was checked against the OpenAPI schema published on
docs.ozon.ru as of 2026-12-29 (follow-up to issue #6).

### Fixed
- `ozon_orders_fbs` ignored its status filter, and `ozon_orders_fbs_unfulfilled` had no
  valid one: `/v4/posting/fbs/list` expects `filter.statuses` and `sort_dir`, not
  `filter.status` and `dir`. Unfulfilled orders now come from
  `/v4/posting/fbs/unfulfilled/list`, filtered by assembly deadline.
- `ozon_orders_fbo`, `ozon_delivery_methods`, `ozon_carriage_delivery_list` and
  `ozon_product_stocks` could not go past the first page: these endpoints take `cursor`.

### Changed
- Promotions moved to the endpoints that replaced v1 on 2026-10-19: `/v2/actions/*`,
  `/v1/actions/products/update` and `/v2/actions/auto-add/products/*`. Prices in
  responses are now `{amount, currency}` objects and there is no `result` wrapper.
  `ozon_actions_activate` also changes the price limit in the product card.
- `ozon_action_auto_add_delete` requires `auto_add_date`.
- `ozon_product_update_images` uses `/v2/product/pictures/import`, accepts `offer_id`
  or `product_id`, and returns a `task_id`.
- `ozon_supply_order_timeslots` uses `/v2/supply-order/timeslot/list`.
- Reviews use `/v2/review/*`; `ozon_review_reply_delete` takes `comment_id` and `sku`.
- `ozon_finance_realization` returns XLSX report links: `/v2/finance/realization` is
  switched off on 2027-01-17 and has no reports generated after 2026-11-01.
- `ozon_finance_cash_flow` returns `/v1/finance/balance` data, 30 days max: the old
  endpoint is switched off on 2027-02-03.

### Removed
- `ozon_order_fbs_act_create`: switched off on 2026-09-07, use `ozon_carriage_create`
  and `ozon_carriage_approve`. 156 tools → 155.
- `containers_count` in `ozon_carriage_create`: the endpoint has no such field.

## [2.5.2] — 2026-09-05

### Fixed
- Same registry limit as the Wildberries twin: `server.json` description was 143
  characters against a cap of 100, so every MCP Registry publish returned 422.
  Shortened and covered by a test.

## [2.5.1] — 2026-09-05

### Fixed
- `commission_ratio` in accruals arrives as a leaked protobuf wrapper —
  `value:"0.420000"` instead of `0.42` — and a model reads that as text. Numbers in
  that shape are now unwrapped when accruals are read (issue #6).

### Removed
- `ozon_product_geo_restrictions` and `ozon_order_fbs_timeslot`: both endpoints are
  gone. Verified without performing anything — a body that fails type validation
  returns 404 «page not found», exactly like a made-up path, while a live path
  answers differently. 158 tools → 156.

## [2.5.0] — 2026-09-04

### Added
- `ozon_finance_accrual_types` — the reference that explains what each `type_id` in the
  finance data means, and `ozon_finance_totals` now uses it: instead of «32: -9526» the
  answer reads «32 — Логистика: -9526». 124 service types, cached per client.
- `ozon_carriage_delivery_list` — delivery methods and their carriages. This is where
  `delivery_method_id` for `ozon_carriage_create` comes from; without it the new
  carriage flow was unusable.
- `ozon_action_auto_add_products`, `ozon_action_auto_add_candidates` and
  `ozon_action_auto_add_delete` — Ozon adds goods to promotions on its own, and these
  show what it plans to add and let you take goods out. 151 tools → 158.

### Fixed
- Retries on 429 and 5xx in the Seller client. With finance walking the period day by
  day, one tool call is now dozens of requests, and Ozon's rate limit became reachable
  in normal work — the accrual type reference was silently lost to a 429 before this.

### Notes
- Checked against the method list the API key actually exposes (`/v1/roles`, 540
  methods): `/v1/returns/rfbs/*` and `/v1/analytics/average-delivery-time` are listed
  but answer 404, so the existing v2 return endpoints stay.

## [2.4.5] — 2026-09-04

### Fixed
- Finance moved off the endpoints Ozon retired. `/v3/finance/transaction/list` and
  `/totals` were announced for 2026-09-08 but already answer 400, so
  `ozon_finance_transactions` and `ozon_finance_totals` are now built from
  `/v1/finance/accrual/by-day`. That endpoint takes exactly one day per call, so the
  period is walked day by day (31 days max per call) with `last_id` pagination.
  Totals are recomputed by accrual category and service `type_id`; returns are
  type_id 45 and 59, while return logistics (type_id 32) belongs to delivery —
  Ozon splits by service, not by operation type.
- `/v2/posting/fbs/act/create` is switched off on 2026-09-07. Added
  `ozon_carriage_create` and `ozon_carriage_approve` as the replacement. The new
  endpoint accepts an empty body and would create a real carriage over every
  available posting, so `delivery_method_id` is required here even though Ozon
  does not require it.

### Added
- Key expiry in diagnostics: `POST /v1/roles` returns `expires_at`, so an expiring
  Seller API key is now reported up to 30 days ahead instead of surfacing as a 401
  in the middle of work. Verified on a live account: 21 days left.
- `compact` preset for `ozon_finance_transactions` — a single day is 177 accruals,
  52 134 characters; the preset cuts it to 15 934.

## [2.4.4] — 2026-09-04

### Changed
- Short descriptions now say what the long ones already did: the GitHub repository
  description, the PyPI summary and `server.json` for the MCP Registry mention that
  response sizes are measured on a live account and trimmed (476k → 64k tokens). Those
  three strings are what directories, GitHub search and link previews actually show —
  the README sections were invisible to all of them.

## [2.4.3] — 2026-09-04

### Fixed
- Docker build broke again in 2.4.2: `README.md` is excluded by `.dockerignore`, and
  since 2.4.2 that is exactly the file `pyproject.toml` points `readme` at. The CI
  added in 2.4.1 caught it on the first run — which is what it was added for.

## [2.4.2] — 2026-09-04

### Changed
- English README is now the default one; the Russian text moved to `README.ru.md`
  and the language switcher badges follow. The PyPI page and directory listings read
  the default README, so they are English now too.
- `Context budget` and `Design decisions` sections added in all three languages.
- Repository description translated to English with search keywords.

### Added
- `docs/social-preview.png` (1280×640) for link previews.
- `glama.json` declaring the maintainer for the Glama directory.

## [2.4.1] — 2026-09-03

### Fixed
- `docker compose up -d --build`, the first command in the README, failed on
  `pip install .`: `pyproject.toml` references `LICENSE` and the README, and the
  Dockerfile copied neither. Broken since the PyPI packaging landed — the wheel built
  fine, so nothing surfaced it until someone built the image.

### Added
- `.github/workflows/ci.yml`: pytest on Python 3.11 and 3.12, a Docker build, and a
  check that the built image answers `initialize` and returns a non-empty tool list.

## [2.4.0] — 2026-09-03

### Added
- Tool profiles (`ozon_mcp/toolsets.py`, `OZON_TOOLSETS`): a client without tool search
  pays for the whole catalogue on every request. `pricing,ads` keeps 57 tools and 5 425
  tokens instead of 151 and 12 686; `orders` keeps 33 and 2 611. The `core` profile —
  stores, diagnostics, degradations, company — is always on. Disabled profiles are named
  in the `ozon_list_shops` description, and calling a disabled tool answers which profile
  contains it, so the assistant states the reason instead of "this is not possible".

## [2.3.0] — 2026-09-03

### Added
- Response shaping (`ozon_mcp/shaping.py`): `view: compact | full` presets for the seven
  heaviest tools, a truncation signal when exactly `limit` records come back, and a size
  guard that cuts server-side instead of letting the client truncate silently.
- `search` and `depth` for `ozon_category_tree` — the API has neither and returns all
  9 797 nodes, 266 324 tokens, over 10× the client ceiling. The default is now the top
  level only: 979 tokens.
- `scripts/collect_corpus.py` and `scripts/measure_corpus.py`: snapshot real responses
  from a live account (PII masked before writing, corpus git-ignored) and measure what
  they cost. Corpus of 16 responses: 476 158 → 63 845 tokens.

### Notes
- Response shaping hangs on a contextvar: the dispatcher is one if-chain with 150 `_json`
  calls, and threading the tool name through every branch would be 150 chances to miss one.
- Null-stripping was implemented, measured at 0.2% on real data — the API returns zeros as
  the string `"0"` — and dropped.

## [2.2.1] — 2026-09-03

### Fixed
- `"default"` in the `limit` schema of `ozon_analytics` still advertised 1 000 while the
  handler had been lowered to 100. No error surfaced: the model reads the schema, believes
  it has 1 000 records, receives 100, and would report a conclusion about the whole
  catalogue. `test_limit_defaults_are_modest` now fails if any default exceeds 500.

## [2.2.0] — 2026-09-03

### Changed
- Definitions of 151 tools: 18 386 → 12 344 tokens with a single store configured.
  One-sentence descriptions (English wording plus Russian keywords for discovery),
  `shop_id` dropped from the schemas when only one store exists, empty schema fields no
  longer serialised, `[P1]`–`[P3]` prefixes removed and `[P0]` kept.
- Responses serialised without indentation; `ensure_ascii=False` retained, since escaping
  Cyrillic would add 32%.
- Default `limit` for `ozon_analytics` lowered from 1 000 to 100.

## [2.1.x] and earlier

See the git history and GitHub releases.

[2.5.2]: https://github.com/DeviceIngineering/ozon-mcp-server/releases/tag/v2.5.2
[2.5.1]: https://github.com/DeviceIngineering/ozon-mcp-server/releases/tag/v2.5.1
[2.5.0]: https://github.com/DeviceIngineering/ozon-mcp-server/releases/tag/v2.5.0
[2.4.5]: https://github.com/DeviceIngineering/ozon-mcp-server/releases/tag/v2.4.5
[2.4.4]: https://github.com/DeviceIngineering/ozon-mcp-server/releases/tag/v2.4.4
[2.4.3]: https://github.com/DeviceIngineering/ozon-mcp-server/releases/tag/v2.4.3
[2.4.2]: https://github.com/DeviceIngineering/ozon-mcp-server/releases/tag/v2.4.2
[2.4.1]: https://github.com/DeviceIngineering/ozon-mcp-server/releases/tag/v2.4.1
[2.4.0]: https://github.com/DeviceIngineering/ozon-mcp-server/releases/tag/v2.4.0
[2.3.0]: https://github.com/DeviceIngineering/ozon-mcp-server/releases/tag/v2.3.0
[2.2.1]: https://github.com/DeviceIngineering/ozon-mcp-server/releases/tag/v2.2.1
[2.2.0]: https://github.com/DeviceIngineering/ozon-mcp-server/releases/tag/v2.2.0
