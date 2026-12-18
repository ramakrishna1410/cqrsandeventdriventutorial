# ASP.NET Core Web API – Hands-on Depth

## The hosting model and Program.cs

ASP.NET Core apps are built with `WebApplication.CreateBuilder`: configure **services** (DI container), build, then configure the **middleware pipeline** and **endpoints**. `Program.cs` in the project is the composition root:

{{file:Users.API/Program.cs#L51-140}}

## Middleware pipeline – order matters

{{fig:aspnet_pipeline|Figure 2.1 – Recommended middleware order; the request flows down, the response flows back up.}}

| Order | Middleware | Why here |
|---|---|---|
| 1 | `UseExceptionHandler` / `UseDeveloperExceptionPage` | Catches everything after it |
| 2 | `UseHsts`, `UseHttpsRedirection` | Transport security first |
| 3 | `UseRouting` (implicit in minimal hosting) | Selects the endpoint |
| 4 | `UseCors` | Must run before auth so preflight `OPTIONS` requests succeed |
| 5 | `UseAuthentication` | Builds `HttpContext.User` from the JWT |
| 6 | `UseAuthorization` | Evaluates `[Authorize]` / policies |
| 7 | `UseRateLimiter`, `UseOutputCache` | Need the user identity / endpoint metadata |
| 8 | `MapControllers` / `MapGet` | Execute the endpoint |

<div class="warn" markdown="1">
**Project note.** `UseSwagger` is registered *after* `UseAuthorization`. That works, but Swagger is conventionally registered early. More importantly, there is **no exception-handling middleware**, so a `ValidationException` from the MediatR pipeline returns 500. Add `AddProblemDetails()` + `AddExceptionHandler<T>()` + `app.UseExceptionHandler()` (chapter 6).
</div>

Custom middleware example (correlation id):

```csharp
public sealed class CorrelationIdMiddleware(RequestDelegate next)
{
    private const string Header = "x-correlation-id";
    public async Task InvokeAsync(HttpContext ctx, ILogger<CorrelationIdMiddleware> log)
    {
        var id = ctx.Request.Headers.TryGetValue(Header, out var v) && !string.IsNullOrEmpty(v)
                 ? v.ToString() : Guid.NewGuid().ToString("N");
        ctx.Response.Headers[Header] = id;
        using (log.BeginScope(new Dictionary<string, object> { ["CorrelationId"] = id }))
            await next(ctx);
    }
}
// app.UseMiddleware<CorrelationIdMiddleware>();
```

## Dependency injection

| Lifetime | Project example | Pitfall |
|---|---|---|
| Singleton | `RabbitMqPublisher`, `IDistributedCache` | Must be thread-safe; never capture scoped services |
| Scoped | `AppDBContext`, `IRateLimitService`, handlers | One per HTTP request |
| Transient | Pipeline behaviors | Many allocations if heavy |

Other DI features worth mentioning: keyed services (`AddKeyedSingleton<IPublisher, ServiceBusPublisher>("sb")`, .NET 8+), the options pattern (`IOptions<T>`, `IOptionsSnapshot<T>`, `IOptionsMonitor<T>` with `ValidateOnStart()`), and `IHttpClientFactory` for outgoing calls.

```csharp
public sealed class RedisOptions { public required string Configuration { get; init; } public string InstanceName { get; init; } = "UsersApi:"; }

builder.Services.AddOptions<RedisOptions>()
    .Bind(builder.Configuration.GetSection("Redis"))
    .ValidateDataAnnotations()
    .ValidateOnStart();          // fail fast at startup, not on first request
```

## Controllers vs. minimal APIs

The project uses controllers:

{{file:Users.API/Controllers/UsersController.cs#L13-93}}

The same endpoints as minimal APIs with route groups:

```csharp
var users = app.MapGroup("/api/users").WithTags("Users").RequireAuthorization();

users.MapGet("/", async (ISender s) => TypedResults.Ok(await s.Send(new GetUsersQuery())));
users.MapGet("/{id:int}", async Task<Results<Ok<User>, NotFound>> (int id, ISender s) =>
    await s.Send(new GetUserByIdQuery { Id = id }) is { } u ? TypedResults.Ok(u) : TypedResults.NotFound())
    .WithName("GetUserById");
users.MapPost("/", async (CreateUserCommand cmd, ISender s) =>
{
    var u = await s.Send(cmd);
    return TypedResults.CreatedAtRoute(u, "GetUserById", new { id = u.Id });
});
users.MapPut("/{id:int}", async (int id, UpdateUserCommand cmd, ISender s) =>
{
    cmd.Id = id;
    return TypedResults.Ok(await s.Send(cmd));
});
users.MapDelete("/{id:int}", async Task<Results<NoContent, NotFound>> (int id, ISender s) =>
    await s.Send(new DeleteUserCommand { Id = id }) ? TypedResults.NoContent() : TypedResults.NotFound());
```

| Controllers | Minimal APIs |
|---|---|
| Familiar MVC model, filters, conventions | Less ceremony, faster startup, AOT-friendly |
| Good for large, attribute-heavy APIs | Route groups, endpoint filters, `TypedResults` give OpenAPI metadata |
| `[ApiController]`: automatic 400 on model errors, binding inference | Validation must be added (filters or MediatR behavior) |

## Model binding, validation and filters

- `[ApiController]` infers `[FromBody]` for complex types, `[FromRoute]`/`[FromQuery]` for simple ones, and returns a `ValidationProblemDetails` 400 automatically when the model state is invalid.
- Filters run inside MVC: authorization → resource → action → exception → result. Use them for MVC-specific concerns. Use MediatR behaviors for concerns that apply to every use case regardless of transport (HTTP, Function, consumer).

## Async, performance and resilience basics

- Everything is `async` down to EF Core (`ToListAsync`, `SaveChangesAsync`). Never block with `.Result` / `.Wait()` (thread-pool starvation).
- Pass `CancellationToken` through (the project's handlers do), so aborted requests stop DB work.
- Read paths: `AsNoTracking()`, projection to DTOs, paging, response compression, output caching (`AddOutputCache` / `[OutputCache]`).
- Outgoing calls: `IHttpClientFactory` + `AddStandardResilienceHandler()` (retry, timeout, circuit breaker).

```csharp
builder.Services.AddHttpClient<ICrmClient, CrmClient>(c => c.BaseAddress = new Uri(cfg["Crm:BaseUrl"]!))
    .AddStandardResilienceHandler();
```

## Configuration and environments

Configuration sources are layered and later sources override earlier ones: `appsettings.json` → `appsettings.{Environment}.json` → user-secrets (Development) → environment variables → command line → Azure App Configuration / Key Vault.

```csharp
builder.Configuration.AddAzureKeyVault(
    new Uri($"https://{builder.Configuration["KeyVaultName"]}.vault.azure.net/"),
    new DefaultAzureCredential());           // managed identity in Azure, your login locally
```

In Azure App Service, `Jwt__Key` (double underscore) as an app setting maps to `Jwt:Key`. Better still, use a Key Vault reference: `@Microsoft.KeyVault(SecretUri=https://kv-users.vault.azure.net/secrets/JwtKey/)`.

## Health checks

```csharp
builder.Services.AddHealthChecks()
    .AddDbContextCheck<AppDBContext>()
    .AddRedis(builder.Configuration["Redis:Configuration"]!)
    .AddAzureServiceBusQueue(cfg["ServiceBus:Fqdn"]!, "user-created", new DefaultAzureCredential());
app.MapHealthChecks("/health/live", new() { Predicate = _ => false });   // process is up
app.MapHealthChecks("/health/ready");                                     // dependencies reachable
```

App Service **Health check**, APIM backends and Kubernetes probes all use these endpoints.
