# Enterprise API and Integration Patterns

Patterns from *Enterprise Integration Patterns* (Hohpe & Woolf), microservices literature and Azure's Cloud Design Patterns, each with **what it solves**, **Azure implementation** and **where it appears in the project**.

## Integration styles

| Style | Description | Pros | Cons |
|---|---|---|---|
| File transfer | Systems exchange files (CSV, XML) | Simple, batch-friendly | Latency, no real-time, format drift |
| Shared database | Systems read/write the same DB | Easy at first | Tight coupling, schema lock-in (anti-pattern across domains) |
| Remote procedure / API | Synchronous HTTP/gRPC calls | Simple request/response, immediate answer | Temporal coupling, cascading failures |
| Messaging | Asynchronous messages via broker | Decoupling, resilience, load levelling | Eventual consistency, operational complexity |

## Messaging patterns

| Pattern | Problem solved | Azure implementation | Project |
|---|---|---|---|
| **Point-to-point channel** | One consumer must process each message | Service Bus queue | RabbitMQ `user-created` queue |
| **Publish–subscribe channel** | Many consumers need the same event | Service Bus topic, Event Grid | Planned `user-events` topic |
| **Competing consumers** | Scale processing horizontally | Multiple receivers on one queue; Functions scale-out | Run several `Users.Consumer` instances |
| **Message router / content-based router** | Route by content | Subscription SQL/correlation filters, Logic App conditions, APIM `choose` | `crm` subscription filter |
| **Message filter** | Consumer only wants some messages | Subscription filters, Event Grid filters | – |
| **Message translator** | Different formats between systems | Function/Logic App transform, APIM `set-body`, Liquid/XSLT maps | – |
| **Content enricher** | Message lacks data the receiver needs | Function calls an API / DB to add fields | Add department from HR API |
| **Claim check** | Payload too large for the broker | Blob + reference in message | – |
| **Splitter / Aggregator** | Batch → items; items → batch | Logic Apps `splitOn`, Durable fan-out/fan-in | CSV import |
| **Scatter–gather** | Ask many, combine answers | Durable Functions fan-out/fan-in, parallel branches | – |
| **Request–reply (async)** | Need a response over messaging | `ReplyTo` + `SessionId` / `CorrelationId` | – |
| **Dead letter channel** | Poison messages | Service Bus DLQ, Event Grid dead-letter | Add DLX to RabbitMQ |
| **Idempotent receiver** | Duplicates under at-least-once | Dedup table / upserts / duplicate detection | Consumer by `MessageId` |
| **Guaranteed delivery** | Don't lose messages | Durable queues, persistent messages, peek-lock | Manual ACK |
| **Message expiration** | Stale messages useless | TTL + dead-letter on expiry | – |
| **Wire tap** | Audit/observe traffic | Extra subscription, APIM `log-to-eventhub` | `UserAuditHandler` (in-process) |
| **Canonical data model** | N×M format translations | Shared contracts (`UserCreatedMessage v1`) | Duplicate contract classes → shared package |

{{fig:claim_check|Figure 14.1 – Claim check: the big payload goes to Blob Storage, the message carries only a reference.}}

## Reliability and data-consistency patterns

| Pattern | Problem | Implementation | Project |
|---|---|---|---|
| **Transactional outbox** | DB write + publish must be atomic | Outbox table + relay (Function/hosted service); MassTransit/NServiceBus/Wolverine outbox | Needed: handler saves then publishes |
| **Inbox** | Exactly-once effect on the consumer | Processed-messages table in the consumer DB | – |
| **Saga (orchestration / choreography)** | Distributed transaction across services | Durable Functions orchestrator / Logic App; or events + compensations | Employee onboarding example (ch. 8) |
| **Retry with backoff** | Transient faults | Polly / resilience handler / SDK retry options | – |
| **Circuit breaker** | Failing dependency | Polly, APIM backend circuit breaker | – |
| **Bulkhead** | Isolate failures | Separate pools/queues/plans per workload | – |
| **Compensating transaction** | Undo completed steps | Saga compensation activities | – |
| **Queue-based load levelling** | Spiky load overwhelms backend | Queue between API and worker | API → queue → consumer |

## API patterns

| Pattern | Purpose | Azure |
|---|---|---|
| **API Gateway** | Single entry point, cross-cutting concerns | APIM |
| **Backend for Frontend (BFF)** | API tailored per client (web vs. mobile) | Separate APIM APIs / small ASP.NET Core BFFs |
| **Gateway aggregation** | Combine several backend calls into one | APIM `send-request` + `set-body`, or a BFF |
| **Gateway offloading** | Move SSL, auth, throttling to the gateway | APIM policies |
| **Façade / Anti-corruption layer** | Shield a clean model from legacy APIs | APIM transforms; ACL service with translators |
| **Strangler fig** | Incremental legacy replacement | APIM/YARP routes migrated paths to new services |
| **Async request–reply (202 + status)** | Long-running operations over HTTP | Durable Functions HTTP API, or 202 + `Location` + polling |
| **Webhooks** | Push notifications to partners | Event Grid webhooks with retries |
| **Rate limiting / throttling** | Protect resources, fair use | APIM `rate-limit-by-key`, ASP.NET Core rate limiter, Redis limiter (project) |
| **Cache-aside** | Fast reads | Azure Cache for Redis, APIM cache | `CachingBehavior` |
| **Health endpoint monitoring** | Know if a service is healthy | `/health`, App Insights availability tests | – |

### Async request–reply sketch

```csharp
// POST /api/imports  → 202 Accepted + Location: /api/imports/{id}
app.MapPost("/api/imports", async (ImportRequest req, IIntegrationEventPublisher bus) =>
{
    var id = Guid.NewGuid();
    await bus.PublishAsync(new StartImport(id, req.BlobUri), "StartImport");
    return Results.Accepted($"/api/imports/{id}", new { id, status = "Queued" });
});
// GET /api/imports/{id} → 200 { status: "Running" | "Completed" | "Failed", resultUri }
```

## Choreography vs. orchestration

| | Choreography (events) | Orchestration (central coordinator) |
|---|---|---|
| Control | Each service reacts to events | One orchestrator calls services in sequence |
| Coupling | Loose; easy to add consumers | Orchestrator knows all participants |
| Visibility | Harder to see the end-to-end flow | Clear, one place to monitor |
| Failure handling | Distributed compensations | Centralised compensation logic |
| Azure | Service Bus topics / Event Grid | Durable Functions, Logic Apps |
| Use | Simple reactions (send email on UserCreated) | Multi-step business processes (onboarding, order fulfilment) |

## How to talk about patterns in an interview

Don't list patterns. Pick the **problem**, name the **pattern**, show the **implementation** and the **trade-off**:

> "Our create-user handler saved to SQL and then published to the broker. If the broker was down we had a user with no downstream event, the dual-write problem. I introduced a transactional outbox: the event row is committed with the user in one transaction, and a background relay publishes to Service Bus with duplicate detection on. Consumers are idempotent by MessageId. The cost is a small publish delay and an extra table to monitor, which was acceptable for HR onboarding."
