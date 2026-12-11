# RabbitMQ

## What is RabbitMQ?

<div class="def" markdown="1">
**RabbitMQ** is an open-source **message broker** that implements **AMQP 0-9-1** (and also MQTT, STOMP and AMQP 1.0). Producers send messages to *exchanges*; exchanges route them to *queues*; consumers read from queues and *acknowledge* them. The broker stores messages until they are safely processed.
</div>

Why use a broker?

- **Decoupling** – the API doesn't know who consumes `user-created` or how many consumers there are.
- **Asynchrony** – the API returns as soon as the message is handed to the broker.
- **Load levelling** – bursts are buffered in the queue; consumers process at their own pace.
- **Reliability** – messages survive consumer crashes (ACK) and, with durability, broker restarts.
- **Scalability** – add more consumers on the same queue (competing consumers).

Key vocabulary:

| Term | Meaning |
|---|---|
| Connection | TCP connection between app and broker (expensive – share it) |
| Channel (`IModel` in v6, `IChannel` in v7) | Lightweight virtual connection inside a connection |
| Exchange | Receives messages and routes them by type + routing key |
| Queue | Ordered buffer that stores messages for consumers |
| Binding | Rule linking an exchange to a queue (with a binding key) |
| Routing key | Address label on a published message |
| Virtual host | Namespace isolating exchanges/queues/permissions (`/` by default) |
| Delivery tag | Per-channel sequence number used to ACK/NACK a delivery |

## Architecture in the project

{{fig:rabbit_arch|Figure 14.1 – Users.API publishes through the default exchange to the user-created queue; Users.Consumer receives and ACKs.}}

The project uses the **default exchange** (`""`): a direct exchange to which every queue is automatically bound with its own name. Publishing with `routingKey: "user-created"` therefore delivers straight to the queue named `user-created`.

## Producer

{{file:Users.API/Messaging/RabbitMqPublisher.cs}}

Line by line:

1. `ConnectionFactory { HostName = "localhost" }` – default port 5672, user `guest`/`guest` (only allowed from localhost).
2. `CreateConnection()` / `CreateModel()` – open a TCP connection and a channel.
3. `QueueDeclare(...)` – **idempotent**: creates the queue if missing; both producer and consumer declare it so either can start first. Parameters must match on both sides or the broker raises `PRECONDITION_FAILED`.
4. Serialise the message to JSON → UTF-8 bytes.
5. `BasicPublish(exchange: "", routingKey: "user-created", body)` – hand the message to the broker.
6. `using` disposes channel and connection.

It is registered as a singleton and called from `CreateUserCommandHandler` after the user is saved.

<div class="warn" markdown="1">
**Production improvements.** (1) Opening a connection *per message* is slow – create one long-lived `IConnection` (singleton) and reuse it; channels are not thread-safe, so use one per thread or a pool. (2) `durable: false` + no persistent flag → messages are lost when RabbitMQ restarts; use `durable: true` and `props.Persistent = true`. (3) Enable **publisher confirms** (`channel.ConfirmSelect(); channel.WaitForConfirmsOrDie()`) to know the broker stored the message. (4) Read host/credentials from configuration.
</div>

Improved publisher (RabbitMQ.Client 6.x):

```csharp
public sealed class RabbitMqPublisher : IMessagePublisher, IDisposable
{
    private readonly IConnection _connection;
    private readonly object _sync = new();

    public RabbitMqPublisher(IConfiguration cfg)
    {
        var factory = new ConnectionFactory
        {
            HostName = cfg["RabbitMq:Host"] ?? "localhost",
            UserName = cfg["RabbitMq:User"] ?? "guest",
            Password = cfg["RabbitMq:Password"] ?? "guest",
            AutomaticRecoveryEnabled = true
        };
        _connection = factory.CreateConnection("users-api");
    }

    public void PublishUserCreated(UserCreatedMessage message)
    {
        lock (_sync)
        {
            using var channel = _connection.CreateModel();
            channel.QueueDeclare("user-created", durable: true, exclusive: false, autoDelete: false);
            channel.ConfirmSelect();

            var props = channel.CreateBasicProperties();
            props.Persistent = true;                       // delivery mode 2 – written to disk
            props.ContentType = "application/json";
            props.MessageId = Guid.NewGuid().ToString();   // for idempotent consumers
            props.Type = nameof(UserCreatedMessage);

            channel.BasicPublish("", "user-created", props,
                JsonSerializer.SerializeToUtf8Bytes(message));
            channel.WaitForConfirmsOrDie(TimeSpan.FromSeconds(5));
        }
    }

    public void Dispose() => _connection.Dispose();
}
```

## Queue

A queue is a FIFO buffer living in the broker. `QueueDeclare` parameters:

