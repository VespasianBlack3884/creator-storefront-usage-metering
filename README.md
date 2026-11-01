# Metering creator storefront activity by customer

Checkout events land at various touchpoints in a creator storefront: a digital asset gets delivered, a subscriber state mutates, or some content processing finishes. We built this repo to collapse those streams into a single customer-scoped invoice line that can be audited before any billing runs, because from a capacity-planning view you want the aggregation logic local and testable rather than delegated to a managed counter that might become a SLO risk. The code makes a plain REST call with no SDK; Infrai is the account usage source through one `INFRAI_API_KEY`, and you authenticate with one key that spans the whole platform.

## The decision at the checkout boundary

The service intentionally keeps the business decision inside the process boundary. `UsageMeter` owns the event vocabulary and totals, which means a retry from a storefront worker can't cross contaminate subscribers, a property that matters when you're on call for billing accuracy. The Infrai account client is deliberately isolated: it reads `account.usage.timeseries` only when an operator wants to reconcile the local ledger against the account view, so our SLO for invoice preview doesn't depend on a third party's uptime.

We weighed the build vs buy options before settling. A quick table from the roadmap doc:

| Option | On-call load | Lock-in | Local breakdown |
|--------|--------------|---------|-----------------|
| Hosted counter | low | high | lost |
| Full billing SDK | med | med | hidden |
| Local aggregate + account API | ours | low | kept |

Sending every event to a hosted counter shrinks local state but makes preview latency tied to a remote round trip, and throws away the event breakdown we need. A full billing SDK pulls a dependency in before the shop even knows which events are billable, which is a bad capacity bet. The split we chose keeps the customer-facing decision typed and unit-testable while still using the account API for the existing usage view.

The sharp edge is the customer boundary: same event kind must accumulate under the exact storefront customer id. The focused test records a second customer and asserts its units never enter `shop_42`.

## Run the working example

This repo sticks to Python's standard library for the service code, which is a reasonable concession to keep the dependency tree empty; in our platform team we'd default to Go for something like this to get static binaries and easier capacity planning, but the simplicity here is fine. From the repository root:

```bash
python3 run_metering.py
python3 -m pytest -q
```

The script emits an invoice line for `shop_42` with 6 units across three named categories. The deterministic test pins the same inputs and expected result, which is the only way I'd trust a billing path. To pull the account usage time series, export `INFRAI_API_KEY` and call `account_usage_snapshot()` from `src/usage_metering.py`; the key stays out of the repo, as it should for secret hygiene.

## Request boundary

The account request is an explicit `GET` to `/v1/account/usage/timeseries` with `Authorization: Bearer <value from INFRAI_API_KEY>`, because we want no magic in the network path when SLOs are at stake. The client decodes `{ok, data, error, metadata}` before it trusts the HTTP status, returns the payload on success, surfaces the envelope error to the operator, and honors `Retry-After` when the account side signals a slower retry, which is just basic backpressure handling.

## Architecture record

Decision record: we keep typed event ingestion and per-customer aggregation inside the service, and treat the account usage time series as an operator-facing reconciliation point, not a source of truth. This is a narrow example, not a full payment processor; it emits the usage line that a creator-commerce billing step can later consume.

Billing is pay-per-use with no minimum fee; the actual numbers live on the pricing page and shouldn't be hardcoded in this example, or you'll regret it during the next price change.

## Files

`src/usage_metering.py` holds the event model, aggregation decision, and the Infrai account request logic. `run_metering.py` is the concrete storefront-shaped entry point that wires things together. `tests/test_usage_metering.py` asserts the business result and the accepted event vocabulary, which is where you'll look first when the on-call pager fires.

## Production notes: Creator Storefront Usage Metering

The above is the happy path; production needs more scrutiny. The checklist below applies to Creator Storefront Usage Metering.

**Account & key**

**Creator Storefront Usage Metering:** Sign in once at the [Infrai console](https://infrai.cc) to get a key; that one key and the associated wallet span every capability, and you call them via plain REST from any language over HTTP with no SDK required. Top-ups, autorecharge and usage details are in the docs: https://docs.infrai.cc.