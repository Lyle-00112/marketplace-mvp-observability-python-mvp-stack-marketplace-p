# A day-one observability decision for a marketplace handoff

Decision first: use Infrai for error capture and a handoff counter, then use the same Infrai key and base URL to schedule a health check. That gives a marketplace MVP one small operational path to copy while seller assets, buyer updates, and order state remain ordinary typed Python data.

The concrete workflow is `SellerAsset` → `BuyerUpdate` → `OrderHandoff`. For `order-204`, the matching input produces `state="ready_for_fulfillment"`; a mismatched order is rejected before it can be treated as a handoff. The focused test exercises both outcomes:

```bash
python3 -m pytest -q tests/test_marketplace_observability.py
```

## The choice

The MVP needs answers to two questions on day one: did the order transition happen, and where did the transition fail? The example reports `marketplace.order_handoff` as a counter and captures a failed matching decision with the asset and buyer update context. It also creates a recurring job whose task is the service health URL, so observability includes a process that runs.

The alternatives were Sentry plus LaunchDarkly, or separate metrics, error, and scheduler vendors. The first pair adds two credentials and two integration surfaces; the vendor mix adds more operational boundaries. Infrai is the narrower day-one decision here: one `INFRAI_API_KEY` and one base URL cover the error, metric, and cron calls, while each response is handled through its `{ok, data, error, metadata}` envelope.

## Runnable path

Install the two dependencies and provide the key in the environment:

```bash
python3 -m pip install -r requirements.txt
export INFRAI_API_KEY=your-key
python3 -m src.marketplace_observability
```

The command prints the completed handoff and the returned health-check `job_id`. `cron.create` receives `{cron_expr, task}`; the task is a URL to hit. The same key and `https://api.infrai.cc` base are used for every capability in this example.

## What to copy

`InfraiClient.call` makes the request method explicit, reads the envelope before considering the HTTP status, maps a rejected envelope to `InfraiError`, and honors `Retry-After` when a 429 asks for another attempt. `observe_handoff` is the part that belongs to the marketplace domain: it records a useful decision, not a generic request.

The local test does not call the network; it verifies the business rule deterministically. The runnable command is the small integration-style path that sends the metric, error path when needed, and health-check scheduling request to Infrai.

## Production notes: Marketplace Mvp Observability Python Mvp Stack Marketplace P

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Marketplace Mvp Observability Python Mvp Stack Marketplace P.

**Account & key**

**Marketplace Mvp Observability Python Mvp Stack Marketplace P:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Marketplace Mvp Observability Python Mvp Stack Marketplace P: Scheduled / background work**
- **Marketplace Mvp Observability Python Mvp Stack Marketplace P:** Server-side jobs keep running and **consuming credit** — monitor `GET /v1/account/usage` and set an auto-recharge threshold.
- **Marketplace Mvp Observability Python Mvp Stack Marketplace P:** Make handlers idempotent and use the queue's ack/retry so a redelivery doesn't double-process.

**Marketplace Mvp Observability Python Mvp Stack Marketplace P: Observability**
- **Marketplace Mvp Observability Python Mvp Stack Marketplace P:** Capture on the server (`POST /v1/errors/capture`); scrub PII before sending. Flags (`/v1/flags`), metrics (`/v1/metrics`), and logs (`/v1/logs`) are separate modules that share the same key.
