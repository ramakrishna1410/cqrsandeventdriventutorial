# Domain Events vs. Integration Events

## Definitions

<div class="def" markdown="1">
**Domain event** – an in-process notification that something happened *inside* a bounded context. Dispatched synchronously (e.g. MediatR `Publish`), often within the same transaction.

**Integration event** – a message published to *other* services/bounded contexts (via a broker such as RabbitMQ, Kafka, Azure Service Bus) to tell them that something happened. Dispatched asynchronously, crosses process and network boundaries, and is a public **contract**.
</div>

The project has one of each for the same business fact:

| | Domain event | Integration event |
|---|---|---|
| Type | `Users.API.Events.UserCreatedEvent : INotification` | `Users.API.Messaging.UserCreatedMessage` (POCO) |
| Transport | MediatR, in memory | RabbitMQ queue `user-created`, JSON |
| Handlers | `UserCreatedEventHandler`, `UserAuditHandler` | `Users.Consumer.Worker` (another process) |
| Status in repo | Publish call commented out | Active |

{{fig:domain_vs_integration|Figure 13.1 – Domain events stay inside the process; integration events cross the process boundary through the broker.}}

## Detailed comparison

| Aspect | Domain event | Integration event |
|---|---|---|
| Scope | One bounded context / microservice | Between bounded contexts / microservices |
| Delivery | Synchronous, in-process | Asynchronous, over network |
| Transaction | Can share the DB transaction | Cannot – needs Outbox for reliability |
| Failure | Exception propagates to the caller | Retries, DLQ, idempotent consumers |
| Contents | May reference domain types (`Email` value object) | Primitive, serialisable, versioned DTO |
| Versioning | Refactor freely | Breaking changes affect other teams – version carefully |
| Consistency | Immediate | Eventual |
| Typical handlers | Update another aggregate, audit, raise further events | Send e-mail, update read models, sync other services |
| Tools | MediatR `INotification` | RabbitMQ, Kafka, Azure Service Bus, MassTransit, NServiceBus |

## Typical flow combining both

1. `CreateUserCommandHandler` saves the user.
2. The entity raised `UserCreated` (**domain event**).
3. A domain-event handler maps it to `UserCreatedMessage` (**integration event**) and stores it in the **Outbox** table in the same transaction.
4. A background relay publishes Outbox rows to RabbitMQ.
5. Other services consume the message.

```csharp
// Domain-event handler that translates to an integration event
public class PublishUserCreatedIntegrationEvent(IOutbox outbox)
    : INotificationHandler<UserCreatedEvent>
{
    public Task Handle(UserCreatedEvent e, CancellationToken ct) =>
        outbox.AddAsync(new UserCreatedMessage
        {
            UserId = e.UserId, Name = e.Name, Email = e.Email,
            Phone = e.Phone, DateOfBirth = e.DateOfBirth
        }, ct);
}
```

## The dual-write problem in this repo

`CreateUserCommandHandler` performs two independent writes:

```csharp
await _context.SaveChangesAsync(cancellationToken);   // write 1: SQL Server
_publisher.PublishUserCreated(new UserCreatedMessage{...});   // write 2: RabbitMQ
```

- If SQL succeeds and RabbitMQ is down → the user exists but no one is notified (and the API returns 500 even though the user was created).
- If you published first and SQL then failed → consumers act on a user that doesn't exist.

The **Transactional Outbox** pattern solves this (chapter 15). Libraries like MassTransit and NServiceBus provide it out of the box.

## Interview one-liners

- *Domain events are about **what happened inside**; integration events are about **telling the outside world**.*
- *Domain events are an implementation detail; integration events are a public API.*
- *Never expose domain entities in integration events – use dedicated contracts.*