| Parameter | Repo value | Meaning |
|---|---|---|
| `queue` | `"user-created"` | Name (empty → server-generated name) |
| `durable` | `false` | Survive broker restart? (queue definition) |
| `exclusive` | `false` | Only this connection may use it; deleted when it closes |
| `autoDelete` | `false` | Delete when the last consumer unsubscribes |
| `arguments` | `null` | Extras: `x-message-ttl`, `x-max-length`, `x-dead-letter-exchange`, `x-queue-type: quorum` |

Queue types: **classic** (default), **quorum** (replicated with Raft – recommended for durability/HA), **stream** (append-only log, replayable).

### Exchange types

{{fig:exchanges|Figure 14.2 – direct routes by exact key, fanout to all bound queues, topic by wildcard pattern.}}

| Type | Routing rule | Example |
|---|---|---|
| default (`""`) | Routing key = queue name | This project |
| direct | Exact match of routing key and binding key | `user-created` → email-queue |
| fanout | Ignores key; copies to every bound queue | Broadcast `UserCreated` to email, audit, analytics |
| topic | Pattern: `*` = one word, `#` = zero or more | `user.*.created`, `order.#` |
| headers | Matches message headers instead of key | `x-match: all, region: eu` |

Publish/subscribe for many consumer services with a fanout exchange:

```csharp
channel.ExchangeDeclare("users.events", ExchangeType.Fanout, durable: true);
// each service declares ITS OWN queue and binds it
channel.QueueDeclare("email-service.user-created", durable: true, exclusive: false, autoDelete: false);
channel.QueueBind("email-service.user-created", "users.events", routingKey: "");
// producer
channel.BasicPublish("users.events", routingKey: "", props, body);
```

## Consumer

