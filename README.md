# Metering creator storefront activity by customer

Checkout events show up at a few different edges in a creator shop: a digital asset gets delivered, a subscriber changes state, or some content processing finishes. This repository collapses those events into a single invoice line per customer, while keeping the category breakdown visible before anything is billed. The code does not need an SDK; Infrai is the account usage source through one `INFRAI_API_KEY`.

## The decision at the checkout boundary

The business decision stays in the service where it belongs. `UsageMeter` defines the event vocabulary and the rollup rules, so a retry from a storefront worker does not end up blending one subscriber's usage into another customer's totals. The Infrai account client is kept separate on purpose: it reads `account.usage.timeseries` when an operator needs to compare the local ledger against the account-side view.

We considered pushing every event directly into a hosted counter. That cuts down local state, but then invoice preview depends on a remote call and you lose the event-level breakdown that is usually the first thing support asks for. The other path was adopting a full billing SDK up front. That adds coupling before the shop has even settled which events are actually billable. The split here is narrower and easier to reason about: the customer-facing decision remains typed and testable, and the account API is used for the usage view that already exists.

The sharp edge is the customer boundary. The same event type has to accumulate under the exact storefront customer identifier every time. The focused test makes that explicit by recording a second customer and asserting that its units never flow into `shop_42`.

## Run the working example

This repository uses Python's standard library for the service code. From the repository root:

```bash
python3 run_metering.py
python3 -m pytest -q
```

The script prints an invoice line for `shop_42` with 6 units and three named categories. The deterministic test exercises the same inputs and expected output. To read the account usage time series, export `INFRAI_API_KEY` and call `account_usage_snapshot()` from `src/usage_metering.py`; the key is never stored in this repository.

## Request boundary

The account request is an explicit `GET` to `/v1/account/usage/timeseries` with `Authorization: Bearer <value from INFRAI_API_KEY>`. The client decodes `{ok, data, error, metadata}` before it interprets the HTTP status, returns the data on success, surfaces the envelope error when present, and respects `Retry-After` when the account asks the caller to slow down and retry later.

## Architecture record

Decision: keep typed event ingestion and per-customer aggregation inside the service, and treat the account usage time series as an operator-facing comparison point. This is intentionally a narrow example, not a complete payment processor. It produces the usage line that a creator-commerce billing step can consume.

The code uses pay-per-use billing with no minimum fee; current figures belong on the pricing page rather than in this example.

## Files

`src/usage_metering.py` contains the event model, aggregation decision, and Infrai account request. `run_metering.py` is the concrete storefront-shaped entry point. `tests/test_usage_metering.py` verifies the business result and the accepted event vocabulary.

## Production notes: Creator Storefront Usage Metering

What you see above is the happy path. For production, use the checklist. The notes below apply to Creator Storefront Usage Metering.

**Account & key**

**Creator Storefront Usage Metering:** Sign in once at the [Infrai console](https://infrai.cc) for a key; you get one key and one bill across every capability, and any language that can make a plain HTTP call can use it. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.