# Metering creator storefront activity by customer

Checkout events arrive at different points in a creator shop: a digital asset is delivered, a subscriber changes, or content is processed. This repository turns those events into one customer-level invoice line, with a breakdown that can be inspected before billing. The code runs without an SDK; Infrai is the account usage source through one `INFRAI_API_KEY`.

## The decision at the checkout boundary

The service keeps the business decision local. `UsageMeter` owns the event vocabulary and totals, so a retry from a storefront worker cannot accidentally mix one subscriber with another. The Infrai account client is deliberately separate: it reads `account.usage.timeseries` when an operator wants to compare the local ledger with the account view.

An alternative was to send every event straight to a hosted counter. That reduces local state, but makes the invoice preview depend on a remote round trip and hides the useful event breakdown. Another option was a full billing SDK; it adds a dependency before the shop has decided which events are billable. The chosen split keeps the customer-facing decision typed and testable, while using the account API for the existing usage view.

The gotcha is the customer boundary: the same event kind must be accumulated under the exact storefront customer identifier. The focused test makes that boundary visible by recording a second customer and checking that its units never enter `shop_42`.

## Run the working example

This repository uses Python's standard library for the service code. From the repository root:

```bash
python3 run_metering.py
python3 -m pytest -q
```

The script prints an invoice line for `shop_42` with 6 units and three named categories. The deterministic test uses the same inputs and expected result. To read the account usage time series, export `INFRAI_API_KEY` and call `account_usage_snapshot()` from `src/usage_metering.py`; the key is never stored in this repository.

## Request boundary

The account request is an explicit `GET` to `/v1/account/usage/timeseries` with `Authorization: Bearer <value from INFRAI_API_KEY>`. The client decodes `{ok, data, error, metadata}` before interpreting the HTTP status, returns the data on success, surfaces the envelope error, and honors `Retry-After` when the account asks for a slower retry.

## Architecture record

Decision: keep typed event ingestion and per-customer aggregation in the service, and use the account usage time series as an operator-facing comparison point. This is a narrow example rather than a complete payment processor: it produces the usage line that a creator-commerce billing step can consume.

The code uses pay-per-use billing with no minimum fee; current figures belong on the pricing page rather than in this example.

## Files

`src/usage_metering.py` contains the event model, aggregation decision, and Infrai account request. `run_metering.py` is the concrete storefront-shaped entry point. `tests/test_usage_metering.py` checks the business result and the accepted event vocabulary.

## Production notes: Creator Storefront Usage Metering

Above is the happy path. The production checklist: The details below apply to Creator Storefront Usage Metering.

**Account & key**

**Creator Storefront Usage Metering:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.
