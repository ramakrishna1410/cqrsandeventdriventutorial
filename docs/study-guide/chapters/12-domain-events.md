# Domain Events

## Definition

<div class="def" markdown="1">
A **domain event** is something that *happened* in the domain that other parts of the **same bounded context** care about. It is named in the past tense (`UserCreated`, `EmployeePromoted`), is immutable, and is handled **in-process**, usually in the same transaction or right after it.
</div>

Domain events let the "create user" use case stay focused on creating the user, while side effects (welcome e-mail, audit trail, statistics) live in separate handlers that can be added without modifying the command handler (Open/Closed Principle).

{{fig:domain_events|Figure 12.1 – One Publish(), many independent handlers.}}

## INotification

In MediatR, a domain event is a class implementing the marker interface `INotification`:

{{file:Users.API/Events/UserCreatedEvent.cs}}

Notes:

- Get-only properties set in the constructor → immutable.
- Past-tense name.
- Carries just enough data for handlers (Id + relevant fields). It could also be a `record`:
  `public record UserCreatedEvent(int UserId, string Name, string Email, string Phone, string DateOfBirth) : INotification;`

## INotificationHandler

```csharp
public interface INotificationHandler<in TNotification> where TNotification : INotification
{
    Task Handle(TNotification notification, CancellationToken cancellationToken);
}
```

The project has **two** handlers for the same event – both are discovered by assembly scanning:

{{file:Users.API/EventHandlers/UserCreatedEventHandler.cs}}

{{file:Users.API/EventHandlers/UserAuditHandler.cs}}

## Publishing the event

In `CreateUserCommandHandler` the publish call is currently **commented out** (the project moved on to RabbitMQ). To use domain events, inject `IMediator` (or `IPublisher`) and uncomment:

```csharp
public CreateUserCommandHandler(AppDBContext context, IDistributedCache cache,
                                IPublisher publisher, RabbitMqPublisher rabbit) { ... }

public async Task<User> Handle(CreateUserCommand command, CancellationToken ct)
{
    var user = new User { Name = command.Name, Email = command.Email,
                          Phone = command.Phone, DateOfBirth = command.DateOfBirth };
    _context.Users.Add(user);
    await _context.SaveChangesAsync(ct);

    await _publisher.Publish(new UserCreatedEvent(
        user.Id, user.Name, user.Email, user.Phone, user.DateOfBirth), ct);
    ...
}
```

Expected log:

```text
info: UserCreatedEvent  User created and welcome email sent to asha.rao@example.com
info: UserCreatedEvent  User audit trail created for the user 1
```

(The logger category is `UserCreatedEvent` because the handlers inject `ILogger<UserCreatedEvent>`; `ILogger<UserCreatedEventHandler>` would be more conventional.)

## Publish vs. Send

| | `Send()` | `Publish()` |
|---|---|---|
| Message type | `IRequest` / `IRequest<T>` | `INotification` |
| Meaning | "Do this" (command) / "Tell me" (query) | "This happened" (event) |
| Number of handlers | Exactly 1 (error if 0 or ambiguous) | 0..N (no error if 0) |
| Return value | `TResponse` | none |
| Pipeline behaviors | Yes (`IPipelineBehavior`) | No |
| Default execution | – | Sequential, in registration order; first exception stops the rest |
| Coupling | Caller expects a specific outcome | Publisher doesn't know who listens |

## Raising events from the entity (DDD style)

Rather than the handler deciding to publish, the **entity records** what happened, and infrastructure dispatches events after `SaveChanges`:

```csharp
public abstract class Entity
{
    private readonly List<INotification> _domainEvents = new();
    public IReadOnlyCollection<INotification> DomainEvents => _domainEvents;
    protected void Raise(INotification e) => _domainEvents.Add(e);
    public void ClearDomainEvents() => _domainEvents.Clear();
}

public class Employee : Entity
{
    public static Employee Register(string name, Email email, Phone phone, DateOnly dob)
    {
        var e = new Employee(name, email, phone, dob);
        e.Raise(new EmployeeRegistered(e.Id, email.Value));
        return e;
    }
}

public class AppDBContext(DbContextOptions<AppDBContext> o, IPublisher publisher) : DbContext(o)
{
    public override async Task<int> SaveChangesAsync(CancellationToken ct = default)
    {
        var entities = ChangeTracker.Entries<Entity>().Select(e => e.Entity)
                                    .Where(e => e.DomainEvents.Any()).ToList();
        var result = await base.SaveChangesAsync(ct);         // commit first
        foreach (var entity in entities)
        {
            var events = entity.DomainEvents.ToList();
            entity.ClearDomainEvents();
            foreach (var ev in events) await publisher.Publish(ev, ct);
        }
        return result;
    }
}
```

<div class="warn" markdown="1">
**Before or after commit?** Dispatching *before* `SaveChanges` lets handlers join the same transaction (all-or-nothing) but they run even if the commit later fails. Dispatching *after* guarantees the data exists, but if a handler fails the main change is already saved. For side effects that leave the process (emails, messages to other services) use an **Outbox** (chapter 15).
</div>

## Good practices

- Name events in the past tense, from the business language.
- Keep events small and immutable.
- Handlers should be independent of each other – don't rely on order.
- Long or unreliable work (sending e-mail, calling APIs) should be handed to a queue, not done inline in a notification handler.
- Domain events stay inside the service. Anything another service needs becomes an **integration event** (next chapter).
