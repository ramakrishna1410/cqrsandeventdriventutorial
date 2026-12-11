# MediatR

## What is MediatR?

<div class="def" markdown="1">
**MediatR** is a .NET library by Jimmy Bogard that implements the **Mediator pattern** in-process. Instead of objects calling each other directly, they send *messages* to a mediator, which finds the right *handler(s)* and runs them through a configurable *pipeline*.
</div>

Two kinds of messages:

| Message kind | Interface | Handlers | Dispatched with | Returns |
|---|---|---|---|---|
| Request (command / query) | `IRequest<TResponse>` or `IRequest` | exactly **one** `IRequestHandler` | `Send()` | `TResponse` |
| Notification (event) | `INotification` | **zero or more** `INotificationHandler` | `Publish()` | nothing (`Task`) |
| Stream request | `IStreamRequest<T>` | one `IStreamRequestHandler` | `CreateStream()` | `IAsyncEnumerable<T>` |

The project uses **MediatR 15.0.0**.

<div class="warn" markdown="1">
**Licensing note.** From version 13, MediatR is commercially licensed (free Community licence for individuals and small companies). Without a key it still runs but logs a licence warning. Set it with `cfg.LicenseKey = "...";` inside `AddMediatR`. Versions up to 12.x remain Apache-2.0.
</div>

## IRequest

`IRequest<TResponse>` is a marker interface that says "this class is a request whose answer is `TResponse`".

```csharp
public interface IRequest<out TResponse> : IBaseRequest { }
public interface IRequest : IBaseRequest { }   // no response value (returns Task)
```

Examples from the project:

```csharp
public class CreateUserCommand : IRequest<User>          { ... }  // returns the created user
public class UpdateUserCommand : IRequest<User>          { ... }
public class DeleteUserCommand : IRequest<bool>          { public int Id { get; set; } }
public class GetUsersQuery     : IRequest<List<User>>, ICacheable { ... }
public class GetUserByIdQuery  : IRequest<User?>         { public int Id { get; set; } }
```

<div class="tip" markdown="1">
**Records work well** for immutable requests: `public record GetUserByIdQuery(int Id) : IRequest<User?>;`
</div>

## IRequestHandler

```csharp
public interface IRequestHandler<in TRequest, TResponse>
    where TRequest : IRequest<TResponse>
{
    Task<TResponse> Handle(TRequest request, CancellationToken cancellationToken);
}
```

Every request type must have **exactly one** handler, otherwise `Send()` throws `InvalidOperationException: No service for type IRequestHandler<…>`.

{{file:Users.API/Features/Users/Queries/GetUserById/GetUserByIdQueryHandler.cs}}

Handlers are ordinary classes resolved from DI, so they can inject `AppDBContext`, `IDistributedCache`, `RabbitMqPublisher`, `ILogger<T>`, etc.

## Send()

```csharp
Task<TResponse> Send<TResponse>(IRequest<TResponse> request, CancellationToken ct = default);
Task Send<TRequest>(TRequest request, CancellationToken ct = default) where TRequest : IRequest;
Task<object?> Send(object request, CancellationToken ct = default);
```

What happens inside `Send(new GetUserByIdQuery { Id = 5 })`:

1. MediatR looks at the runtime type → `GetUserByIdQuery`, response `User?`.
2. Resolves `IRequestHandler<GetUserByIdQuery, User?>` from the DI container.
3. Resolves all `IPipelineBehavior<GetUserByIdQuery, User?>` in registration order.
4. Builds a chain of delegates: behavior1 → behavior2 → … → handler.
5. Invokes the chain and returns the handler's result.

`ISender` exposes only `Send`/`CreateStream`; `IPublisher` exposes only `Publish`; `IMediator` = both. Inject the narrowest one you need.

## Publish()

```csharp
Task Publish<TNotification>(TNotification notification, CancellationToken ct = default)
    where TNotification : INotification;
```

`Publish` sends a notification to **all** its handlers. If there are none, nothing happens (no exception).

{{fig:send_publish|Figure 4.1 – Send() goes to exactly one handler through the pipeline; Publish() fans out to every notification handler.}}

Publishing strategy is configurable:

