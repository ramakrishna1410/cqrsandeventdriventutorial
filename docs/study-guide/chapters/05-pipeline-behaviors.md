# Pipeline Behaviors

## Concept

<div class="def" markdown="1">
A **pipeline behavior** (`IPipelineBehavior<TRequest, TResponse>`) is code that wraps every request handled by MediatR – like ASP.NET Core middleware, but for commands and queries. Each behavior can run logic **before** the handler, **after** it, **instead of** it (short-circuit), or **around** it (try/catch, stopwatch).
</div>

```csharp
public delegate Task<TResponse> RequestHandlerDelegate<TResponse>(CancellationToken t = default);

public interface IPipelineBehavior<in TRequest, TResponse> where TRequest : notnull
{
    Task<TResponse> Handle(TRequest request,
                           RequestHandlerDelegate<TResponse> next,
                           CancellationToken cancellationToken);
}
```

The project has five behaviors, all **open generics** so they apply to every request:

| Behavior | Purpose | Before `next()` | After `next()` |
|---|---|---|---|
| `ExceptionBehavior` | Log any unhandled exception, rethrow | `try {` | `catch → LogError; throw;` |
| `LoggingBehavior` | Log request name + payload | "Handling X" | "Handled X" |
| `ValidatorBehavior` | Run FluentValidation validators | validate; throw on failure | – |
| `CachingBehavior` | Cache-aside for `ICacheable` queries | try Redis → return on hit | store response in Redis |
| `PerformanceBehavior` | Measure handler time | start stopwatch | stop & log ms |

## Logging behavior

{{file:Users.API/Behaviors/LoggingBehavior.cs}}

- `{@Request}` uses *structured logging* – the `@` asks the logger (e.g. Serilog) to serialise the object's properties rather than call `ToString()`.
- Be careful not to log secrets (passwords, tokens, card numbers). Mask sensitive properties or log only the request name for sensitive commands.

## Validation behavior

{{file:Users.API/Behaviors/ValidatorBehavior.cs}}

- DI injects **all** `IValidator<TRequest>` registered for this request type (possibly none – then the behavior just calls `next()`).
- Validators run in parallel with `Task.WhenAll`; all failures are aggregated.
- If anything fails, `FluentValidation.ValidationException` is thrown and **the handler never runs** – the database is never touched with invalid data.

<div class="warn" markdown="1">
**Returning 400 instead of 500.** Nothing in the project maps `ValidationException` to an HTTP status, so invalid input currently gives a **500**. Add a global exception handler:
</div>

```csharp
public sealed class ValidationExceptionHandler : IExceptionHandler
{
    public async ValueTask<bool> TryHandleAsync(HttpContext ctx, Exception ex, CancellationToken ct)
    {
        if (ex is not ValidationException ve) return false;
        ctx.Response.StatusCode = StatusCodes.Status400BadRequest;
        await ctx.Response.WriteAsJsonAsync(new ValidationProblemDetails(
            ve.Errors.GroupBy(e => e.PropertyName)
                     .ToDictionary(g => g.Key, g => g.Select(e => e.ErrorMessage).ToArray())), ct);
        return true;
    }
}
// Program.cs
builder.Services.AddExceptionHandler<ValidationExceptionHandler>();
builder.Services.AddProblemDetails();
app.UseExceptionHandler();
```

## Exception handling behavior

{{file:Users.API/Behaviors/ExceptionBehavior.cs}}

- Registered **first**, so it is the **outermost** layer and sees exceptions from every inner behavior and the handler (including validation exceptions).
- Uses `throw;` (not `throw ex;`) to preserve the original stack trace.
- Its job is *observability*; turning exceptions into HTTP responses is the job of ASP.NET Core's `IExceptionHandler` / middleware.

## Performance behavior

{{file:Users.API/Behaviors/PerformanceBehavior.cs}}

A common enhancement is to warn only for slow requests:

```csharp
if (stopwatch.ElapsedMilliseconds > 500)
    _logger.LogWarning("Long running request {Name} ({Ms} ms) {@Request}",
        typeof(TRequest).Name, stopwatch.ElapsedMilliseconds, request);
```

Because it is registered **last** (innermost), it measures **only the handler**, not validation or caching. On a cache hit `CachingBehavior` returns before `PerformanceBehavior` runs, so nothing is logged for cached responses. Move it to the top of the registration list if you want end-to-end timing.

## Caching behavior

{{file:Users.API/Behaviors/CachingBehavior.cs}}

- Only requests implementing `ICacheable` are cached – commands pass straight through.
- On **hit**: deserialise JSON from Redis and return without calling `next()` (**short-circuit**).
- On **miss**: call `next()`, serialise the response to JSON and store it with `AbsoluteExpirationRelativeToNow = ExpirationMinutes`.
- The commented-out version at the top of the file is the earlier `IMemoryCache` implementation (chapter 7).

## Registration and execution order

