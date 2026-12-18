# API Error Handling and Resilience

## Layers of error handling

| Layer | Responsibility | In the project |
|---|---|---|
| Validation | Reject bad input early with clear messages | `ValidatorBehavior` + FluentValidation |
| Application pipeline | Log/observe all failures with context | `ExceptionBehavior` (log + rethrow) |
| HTTP boundary | Translate exceptions → status codes + ProblemDetails | **missing**, so everything becomes 500 |
| Gateway (APIM) | Uniform errors, hide backend details, retries, circuit breaker | to add |
| Outbound calls | Timeouts, retries, circuit breakers | to add (Polly / resilience handler) |
| Messaging | Retries, dead-letter, idempotency | Manual ACK in `Worker` (no NACK / DLQ yet) |

The project's exception behavior:

{{file:Users.API/Behaviors/ExceptionBehavior.cs}}

## Mapping exceptions to HTTP – `IExceptionHandler` (.NET 8+)

```csharp
public sealed class NotFoundException(string message) : Exception(message);
public sealed class ConflictException(string message) : Exception(message);

public sealed class GlobalExceptionHandler(ILogger<GlobalExceptionHandler> log, IProblemDetailsService pds)
    : IExceptionHandler
{
    public async ValueTask<bool> TryHandleAsync(HttpContext ctx, Exception ex, CancellationToken ct)
    {
        var (status, title) = ex switch
        {
            ValidationException  => (400, "Validation failed"),
            NotFoundException    => (404, "Resource not found"),
            ConflictException    => (409, "Conflict"),
            UnauthorizedAccessException => (403, "Forbidden"),
            OperationCanceledException  => (499, "Client closed request"),
            _                    => (500, "An unexpected error occurred")
        };
        if (status >= 500) log.LogError(ex, "Unhandled exception");   // 4xx are client issues: log at Information/Warning

        ctx.Response.StatusCode = status;
        var problem = new ProblemDetails { Status = status, Title = title, Instance = ctx.Request.Path };
        if (ex is ValidationException ve)
            problem.Extensions["errors"] = ve.Errors.GroupBy(e => e.PropertyName)
                .ToDictionary(g => g.Key, g => g.Select(e => e.ErrorMessage).ToArray());
        if (status < 500) problem.Detail = ex.Message;                 // never leak stack traces / internals for 500

        return await pds.TryWriteAsync(new() { HttpContext = ctx, ProblemDetails = problem, Exception = ex });
    }
}

// Program.cs
builder.Services.AddProblemDetails(o => o.CustomizeProblemDetails = c =>
    c.ProblemDetails.Extensions["traceId"] = Activity.Current?.Id ?? c.HttpContext.TraceIdentifier);
builder.Services.AddExceptionHandler<GlobalExceptionHandler>();
app.UseExceptionHandler();
app.UseStatusCodePages();
```

Then fix `UpdateUserCommandHandler` to `throw new NotFoundException(...)` (currently a plain `Exception`, so it returns 500 instead of 404).

## Result pattern (alternative to exceptions for expected failures)

```csharp
public readonly record struct Result<T>(T? Value, Error? Error)
{
    public bool IsSuccess => Error is null;
    public static Result<T> Ok(T v) => new(v, null);
    public static Result<T> Fail(Error e) => new(default, e);
}
public sealed record Error(string Code, string Message, int Status);

// handler returns Result<User>; controller maps
return result.IsSuccess ? Ok(result.Value) : Problem(statusCode: result.Error!.Status, title: result.Error.Message);
```

Exceptions are for the *unexpected*. A result type makes expected outcomes (not found, duplicate) explicit and avoids exception cost on hot paths. Many teams use both.

## Transient-fault handling

Transient faults: network blips, `429`, `503`, SQL deadlocks, Service Bus throttling. Strategy: **timeout → retry with exponential backoff + jitter → circuit breaker → fallback**.

```csharp
// outgoing HTTP (Microsoft.Extensions.Http.Resilience)
builder.Services.AddHttpClient<ICrmClient, CrmClient>()
    .AddResilienceHandler("crm", b =>
    {
        b.AddTimeout(TimeSpan.FromSeconds(10));
        b.AddRetry(new HttpRetryStrategyOptions
        {
            MaxRetryAttempts = 3, BackoffType = DelayBackoffType.Exponential, UseJitter = true
        });
        b.AddCircuitBreaker(new HttpCircuitBreakerStrategyOptions
        {
            FailureRatio = 0.5, MinimumThroughput = 10, BreakDuration = TimeSpan.FromSeconds(30)
        });
    });

// EF Core / Azure SQL
options.UseSqlServer(cs, sql => sql.EnableRetryOnFailure(5, TimeSpan.FromSeconds(10), null));
```

Rules: retry only **idempotent** operations (or make them idempotent); respect `Retry-After`; cap total time; don't stack retries at every layer (APIM + API + SDK = retry storm).

## Error handling in messaging (Service Bus)

| Situation | Action |
|---|---|
| Transient error | Let the message lock expire or `AbandonMessageAsync` → redelivered; `DeliveryCount` increases |
| Poison message (bad schema) | `DeadLetterMessageAsync(reason, description)` |
| Too many attempts | Automatic DLQ after `MaxDeliveryCount` (default 10) |
| Message expired | DLQ if `DeadLetteringOnMessageExpiration = true` |
| Duplicate | Idempotent handler or duplicate detection on the queue (`MessageId` window) |

Operate the DLQ: alert on DLQ count > 0, build a replay tool (Service Bus Explorer in the portal, a Function, or a Logic App) and record the root cause.

## APIM error handling

```xml
<on-error>
    <base />
    <set-header name="x-correlation-id" exists-action="override">
        <value>@(context.RequestId.ToString())</value>
    </set-header>
    <return-response>
        <set-status code="@(context.Response.StatusCode)" reason="@(context.Response.StatusReason)" />
        <set-header name="Content-Type" exists-action="override"><value>application/problem+json</value></set-header>
        <set-body>@{
            return new JObject(
                new JProperty("type", "https://api.contoso.com/errors/gateway"),
                new JProperty("title", context.LastError.Message),
                new JProperty("status", context.Response.StatusCode),
                new JProperty("traceId", context.RequestId.ToString())).ToString();
        }</set-body>
    </return-response>
</on-error>
```

`context.LastError.Source` / `.Reason` tell you whether the failure was in `validate-jwt`, `rate-limit`, or the backend, which is very useful when troubleshooting.

## Interview soundbite

> "Expected failures are part of the contract: validation, not-found and conflict return consistent RFC 9457 ProblemDetails with a traceId. Unexpected ones are logged once, at the boundary, with full context, and the client gets a generic 500 with the same traceId. Outbound calls have timeouts, jittered retries and circuit breakers. Messaging has retries, dead-lettering and idempotent consumers, and we alert on DLQ depth."