{{file:Users.Consumer/Worker.cs#L23-106}}

{{file:Users.Consumer/Program.cs}}

How it works:

1. `Worker` is a `BackgroundService` hosted by the Generic Host – it starts with the app and runs until shutdown.
2. It declares the same queue (same parameters as the producer).
3. `EventingBasicConsumer` raises `Received` for every delivered message (push model).
4. The handler deserialises the JSON into the consumer's own `UserCreatedMessage` class and logs it.
5. `BasicConsume(autoAck: false)` → **manual acknowledgement**; the message stays *Unacked* until `BasicAck`.
6. `ExecuteAsync` returns immediately; the connection and channel stay alive because the consumer's event handler references them.

<div class="warn" markdown="1">
**Improvements for the consumer.** Keep connection/channel as fields and dispose them in `StopAsync`/`Dispose`; wrap processing in `try/catch` and `BasicNack` on failure; set `BasicQos(0, prefetchCount: 10, false)` to limit in-flight messages; make processing **idempotent** (the same message can be delivered twice); handle `message == null`.
</div>

Robust consumer callback:

```csharp
channel.BasicQos(prefetchSize: 0, prefetchCount: 10, global: false);

consumer.Received += (_, ea) =>
{
    try
    {
        var message = JsonSerializer.Deserialize<UserCreatedMessage>(ea.Body.Span)
                      ?? throw new InvalidDataException("Empty message");
        if (!_processed.TryAdd(ea.BasicProperties.MessageId))     // idempotency check
        { channel.BasicAck(ea.DeliveryTag, false); return; }

        SendWelcomeEmail(message);                                 // business work
        channel.BasicAck(ea.DeliveryTag, multiple: false);         // success → remove from queue
    }
    catch (InvalidDataException)
    {
        channel.BasicNack(ea.DeliveryTag, false, requeue: false);  // poison → DLQ
    }
    catch (Exception ex)
    {
        _logger.LogError(ex, "Processing failed");
        channel.BasicNack(ea.DeliveryTag, false, requeue: true);   // transient → try again
    }
};
```

### RabbitMQ.Client 7.x (async API)

The repo uses 6.8.1. Version 7 is fully async: `CreateConnectionAsync`, `CreateChannelAsync` (`IChannel` replaces `IModel`), `QueueDeclareAsync`, `BasicPublishAsync`, `AsyncEventingBasicConsumer` with `ReceivedAsync`, `BasicAckAsync`.

```csharp
var factory = new ConnectionFactory { HostName = "localhost" };
await using var connection = await factory.CreateConnectionAsync();
await using var channel = await connection.CreateChannelAsync();
await channel.QueueDeclareAsync("user-created", durable: true, exclusive: false, autoDelete: false);
var consumer = new AsyncEventingBasicConsumer(channel);
consumer.ReceivedAsync += async (_, ea) =>
{
    var msg = JsonSerializer.Deserialize<UserCreatedMessage>(ea.Body.Span);
    await channel.BasicAckAsync(ea.DeliveryTag, false);
};
await channel.BasicConsumeAsync("user-created", autoAck: false, consumer);
```

## ACK / NACK

| Call | Effect |
|---|---|
| `BasicAck(tag, multiple:false)` | Processed successfully – broker deletes the message |
| `BasicAck(tag, multiple:true)` | Ack this and all earlier unacked deliveries on the channel |
| `BasicNack(tag, multiple, requeue:true)` | Failed – put back in the queue (redelivered, `Redelivered = true`) |
| `BasicNack(tag, multiple, requeue:false)` | Failed – drop, or dead-letter if the queue has `x-dead-letter-exchange` |
| `BasicReject(tag, requeue)` | Same as Nack for a single message (AMQP standard) |
| `autoAck: true` | Broker considers it delivered as soon as it's sent – **message lost** if the consumer crashes |
| Channel/connection closes with unacked messages | They are automatically requeued |

Dead-letter queue setup:

```csharp
channel.ExchangeDeclare("dlx", ExchangeType.Direct, durable: true);
channel.QueueDeclare("user-created.dlq", durable: true, exclusive: false, autoDelete: false);
channel.QueueBind("user-created.dlq", "dlx", "user-created");
channel.QueueDeclare("user-created", durable: true, exclusive: false, autoDelete: false,
    arguments: new Dictionary<string, object>
    {
        ["x-dead-letter-exchange"] = "dlx",
        ["x-dead-letter-routing-key"] = "user-created"
    });
```

<div class="tip" markdown="1">
**Infinite redelivery loop.** `Nack(requeue:true)` on a message that will always fail (bad JSON) redelivers it forever and blocks the queue. Requeue only transient errors, count attempts (header or quorum queue `x-delivery-limit`), and dead-letter poison messages.
</div>

## Ready vs. Unacked

The Management UI shows three counters per queue:

| State | Meaning | Increases when | Decreases when |
|---|---|---|---|
| **Ready** | Waiting in the queue, not yet delivered | A message is published / requeued | Delivered to a consumer |
| **Unacked** | Delivered to a consumer, waiting for ACK/NACK | Delivery with manual ack | Ack, Nack, Reject, or consumer disconnect |
| **Total** | Ready + Unacked | | |

{{fig:ready_unacked|Figure 14.3 – Life-cycle of a message with manual acknowledgement.}}

Experiments to try with the project:

1. Stop `Users.Consumer`, POST 3 users → **Ready = 3**.
2. Put a breakpoint before `BasicAck` and start the consumer → **Unacked = 1**, Ready = 2.
3. Stop the debugger (kill the process) → the unacked message returns to **Ready** and is redelivered.
4. Continue normally → Ready = 0, Unacked = 0.

Growing *Unacked* = consumers are slow or forgot to ACK. Growing *Ready* = not enough consumers.

## Message contracts

A **message contract** is the agreed shape of a message (name, fields, types, serialisation) between producer and consumer – it is a public API.

In the repo the contract is **duplicated** in two projects:

{{file:Users.API/Messaging/UserCreatedMessage.cs}}

{{file:Users.Consumer/Consumer/UserCreatedMessage.cs}}

It works because JSON matches by property name, not by .NET namespace. Guidelines:

- Put contracts in a shared **Contracts** class library or NuGet package (`Users.Contracts`) – or keep them duplicated deliberately to avoid coupling, but document the schema.
- Use immutable records: `public record UserCreatedMessage(int UserId, string Name, string Email, string Phone, DateOnly DateOfBirth, DateTime OccurredAtUtc, Guid MessageId);`
- Add **metadata**: `MessageId`, `CorrelationId`, `OccurredAt`, `Version`.
- Evolve **additively** – add optional fields; never rename/remove fields consumers use. Breaking change → new message type (`UserCreatedV2`) or new queue.
- Use primitive types and ISO-8601 dates; don't expose entities or value objects.
- Consider schema tooling (JSON Schema, AsyncAPI) for documentation.

## Delivery guarantees

| Guarantee | Meaning | How |
|---|---|---|
| At-most-once | May be lost, never duplicated | autoAck, no confirms |
| At-least-once | Never lost, may be duplicated | durable + persistent + publisher confirms + manual ack (**use this**) |
| Exactly-once | Effectively-once processing | At-least-once + **idempotent consumer** (dedupe by MessageId) |

## Higher-level libraries

**MassTransit**, **NServiceBus**, **Wolverine**, **Rebus** add on top of RabbitMQ: typed consumers, automatic topology, retries, outbox, sagas, scheduling, testing harness. Example with MassTransit:

```csharp
builder.Services.AddMassTransit(x =>
{
    x.AddConsumer<UserCreatedConsumer>();
    x.UsingRabbitMq((ctx, cfg) => { cfg.Host("localhost"); cfg.ConfigureEndpoints(ctx); });
});
public class UserCreatedConsumer : IConsumer<UserCreatedMessage>
{
    public Task Consume(ConsumeContext<UserCreatedMessage> ctx) { /* ... */ return Task.CompletedTask; }
}
// publish: await publishEndpoint.Publish(new UserCreatedMessage { ... });
```
