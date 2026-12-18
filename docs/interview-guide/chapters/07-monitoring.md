# Monitoring, Observability and Troubleshooting

## Monitoring vs. observability

<div class="def" markdown="1">
**Monitoring** tells you *that* something is wrong (dashboards, alerts on known metrics). **Observability** lets you ask *why*, including questions you didn't anticipate, from the telemetry the system emits: **logs**, **metrics** and **distributed traces** (the three pillars), all correlated by a trace id.
</div>

{{fig:observability|Figure 7.1 – Telemetry from APIM, the API and the Function flows into one Log Analytics workspace, correlated by the W3C traceparent header.}}

## What the project already emits

| Source | Signal |
|---|---|
| `LoggingBehavior` | "Handling X with request {@Request}" / "Handled X" – structured logs |
| `PerformanceBehavior` | "X took N ms" – a latency signal per use case |
| `ExceptionBehavior` | Error logs with exception + request name |
| `CachingBehavior` | Cache hit/miss logs – the hit ratio |
| `Worker` | Message received logs per field |

{{file:Users.API/Behaviors/PerformanceBehavior.cs#L10-40}}

## Application Insights / Azure Monitor OpenTelemetry

```csharp
// Users.API – Azure.Monitor.OpenTelemetry.AspNetCore
builder.Services.AddOpenTelemetry()
    .UseAzureMonitor(o => o.ConnectionString = builder.Configuration["APPLICATIONINSIGHTS_CONNECTION_STRING"])
    .WithTracing(t => t.AddSource("Azure.Messaging.ServiceBus")      // SB spans
                       .AddSource("Users.API"))                       // custom ActivitySource
    .WithMetrics(m => m.AddMeter("Users.API"));

// custom span + metric in a behavior or handler
private static readonly ActivitySource Source = new("Users.API");
private static readonly Meter Meter = new("Users.API");
private static readonly Counter<long> UsersCreated = Meter.CreateCounter<long>("users.created");

using var activity = Source.StartActivity("CreateUser");
activity?.SetTag("user.email.domain", command.Email.Split('@')[1]);
UsersCreated.Add(1);
```

Automatically collected: requests, dependencies (SQL, HTTP, Redis, Service Bus), exceptions, performance counters, the live metrics stream, and the **Application Map** (topology with failure rates and latency).

**Correlation across async hops**: the W3C `traceparent` header flows over HTTP automatically, and the Service Bus SDK stores it in the message's `Diagnostic-Id` application property, so a trace links *APIM → Users.API → Service Bus → Function* end to end.

## Essential KQL queries

```kusto
// 1. Failed requests by operation, last 24h
requests
| where timestamp > ago(24h) and success == false
| summarize failures = count() by operation_Name, resultCode
| order by failures desc

// 2. Latency percentiles per endpoint
requests
| where timestamp > ago(1h)
| summarize p50 = percentile(duration, 50), p95 = percentile(duration, 95), p99 = percentile(duration, 99)
          by operation_Name

// 3. Slow dependencies (SQL / Redis / Service Bus)
dependencies
| where timestamp > ago(1h)
| summarize avg(duration), count(), failed = countif(success == false) by type, target
| order by avg_duration desc

// 4. Full end-to-end story for one request
union requests, dependencies, traces, exceptions
| where operation_Id == "4bf92f3577b34da6a3ce929d0e0e4736"
| order by timestamp asc

// 5. MediatR handler timings from PerformanceBehavior logs
traces
| where message has "took" and message has "ms"
| parse message with request " took " elapsed:long " ms"
| summarize p95 = percentile(elapsed, 95) by request

// 6. APIM gateway logs (resource-specific table)
ApiManagementGatewayLogs
| where TimeGenerated > ago(1h) and ResponseCode >= 500
| summarize count() by ApiId, OperationId, BackendResponseCode, LastErrorReason
```

## Alerts and SLOs

| Alert | Condition | Why |
|---|---|---|
| Availability | Standard availability test on `/health/ready` fails from 2+ regions | Outage detection |
| Error rate | `requests` failure rate > 2% for 5 min | Regression / dependency failure |
| Latency | p95 > 800 ms for 10 min | Performance SLO |
| DLQ depth | Service Bus `DeadletteredMessages` > 0 | Poison messages need action |
| Queue backlog | `ActiveMessages` growing for 15 min | Consumers down/slow |
| APIM | `Capacity` > 80% / 5xx from backend | Scale or fix backend |
| Redis | Server load > 80%, evictions > 0 | Cache sizing |

Define **SLIs/SLOs** (e.g. 99.9% of `GET /users` succeed within 500 ms monthly), with an error budget and action groups routing to Teams/e-mail/PagerDuty.

## Troubleshooting playbook (structured answer)

When asked *"Production API is slow / failing – what do you do?"*:

1. **Scope & impact** – which APIs, consumers, regions? Since when? Correlate with deployments (release annotations), config changes, traffic spikes.
2. **Golden signals** – latency, traffic, errors, saturation (CPU, memory, thread pool, SNAT ports, DTUs/vCores).
3. **Follow the trace** – pick a failing `operation_Id`, then the end-to-end transaction view: which hop fails or is slow (APIM, API, SQL, Redis, Service Bus)?
4. **Check dependencies** – SQL query store (blocking, missing indexes), Redis latency/evictions, Service Bus throttling (`ServerBusy`), external API status.
5. **Mitigate first** – roll back (slot swap), scale out, enable APIM caching / circuit breaker, disable a feature flag.
6. **Root cause & prevention** – blameless post-mortem, add alerts/tests, update the runbook.

Common culprits in .NET APIs: sync-over-async thread-pool starvation, `HttpClient` socket exhaustion (use `IHttpClientFactory`), N+1 EF queries, missing indexes, large payloads, cold starts (Functions Consumption), SNAT exhaustion on App Service (reuse connections), and Redis timeouts caused by large values.

### Project-specific examples

| Symptom | Diagnosis in this codebase |
|---|---|
| POST /api/users returns 500 but the row exists | RabbitMQ/Service Bus publish failed *after* `SaveChangesAsync` – the dual-write problem → Outbox |
| GET /api/users returns 429 for everyone | Rate limiter key is the constant `"LocalUser"`, so all clients share one bucket |
| Validation errors show as 500 | No exception-to-HTTP mapping |
| Stale list after update | A write path that skips invalidation, or an instance still using `IMemoryCache`; inspect `HGETALL UsersApiusers_all` and its `TTL` in Redis |
| Consumer stops after RabbitMQ restart | Connection not recovered; enable `AutomaticRecoveryEnabled` or use the Service Bus processor, which reconnects automatically |