{{file:Users.API/Program.cs#L98-119}}

Microsoft DI returns `IEnumerable<IPipelineBehavior<,>>` in **registration order**, and MediatR nests them so that the first registered is the outermost.

{{fig:pipeline_onion|Figure 5.1 – The "onion": each behavior wraps everything registered after it.}}

Resulting log for `GET /api/users` on a cache miss:

```text
info: LoggingBehavior     Handling GetUsersQuery with request: {"CacheKey":"users_all","ExpirationMinutes":5}
info: CachingBehavior     Cache Miss: users_all
info: PerformanceBehavior GetUsersQuery took 37 ms
info: LoggingBehavior     Handled GetUsersQuery
```

…and on a cache hit:

```text
info: LoggingBehavior     Handling GetUsersQuery with request: {...}
info: CachingBehavior     Cache Hit: users_all
info: LoggingBehavior     Handled GetUsersQuery
```

### Recommended order (and why)

| # | Behavior | Reason |
|---|---|---|
| 1 | Exception / unhandled-exception logging | Must observe everything |
| 2 | Logging / correlation | Logs even rejected requests |
| 3 | Performance (end-to-end) – optional here | Measures the full cost |
| 4 | Authorization | Reject before doing work |
| 5 | Validation | Reject invalid input before caching or DB |
| 6 | Caching | Only cache valid, authorised requests |
| 7 | Transaction / Unit of Work | Wrap only the handler |

## `next()` – detailed explanation

`next` is a `RequestHandlerDelegate<TResponse>` – a function that, when called, **runs the rest of the pipeline** (all inner behaviors and finally the handler) and returns its `Task<TResponse>`.

How MediatR builds it (simplified from `RequestHandlerWrapperImpl`):

```csharp
RequestHandlerDelegate<TResponse> handlerDelegate =
    (t) => handler.Handle(request, t == default ? cancellationToken : t);

// behaviors are reversed so the first registered ends up outermost
foreach (var behavior in behaviors.Reverse())
{
    var nextDelegate = handlerDelegate;                     // capture the current chain
    handlerDelegate = (t) => behavior.Handle(request, nextDelegate,
                                             t == default ? cancellationToken : t);
}
return handlerDelegate(cancellationToken);                  // start the outermost
```

{{fig:next_sequence|Figure 5.2 – Calls go inward through next(); results come back outward in reverse order.}}

Key rules about `next()`:

1. **Code before `await next()`** runs on the way *in*; **code after** runs on the way *out*, in reverse order.
2. **Not calling `next()`** short-circuits: inner behaviors and the handler never run (cache hit, failed authorization).
3. **Calling `next()` twice** executes the handler twice (useful only for retry policies, dangerous for commands).
4. **Always `await` it** and return its result; forgetting `await` loses exceptions and ordering.
5. **Exceptions** thrown inside propagate *outward* through every behavior's `await next()` – which is why `try/catch` around `next()` in the outermost behavior catches everything.
6. The response object returned by `next()` can be **inspected or replaced** before returning it (e.g. wrapping in a `Result<T>`).
7. Since MediatR 12, `next` accepts an optional `CancellationToken`, so a behavior can pass a linked/timeout token: `await next(cts.Token)`.

### Example: retry and timeout behaviors

```csharp
public class TimeoutBehavior<TReq, TRes> : IPipelineBehavior<TReq, TRes> where TReq : notnull
{
    public async Task<TRes> Handle(TReq request, RequestHandlerDelegate<TRes> next, CancellationToken ct)
    {
        using var cts = CancellationTokenSource.CreateLinkedTokenSource(ct);
        cts.CancelAfter(TimeSpan.FromSeconds(10));
        return await next(cts.Token);                 // inner pipeline sees the timeout token
    }
}

public class RetryQueryBehavior<TReq, TRes> : IPipelineBehavior<TReq, TRes> where TReq : notnull
{
    public async Task<TRes> Handle(TReq request, RequestHandlerDelegate<TRes> next, CancellationToken ct)
    {
        for (var attempt = 1; ; attempt++)
        {
            try { return await next(); }              // calling next() again = run the handler again
            catch (SqlException) when (attempt < 3 && request is not ICommandMarker)
            { await Task.Delay(200 * attempt, ct); }
        }
    }
}
```

### Behaviors for a subset of requests

- **Marker interface check** inside the behavior (as `CachingBehavior` does with `ICacheable`).
- **Generic constraint**: `class AuditBehavior<TReq,TRes> : IPipelineBehavior<TReq,TRes> where TReq : IAuditable` – .NET DI skips open generics whose constraints don't match (supported since .NET 5+ with `AddTransient(typeof(...))`).
- **Closed registration** for one request: `AddTransient<IPipelineBehavior<CreateUserCommand, User>, CreateUserAuditBehavior>()`.

### Pre/post processors

MediatR also has simpler hooks that run inside a built-in behavior: `IRequestPreProcessor<TRequest>` (before the handler) and `IRequestPostProcessor<TRequest,TResponse>` (after). They can't short-circuit or catch exceptions – use a full behavior for that.
