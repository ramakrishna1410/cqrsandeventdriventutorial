# Microservices and Event-Driven Architecture

## Microservices – definition and characteristics

<div class="def" markdown="1">
A **microservices architecture** structures an application as a set of small, independently deployable services, each owning its own data and implementing a business capability (bounded context), communicating over APIs and messages.
</div>

| Characteristic | Meaning | In the project |
|---|---|---|
| Single business capability | Users/Employees bounded context | `Users.API` |
| Independent deployability | Deploy without coordinating others | `Users.API` and `Users.Consumer` are separate processes |
| Own data | No shared database between services | `AppDBContext` is private to Users.API |
| Smart endpoints, dumb pipes | Logic in services; broker only transports | RabbitMQ/Service Bus just carry `UserCreatedMessage` |
| Decentralised governance | Teams choose fit-for-purpose tech within guardrails | – |
| Design for failure | Timeouts, retries, circuit breakers, DLQ | Manual ACK; to add more |
| Observability | Distributed tracing, central logs | To add (chapter 7) |
| Automation | CI/CD, IaC per service | Chapter 16 |

### Monolith vs. modular monolith vs. microservices

| | Monolith | Modular monolith | Microservices |
|---|---|---|---|
| Deployment | One unit | One unit, strong module boundaries | Many units |
| Complexity | Low | Medium | High (network, ops, data consistency) |
| Scaling | Whole app | Whole app | Per service |
| Team autonomy | Low | Medium | High |
| Good when | Small team/product | Most mid-size systems; stepping stone | Large orgs, independent scaling, many teams |

Lead-level stance: **start with a well-modularised monolith** (vertical slices like `Features/Users`) and extract services when there's a clear reason: team boundaries, different scaling, or different release cadence.

## Communication

| Sync (HTTP/gRPC) | Async (events/messages) |
|---|---|
| Queries needing immediate answer | Commands/events that can complete later |
| Simple, debuggable | Resilient, decoupled, scalable |
| Temporal coupling; cascading failures | Eventual consistency; harder tracing |
| Use with timeouts, retries, circuit breakers | Use with outbox, idempotency, DLQ, tracing |

## Event-driven architecture (EDA)

<div class="def" markdown="1">
In **event-driven architecture**, components communicate by producing and reacting to **events** – immutable facts about something that happened (`UserCreated`). Producers don't know consumers; new consumers can be added without changing producers.
</div>

{{fig:domain_vs_integration|Figure 15.1 – Domain events (in-process, MediatR) vs. integration events (cross-process, broker) in the project.}}

Event types to distinguish:

| Type | Content | Example |
|---|---|---|
| Event notification | Minimal: "something happened", consumers call back for details | `{ "userId": 42 }` |
| Event-carried state transfer | Full data so consumers needn't call back | `UserCreatedMessage` with name/email/phone/DOB (project) |
| Domain event | In-process, inside one bounded context | `UserCreatedEvent : INotification` |
| Integration event | Crosses services, versioned contract | `UserCreatedMessage` |
| Event sourcing event | The state *is* the sequence of events | `EmployeeRegistered`, `EmployeeMoved` stored in an event store |

The project's domain-event path (MediatR notifications):

{{file:Users.API/EventHandlers/UserAuditHandler.cs}}

### EDA challenges and answers

| Challenge | Answer |
|---|---|
| Lost events (dual write) | Transactional outbox |
| Duplicates | Idempotent consumers, duplicate detection |
| Ordering | Sessions/partitions keyed by aggregate id; tolerate out-of-order via versions/timestamps |
| Schema evolution | Versioned contracts, additive changes, schema registry, consumer-driven contract tests |
| Debugging | Correlation ids, distributed tracing, event catalogue |
| Eventual consistency UX | Return 202/created resource, optimistic UI, notify on completion (SignalR/Web PubSub) |
| Replay | Event Hubs/Kafka retention or event store; Service Bus is not a replay log |

## Data management in microservices

- **Database per service**; share data through APIs/events, not tables.
- **CQRS read models** built from events for cross-service queries (e.g. an "Employee directory" read model fed by `UserCreated`/`UserUpdated`).
- **Sagas** instead of distributed transactions (2PC is impractical in the cloud).
- **Reference data** replicated via events and cached (Redis).

## Hosting options on Azure

| Option | When |
|---|---|
| App Service | Web APIs with minimal ops; slots; easy (project deploys here today) |
| Azure Container Apps | Containerised microservices, Dapr, KEDA scaling (including on Service Bus queue length), scale to zero |
| AKS | Full Kubernetes control, large platforms, service mesh |
| Functions | Event-driven pieces, glue, scheduled jobs |

Also worth naming: **.NET Aspire** for local orchestration and observability of multi-service .NET apps (Redis, RabbitMQ/Service Bus emulator, SQL as resources), and **Dapr** for pub/sub, state and service invocation abstractions that switch between RabbitMQ and Service Bus by configuration.

```csharp
// .NET Aspire AppHost – the whole project locally with one F5
var builder = DistributedApplication.CreateBuilder(args);
var sql   = builder.AddSqlServer("sql").AddDatabase("UsersAPI");
var redis = builder.AddRedis("redis");
var mq    = builder.AddRabbitMQ("rabbitmq").WithManagementPlugin();
builder.AddProject<Projects.Users_API>("users-api").WithReference(sql).WithReference(redis).WithReference(mq);
builder.AddProject<Projects.Users_Consumer>("users-consumer").WithReference(mq);
builder.Build().Run();
```
