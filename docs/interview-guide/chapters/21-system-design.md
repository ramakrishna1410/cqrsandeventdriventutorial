# System Design Scenarios

Integration Tech Lead interviews often include a 30–45 minute design exercise. Use this framework every time.

## The framework (RADIO-S)

1. **Requirements** – functional (what flows, which systems) and non-functional (volume, latency, availability, security, compliance, ordering, consistency). *Ask questions first.*
2. **APIs & contracts** – endpoints, events, payloads, versioning, error format.
3. **Design** – components and Azure services; draw the flow; sync vs async decisions.
4. **Infrastructure & operations** – networking, IaC, CI/CD, environments.
5. **Observability** – telemetry, correlation, alerts, DLQ handling.
6. **Security & scale** – identity per hop, secrets, throughput math, failure modes and trade-offs.

## Scenario 1 – Employee onboarding integration

> *"When HR creates an employee, IT must create an AD account, payroll must create a record in SAP, facilities must assign a desk, and the employee gets a welcome email. Some systems are SaaS, SAP is on-premises."*

**Clarify**: ~500 hires/day, peaks at month start; payroll must eventually succeed (no loss); approval needed for contractors; audit trail required; SAP reachable only from the corporate network.

**Design**:

```text
HR portal (SPA) ──OAuth PKCE──► Front Door/WAF ──► APIM (validate-azure-ad-token, rate-limit)
                                              └──► Users.API (App Service)  ── Azure SQL (+ outbox)
                                                     │ outbox relay
                                                     ▼
                                          Service Bus topic: employee-events
            ┌──────────────┬──────────────┬─────────────────┬──────────────────┐
            ▼              ▼              ▼                 ▼                  ▼
  Durable Function   Logic App Std    Logic App        Function (email)    Audit sub → Log Analytics
  orchestrator:      SAP connector    ServiceNow       via ACS Email /
  AD account →       via on-prem      ticket (desk)    O365 connector
  approvals (wait    data gateway /
  for event) →       VNet
  compensations
```

**Key decisions to state**:
- The outbox in Users.API guarantees the `EmployeeCreated` event (no dual write).
- A topic with subscriptions decouples each downstream system; adding a new system needs no producer change.
- Orchestration (Durable Functions) only where there are dependencies and approvals; choreography for independent reactions.
- Idempotent consumers keyed by employee id plus event id; sessions by employee id if ordering of Created/Updated matters.
- SAP: Logic Apps Standard with the SAP built-in connector over VNet/ExpressRoute; retries with backoff; DLQ plus a manual resubmission runbook.
- Security: managed identities everywhere, Key Vault for SAP credentials, private endpoints.
- Observability: correlation id = employee onboarding id across all steps; workbook showing onboarding status; alerts on DLQ and stuck orchestrations.

## Scenario 2 – Partner API platform

> *"Expose our order and inventory APIs to 200 B2B partners with different SLAs."*

- APIM Premium/Standard v2: **products** per tier (Bronze/Silver/Gold) with quotas and rate limits; developer portal with self-service onboarding plus approval workflow.
- Auth: OAuth client credentials per partner (Entra ID app registrations or Entra External ID); mTLS for high-risk partners; subscription keys for metering.
- Contracts: design-first OpenAPI, Spectral linting, versioning (`/v1`, `/v2`), Sunset headers, changelog.
- Backends: ASP.NET Core APIs on App Service/ACA behind private endpoints; Redis cache for inventory reads; APIM response caching for hot GETs.
- Webhooks for partners: Event Grid custom topic → partner webhook subscriptions with validation and retries, or async request-reply for long operations.
- Monetisation/analytics: APIM analytics, `log-to-eventhub` → Fabric/Power BI for usage reporting and billing.
- Non-functional: multi-region APIM gateways + Front Door for latency/DR; load tests per tier; capacity alerts.

## Scenario 3 – Nightly file integration from a legacy ERP

> *"The ERP drops a 2 GB CSV of price changes every night; three systems need it by 6 AM."*

- SFTP-enabled Blob Storage (or Logic App SFTP connector) → **BlobCreated** event via Event Grid → Service Bus queue (reliable trigger).
- Function or Data Factory splits the file into chunks (claim check: messages carry blob ranges/URIs) → topic `price-changes` → subscribers per target system.
- Durable Functions fan-out/fan-in for parallel processing with progress tracking; idempotent upserts.
- Completion: aggregator marks the batch done, then publishes `PriceBatchCompleted`; an alert fires if it hasn't completed by 05:30.
- Re-run safety: batch id, checkpointing, DLQ for bad rows, reconciliation report (row counts in vs. out).

## Scenario 4 – Migrate a monolith's integrations to Azure

Answer with chapter 18: assess → landing zone → APIM façade over existing endpoints → secure + observe → strangle by capability → messaging behind an abstraction (RabbitMQ/MSMQ → Service Bus) → decommission by telemetry.

## Capacity math you can do on a whiteboard

| Quantity | Example |
|---|---|
| Requests/second | 2 M calls/day ÷ 86 400 ≈ **23 rps** average; plan for peak ×5–10 → ~200 rps |
| Message throughput | 500 hires/day × 6 events = 3 000 msgs/day, tiny for Service Bus Standard |
| Payload | 2 KB event × 3 000 = 6 MB/day |
| Cache | 100 k users × 1 KB = ~100 MB → C1/C2 Azure Cache for Redis |
| Functions | Execution time × executions → Flex Consumption cost; Premium if VNet + no cold start |

## Trade-off phrases interviewers like

- "We prefer **eventual consistency** here because the business accepts a few seconds' delay, and it buys us resilience when SAP is down."
- "I'd start with **Service Bus Standard**; Premium only if we need private endpoints, large messages or predictable latency."
- "**Logic Apps** for the SaaS connectors to reduce custom code, but the business rules stay in our API so they're testable and versioned."
- "The gateway does **coarse-grained** security (token valid, quota); the API does **fine-grained** authorization (this user may edit this employee)."