```csharp
builder.Services.AddMediatR(cfg =>
{
    cfg.RegisterServicesFromAssembly(typeof(Program).Assembly);
    // default: ForeachAwaitPublisher – handlers run one after another; the first exception stops the rest
    cfg.NotificationPublisher = new TaskWhenAllPublisher(); // run handlers in parallel
});
```

| Send | Publish |
|---|---|
| `IRequest<T>` | `INotification` |
| Exactly one handler | 0..N handlers |
| Returns a response | Returns `Task` |
| Goes through `IPipelineBehavior` | Does **not** go through request pipeline behaviors |
| Use for commands/queries | Use for domain events |

## Assembly scanning

```csharp
builder.Services.AddMediatR(cfg =>
    cfg.RegisterServicesFromAssembly(typeof(Program).Assembly));
```

At startup MediatR reflects over the given assembly and registers into DI every concrete type that implements:

- `IRequestHandler<,>` and `IRequestHandler<>`
- `INotificationHandler<>`
- `IStreamRequestHandler<,>`
- `IRequestPreProcessor<>`, `IRequestPostProcessor<,>`, `IRequestExceptionHandler<,,>`, `IRequestExceptionAction<,>`

It also registers `IMediator`, `ISender` and `IPublisher`. Handlers are registered as **transient** by default (`cfg.Lifetime` changes it).

That's why the commented-out lines in `Program.cs` are no longer necessary:

```csharp
//builder.Services.AddScoped<CreateUserCommandHandler>();   // manual – not needed with scanning
//builder.Services.AddScoped<UpdateUserCommandHandler>();
```

Other scanning options:

```csharp
cfg.RegisterServicesFromAssemblies(typeof(Program).Assembly, typeof(SharedMarker).Assembly);
cfg.RegisterServicesFromAssemblyContaining<CreateUserCommand>();
cfg.AddOpenBehavior(typeof(LoggingBehavior<,>));            // pipeline behaviors, in order
cfg.AddBehavior<IPipelineBehavior<CreateUserCommand, User>, AuditBehavior>();
```

<div class="warn" markdown="1">
**Pipeline behaviors are NOT picked up by assembly scanning.** They must be registered explicitly (`AddTransient(typeof(IPipelineBehavior<,>), …)` or `cfg.AddOpenBehavior(…)`), and the registration order is the execution order.
</div>

## MediatR without a controller – minimal API example

```csharp
app.MapPost("/api/employees", async (CreateUserCommand cmd, ISender sender) =>
{
    var user = await sender.Send(cmd);
    return Results.Created($"/api/employees/{user.Id}", user);
});

app.MapGet("/api/employees/{id:int}", async (int id, ISender sender) =>
    await sender.Send(new GetUserByIdQuery { Id = id }) is { } u ? Results.Ok(u) : Results.NotFound());
```

## Unit-testing a handler

```csharp
[Fact]
public async Task CreateUser_saves_and_invalidates_cache()
{
    var options = new DbContextOptionsBuilder<AppDBContext>()
        .UseInMemoryDatabase(Guid.NewGuid().ToString()).Options;
    await using var db = new AppDBContext(options);
    var cache = new Mock<IDistributedCache>();
    // assumes RabbitMqPublisher was put behind an IMessagePublisher interface (see tip below)
    var publisher = new Mock<IMessagePublisher>();

    var handler = new CreateUserCommandHandler(db, cache.Object, publisher.Object);
    var user = await handler.Handle(new CreateUserCommand
        { Name = "Ravi", Email = "ravi@x.com", Phone = "99999", DateOfBirth = "1990-01-01" }, default);

    Assert.True(user.Id > 0);
    cache.Verify(c => c.RemoveAsync("users_all", It.IsAny<CancellationToken>()), Times.Once);
    publisher.Verify(p => p.PublishUserCreated(It.Is<UserCreatedMessage>(m => m.UserId == user.Id)), Times.Once);
}
```

<div class="tip" markdown="1">
`RabbitMqPublisher` is a concrete class with a non-virtual method, so Moq cannot intercept it (the real method would try to connect to RabbitMQ). Extracting `public interface IMessagePublisher { void PublishUserCreated(UserCreatedMessage m); }`, registering `AddSingleton<IMessagePublisher, RabbitMqPublisher>()` and injecting the interface is the usual refactoring that makes the handler fully testable. Packages: `xunit`, `Moq`, `Microsoft.EntityFrameworkCore.InMemory`.
</div>
