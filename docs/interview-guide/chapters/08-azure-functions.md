# Azure Functions

## What and why

<div class="def" markdown="1">
**Azure Functions** is an event-driven, serverless compute service. You write small units of code (functions) that run when a **trigger** fires: an HTTP request, a queue/topic message, a timer, a blob, an Event Grid event, Cosmos DB changes and so on. **Bindings** connect to inputs and outputs declaratively. The platform handles scaling, including scale to zero on some plans.
</div>

{{fig:functions_model|Figure 8.1 – Triggers start a function; output bindings and SDK clients write results; telemetry flows to Application Insights.}}

In an integration landscape Functions are the "glue": transform and route messages, react to events, run scheduled syncs, expose lightweight APIs behind APIM, and orchestrate workflows with **Durable Functions**.

## Hosting plans

| Plan | Scale | Cold start | VNet | Max duration | Use when |
|---|---|---|---|---|---|
| **Flex Consumption** (recommended serverless) | Per-function, fast, to zero; optional always-ready instances | Reduced | ✔ | Configurable (long) | Most new event-driven workloads |
| Consumption (legacy Y1) | Event-driven, to zero | Yes | ✘ | 5 min default, 10 max | Low-volume, simple |
| **Premium (EP)** | Pre-warmed instances, elastic | None | ✔ | Unbounded | Low latency, VNet, heavy integration |
| Dedicated (App Service plan) | Manual/autoscale | None | ✔ | Unbounded | Existing spare App Service capacity |
| Container Apps | KEDA-based | Depends | ✔ | – | Containers with other microservices |

## Isolated worker model (.NET 8/9/10)

The **in-process model reached end of support on 10 November 2026**, so all new and migrated work uses the **isolated worker** model: your code runs in its own process, with full control of dependencies, middleware and DI.

```csharp
// Program.cs – Users.Functions
var builder = FunctionsApplication.CreateBuilder(args);
builder.ConfigureFunctionsWebApplication();                 // ASP.NET Core integration for HTTP triggers
builder.Services
    .AddApplicationInsightsTelemetryWorkerService()
    .ConfigureFunctionsApplicationInsights()
    .AddDbContext<AppDBContext>(o => o.UseSqlServer(builder.Configuration["SqlConnection"]))
    .AddMediatR(c => c.RegisterServicesFromAssemblyContaining<CreateUserCommand>());  // reuse handlers!
builder.Build().Run();
```

Because the project's business logic lives in MediatR handlers, **the same `CreateUserCommand` can be sent from a controller, a Function, or a message consumer**. That reuse is the payoff of CQRS + MediatR.

## HTTP-triggered CRUD

```csharp
public sealed class UsersHttp(ISender sender)
{
    [Function("GetUsers")]
    public async Task<IActionResult> GetUsers(
        [HttpTrigger(AuthorizationLevel.Function, "get", Route = "users")] HttpRequest req)
        => new OkObjectResult(await sender.Send(new GetUsersQuery()));

    [Function("GetUserById")]
    public async Task<IActionResult> GetById(
        [HttpTrigger(AuthorizationLevel.Function, "get", Route = "users/{id:int}")] HttpRequest req, int id)
        => await sender.Send(new GetUserByIdQuery { Id = id }) is { } u ? new OkObjectResult(u) : new NotFoundResult();

    [Function("CreateUser")]
    public async Task<IActionResult> Create(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "users")] HttpRequest req)
    {
        var cmd = await req.ReadFromJsonAsync<CreateUserCommand>();
        var user = await sender.Send(cmd!);
        return new CreatedResult($"/api/users/{user.Id}", user);
    }
}
```

`AuthorizationLevel.Function` requires a function key (`x-functions-key`). Behind APIM, keep the key in an APIM **named value** (from Key Vault), or better use **Entra ID authentication (Easy Auth)** on the Function App and restrict inbound traffic to APIM with access restrictions or a private endpoint.

## Replacing Users.Consumer with a Service Bus-triggered Function

The current worker (RabbitMQ):

