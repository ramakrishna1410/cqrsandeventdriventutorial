# Service Layer Architecture

## Definition

<div class="def" markdown="1">
**Service Layer** (Martin Fowler, *Patterns of Enterprise Application Architecture*): "Defines an application's boundary with a layer of services that establishes a set of available operations and coordinates the application's response in each operation."
</div>

In practice: controllers stay thin and delegate to a **service class** (`UserService`) behind an **interface** (`IUserService`). The service contains business rules and talks to the data-access layer (EF Core `DbContext` or repositories).

{{fig:service_layer|Figure 2.1 – Request flow in the classic service-layer version of the Users API.}}

## The service layer in this repository

The project started with a service layer. The code is still in the repo (commented out in `Program.cs` and in `UsersController - Copy.cs`) so you can compare it with the CQRS version.

### The entity

{{file:Users.API/Models/User.cs}}

### The DbContext

{{file:Users.API/Data/AppDBContext.cs}}

### The service contract

{{file:Users.API/Services/IUserService.cs}}

### The service implementation (full CRUD)

{{file:Users.API/Services/UserService.cs}}

### The controller that used it

{{file:Users.API/Controllers/UsersController - Copy.cs#L1-45}}

### Registration in Program.cs

```csharp
builder.Services.AddDbContext<AppDBContext>(options =>
    options.UseSqlServer(builder.Configuration.GetConnectionString("DefaultConnection")));

// one service class serves every user operation
builder.Services.AddScoped<IUserService, UserService>();
```

## DI lifetimes recap

| Lifetime | Created | Typical use in this project |
|---|---|---|
| `Transient` | Every time it is requested | Pipeline behaviors (`AddTransient(typeof(IPipelineBehavior<,>), …)`) |
| `Scoped` | Once per HTTP request | `AppDBContext`, `IUserService`, `IRateLimitService`, MediatR handlers |
| `Singleton` | Once for the application lifetime | `RabbitMqPublisher`, `IDistributedCache`, `IMemoryCache` |

<div class="warn" markdown="1">
**Captive dependency.** Never inject a *scoped* service (e.g. `AppDBContext`) into a *singleton*. The singleton keeps the first scope's instance forever. ASP.NET Core detects this in Development (`ValidateScopes`).
</div>

## Strengths and weaknesses

| Pros | Cons |
|---|---|
| Very easy to understand; great for small/medium CRUD apps | Service classes grow into "god classes" (`UserService` with 30 methods) |
| Controllers are thin and testable | Reads and writes share the same model, even when their needs differ |
| Business logic in one place | Cross-cutting code (logging, validation, caching) gets copy-pasted into every method |
| Works with any DI container | Many constructor dependencies – every method's dependencies are injected even when unused |
| | Hard to apply different optimisations to reads vs. writes |

These weaknesses are exactly what motivates **CQRS + MediatR**: one class per use case, and cross-cutting concerns as a pipeline.

## Service layer vs. CQRS at a glance

| Concern | Service layer | CQRS with MediatR |
|---|---|---|
| Unit of code | One service per aggregate | One handler per use case |
| Controller dependency | `IUserService` | `IMediator` only |
| Adding an operation | Edit interface + class | Add new request + handler files |
| Cross-cutting concerns | Repeated or decorators | Pipeline behaviors, once |
| Read optimisation | Same path as writes | Separate query path (cache, projections, read DB) |
