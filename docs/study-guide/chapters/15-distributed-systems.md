# Distributed Systems Foundations

## What makes a system "distributed"?

<div class="def" markdown="1">
A **distributed system** is a set of independent processes, running on different machines, that communicate over a network and appear to users as one system. Even this sample is distributed: **Users.API**, **Users.Consumer**, **SQL Server**, **Redis** and **RabbitMQ** are five processes talking over TCP.
</div>

## The 8 fallacies of distributed computing

Peter Deutsch / James Gosling – assumptions that are *false* and cause bugs:

1. The network is reliable.
2. Latency is zero.
3. Bandwidth is infinite.
4. The network is secure.
5. Topology doesn't change.
6. There is one administrator.
7. Transport cost is zero.
8. The network is homogeneous.

Every call to Redis or RabbitMQ in the project can time out, fail, or succeed without you knowing (the reply is lost).

## CAP theorem

{{fig:cap|Figure 15.1 – In the presence of a network Partition, a system must choose Consistency or Availability.}}

- **C**onsistency – every read sees the most recent write (linearisability).
- **A**vailability – every request to a non-failing node gets a response.
- **P**artition tolerance – the system continues despite lost messages between nodes.

Partitions *will* happen, so the real choice is **CP** (refuse requests to stay consistent) vs. **AP** (answer with possibly stale data). **PACELC** extends it: *if Partition → A or C; Else → Latency or Consistency*.

## Consistency models

| Model | Guarantee | Example |
|---|---|---|
| Strong (linearisable) | Reads always see the latest write | Single SQL Server primary |
| Read-your-writes | A client sees its own writes | Return created user from the command |
| Monotonic reads | Never see older data after newer | Sticky sessions |
| Eventual | Replicas converge if no new writes | Redis cache after TTL, read models updated from events |

The Users API is **eventually consistent** for `GET /api/users`: if invalidation failed, the list could be stale for up to 5 minutes (TTL).

## Communication styles

| | Synchronous (HTTP/gRPC) | Asynchronous (messaging) |
|---|---|---|
| Coupling | Temporal coupling – both must be up | Decoupled in time |
| Latency | Caller waits | Caller continues |
| Failure | Cascades | Buffered in broker |
| Use for | Queries, need immediate answer | Commands/events, side effects |

## Reliability patterns

| Pattern | Problem solved | .NET tooling |
|---|---|---|
| **Timeout** | Hanging calls exhaust threads | `HttpClient.Timeout`, `CancellationToken` |
| **Retry with exponential backoff + jitter** | Transient faults | Polly / `Microsoft.Extensions.Http.Resilience` |
| **Circuit breaker** | Stop hammering a failing dependency | Polly `CircuitBreaker` |
| **Bulkhead** | Isolate resources so one failure doesn't sink all | Polly concurrency limiter |
| **Fallback** | Degrade gracefully | Serve cached data |
| **Idempotency** | Retries/duplicates must not double-apply | Idempotency keys, dedupe table, upserts |
| **Transactional Outbox** | Atomic DB write + message publish | MassTransit/NServiceBus outbox, custom table |
| **Inbox** | Exactly-once processing on the consumer side | Processed-message table |
| **Saga** | Long-running multi-service transaction with compensations | MassTransit state machines |
| **Dead-letter queue** | Poison messages | RabbitMQ DLX |
| **Health checks** | Know when a dependency is down | `AddHealthChecks().AddRedis().AddRabbitMQ().AddSqlServer()` |

```csharp
// resilience pipeline for an outgoing HTTP client (.NET 8+)
builder.Services.AddHttpClient("orders").AddStandardResilienceHandler();  // retry, timeout, circuit breaker

// health checks (AspNetCore.HealthChecks.* packages)
builder.Services.AddHealthChecks()
    .AddSqlServer(cfg.GetConnectionString("DefaultConnection")!)
    .AddRedis("localhost:6379")
    .AddRabbitMQ();
app.MapHealthChecks("/health");
```

## Transactional Outbox

{{fig:outbox|Figure 15.2 – Business data and the outgoing message are saved in ONE local transaction; a relay publishes later.}}

```csharp
public class OutboxMessage
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string Type { get; set; } = default!;
    public string Payload { get; set; } = default!;
    public DateTime OccurredOnUtc { get; set; } = DateTime.UtcNow;
    public DateTime? ProcessedOnUtc { get; set; }
}

// in CreateUserCommandHandler – one SaveChanges = one transaction
_context.Users.Add(user);
await _context.SaveChangesAsync(ct);          // need Id first (identity) – or use Guid ids / a transaction
_context.OutboxMessages.Add(new OutboxMessage
{
    Type = nameof(UserCreatedMessage),
    Payload = JsonSerializer.Serialize(new UserCreatedMessage { UserId = user.Id, /* … */ })
});
await _context.SaveChangesAsync(ct);          // wrap both in BeginTransactionAsync for atomicity

// background relay
while (!stoppingToken.IsCancellationRequested)
{
    var batch = await db.OutboxMessages.Where(m => m.ProcessedOnUtc == null)
                        .OrderBy(m => m.OccurredOnUtc).Take(50).ToListAsync(stoppingToken);
    foreach (var m in batch)
    {
        publisher.Publish(m.Type, m.Payload);   // at-least-once
        m.ProcessedOnUtc = DateTime.UtcNow;
    }
    await db.SaveChangesAsync(stoppingToken);
    await Task.Delay(1000, stoppingToken);
}
```

## Idempotency

An operation is **idempotent** if performing it many times has the same effect as once. Because brokers deliver *at least once*, consumers must be idempotent:

- Store processed `MessageId`s (unique index) and skip duplicates.
- Use natural upserts (`MERGE`, "insert if not exists").
- For HTTP POST, accept an `Idempotency-Key` header and cache the first response.

## Observability

- **Logs** – structured (Serilog), with correlation ids across services.
- **Metrics** – request rate, errors, duration (RED), queue depth, cache hit ratio.
- **Traces** – OpenTelemetry spans across HTTP → MediatR → SQL → RabbitMQ → consumer.

```csharp
builder.Services.AddOpenTelemetry()
    .WithTracing(t => t.AddAspNetCoreInstrumentation().AddHttpClientInstrumentation()
                       .AddSqlClientInstrumentation().AddOtlpExporter())
    .WithMetrics(m => m.AddAspNetCoreInstrumentation().AddRuntimeInstrumentation());
```

## Other foundations worth knowing

- **Scaling**: vertical (bigger machine) vs. horizontal (more instances). Horizontal needs stateless services (state in DB/Redis).
- **Load balancing**: round-robin, least connections, sticky sessions.
- **Replication & sharding**: copies for availability/reads; partitions for write scale.
- **Consensus**: Raft/Paxos (used by RabbitMQ quorum queues, etcd, Consul).
- **Clocks**: wall clocks drift – don't order distributed events by `DateTime.Now`; use sequence numbers/vector clocks.
- **Service discovery & API gateway**: YARP, Ocelot, Kubernetes services.
- **Twelve-Factor App**: config in environment, stateless processes, disposability, dev/prod parity.