{{file:Users.Consumer/Worker.cs#L36-96}}

The Azure equivalent: no connection management, automatic scaling, built-in retries and dead-lettering.

```csharp
public sealed class UserCreatedConsumer(ILogger<UserCreatedConsumer> log, IEmailSender email)
{
    [Function(nameof(UserCreatedConsumer))]
    public async Task Run(
        [ServiceBusTrigger("user-events", "email", Connection = "ServiceBus")] ServiceBusReceivedMessage msg,
        ServiceBusMessageActions actions, CancellationToken ct)
    {
        var evt = msg.Body.ToObjectFromJson<UserCreatedMessage>();
        if (evt is null || string.IsNullOrWhiteSpace(evt.Email))
        {
            await actions.DeadLetterMessageAsync(msg, deadLetterReason: "InvalidPayload", cancellationToken: ct);
            return;
        }

        log.LogInformation("Welcome email for user {UserId}", evt.UserId);
        await email.SendWelcomeAsync(evt.Email, evt.Name, ct);
        await actions.CompleteMessageAsync(msg, ct);       // ACK (autoComplete disabled in host.json)
    }
}
```

```json
// host.json
{
  "version": "2.0",
  "extensions": {
    "serviceBus": {
      "autoCompleteMessages": false,
      "maxConcurrentCalls": 16,
      "prefetchCount": 0,
      "maxAutoLockRenewalDuration": "00:05:00"
    }
  },
  "logging": { "applicationInsights": { "samplingSettings": { "isEnabled": true } } }
}
```

```json
// local.settings.json – identity-based connection (no connection string / secret)
{
  "Values": {
    "FUNCTIONS_WORKER_RUNTIME": "dotnet-isolated",
    "ServiceBus__fullyQualifiedNamespace": "sb-users.servicebus.windows.net"
  }
}
```

Grant the Function App's managed identity **Azure Service Bus Data Receiver** on the namespace.

| RabbitMQ `Worker` (today) | Service Bus Function (target) |
|---|---|
| Manual `ConnectionFactory`, channel lifecycle | Trigger handles connection and reconnection |
| `BasicAck(deliveryTag)` | `CompleteMessageAsync` (or autoComplete) |
| No NACK / DLQ | `AbandonMessageAsync`, `DeadLetterMessageAsync`, automatic DLQ after MaxDeliveryCount |
| One process; scale by running copies | Scales out on queue length automatically |
| Host/patch the worker yourself | Managed platform |

## Other triggers you'll be asked about

```csharp
[Function("NightlyHrSync")]   // timer – CRON with seconds: sec min hour day month dow
public Task Sync([TimerTrigger("0 30 1 * * *")] TimerInfo t) => _sync.RunAsync();

[Function("OnBlobUploaded")]  // Event Grid-based blob trigger (recommended over polling)
public Task OnBlob([BlobTrigger("imports/{name}", Source = BlobTriggerSource.EventGrid, Connection = "Storage")] Stream file, string name)
    => _importer.ImportEmployeesCsvAsync(file, name);

[Function("OnUserEvent")]     // Event Grid trigger
public void OnEvent([EventGridTrigger] CloudEvent e) => _log.LogInformation("{Type} {Subject}", e.Type, e.Subject);

// output binding: write to a Service Bus queue by returning a value
[Function("Enqueue")]
[ServiceBusOutput("user-created", Connection = "ServiceBus")]
public UserCreatedMessage Enqueue([HttpTrigger(AuthorizationLevel.Function, "post")] HttpRequest req, [FromBody] UserCreatedMessage m) => m;
```

## Durable Functions

Stateful orchestrations written as code. The state is checkpointed via event sourcing in storage, which makes it a good fit for multi-step integrations, sagas, fan-out/fan-in, human approval and long waits.

```csharp
[Function(nameof(OnboardEmployeeOrchestrator))]
public static async Task<string> OnboardEmployeeOrchestrator([OrchestrationTrigger] TaskOrchestrationContext ctx)
{
    var emp = ctx.GetInput<UserCreatedMessage>()!;
    var retry = TaskOptions.FromRetryPolicy(new RetryPolicy(3, TimeSpan.FromSeconds(10)));

    await ctx.CallActivityAsync("CreateAdAccount", emp, retry);
    var tasks = new[]                                           // fan-out / fan-in
    {
        ctx.CallActivityAsync("AssignLaptop", emp, retry),
        ctx.CallActivityAsync("CreatePayrollRecord", emp, retry),
    };
    await Task.WhenAll(tasks);

    var approved = await ctx.WaitForExternalEvent<bool>("ManagerApproval", TimeSpan.FromDays(3));
    if (!approved) { await ctx.CallActivityAsync("RollbackOnboarding", emp); return "Rejected"; }  // compensation
    return "Completed";
}
```

Patterns: function chaining, fan-out/fan-in, async HTTP API (202 + status URL), monitor, human interaction, aggregator (durable entities).

## Functions vs. Logic Apps vs. WebJobs vs. App Service

| | Functions | Logic Apps | App Service API |
|---|---|---|---|
| Authoring | Code (C#) | Visual designer / JSON, 1000+ connectors | Code |
| Best for | Custom logic, transformations, high throughput | Orchestrating SaaS/enterprise connectors, B2B/EDI, low-code | Rich, long-running REST APIs |
| Statefulness | Durable Functions | Built-in (stateful workflows) | Your design |
| Pricing | Per execution / plan | Per action (Consumption) / plan (Standard) | Plan |

## Best practices checklist

- Stateless, idempotent functions; short and single-purpose.
- Reuse clients (`ServiceBusClient`, `HttpClient`) via DI singletons; never create them per invocation.
- Identity-based connections + managed identity; secrets in Key Vault references.
- Configure retries carefully; don't block the host thread; use `CancellationToken`.
- Monitor executions, failures, duration, and queue/DLQ metrics; correlate with App Insights.
- Use deployment slots (Premium/Dedicated), or zero-downtime deploys on Flex, plus run-from-package.
