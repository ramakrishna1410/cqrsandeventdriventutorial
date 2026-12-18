# Azure Service Bus

## Concepts

<div class="def" markdown="1">
**Azure Service Bus** is a fully managed enterprise message broker with **queues** (point-to-point) and **topics with subscriptions** (publish/subscribe). It offers at-least-once delivery with **peek-lock**, **dead-letter queues**, **sessions** (FIFO and stateful processing), **duplicate detection**, **scheduled messages**, **transactions** and **auto-forwarding**. It speaks AMQP 1.0.
</div>

| Feature | What it gives you |
|---|---|
| Queue | One message → one competing consumer |
| Topic + subscriptions | One message → a copy per subscription; each subscription behaves like a queue |
| Subscription filters | SQL filter (`Country = 'IN'`), correlation filter (fast, on properties), actions that modify properties |
| Peek-lock | Receive → lock (default 1 min, renewable) → Complete / Abandon / Dead-letter / Defer |
| Receive-and-delete | At-most-once; faster, but lost on crash |
| Dead-letter queue (`$DeadLetterQueue`) | MaxDeliveryCount exceeded, TTL expired, filter errors, explicit dead-lettering |
| Sessions (`SessionId`) | FIFO per session + session state; e.g. all messages for one employee in order |
| Duplicate detection | Drops messages with the same `MessageId` within a time window |
| Scheduled messages | `ScheduledEnqueueTime` – deliver later |
| Transactions | Receive + send atomically within one namespace |
| Tiers | Basic (queues only), Standard (topics, shared capacity), Premium (dedicated messaging units, VNet/private endpoints, 100 MB messages, geo-DR / geo-replication) |

{{fig:servicebus_topic|Figure 11.1 – The user-events topic: each subscription gets its own copy, filters select what each consumer sees.}}

## RabbitMQ (repo) → Service Bus (Azure) mapping

| RabbitMQ (in `Users.API` / `Users.Consumer`) | Service Bus |
|---|---|
| `ConnectionFactory`, `IConnection`, `IModel` | `ServiceBusClient` (singleton), `ServiceBusSender`, `ServiceBusProcessor` |
| Default exchange + queue `user-created` | Queue `user-created`, or topic `user-events` |
| Fanout/topic exchange + bound queues | Topic + subscriptions (+ filters) |
| `BasicPublish` | `SendMessageAsync` |
| `BasicConsume(autoAck:false)` + `BasicAck` | Processor with `AutoCompleteMessages = false` + `CompleteMessageAsync` |
| `BasicNack(requeue:true)` | `AbandonMessageAsync` |
| `BasicNack(requeue:false)` + DLX | `DeadLetterMessageAsync` (built-in DLQ) |
| `BasicQos(prefetch)` | `PrefetchCount`, `MaxConcurrentCalls` |
| `durable` + `Persistent` | Always durable |
| `x-message-ttl` | `TimeToLive` |
| Host & patch the broker | Fully managed PaaS, SLA |

## Producer – replacing `RabbitMqPublisher`

The current publisher:

{{file:Users.API/Messaging/RabbitMqPublisher.cs#L7-40}}

The Service Bus version, behind an interface so handlers don't depend on the broker:

```csharp
public interface IIntegrationEventPublisher
{
    Task PublishAsync<T>(T @event, string subject, CancellationToken ct = default);
}

public sealed class ServiceBusPublisher(ServiceBusClient client, IConfiguration cfg) : IIntegrationEventPublisher, IAsyncDisposable
{
    private readonly ServiceBusSender _sender = client.CreateSender(cfg["ServiceBus:Topic"] ?? "user-events");

    public Task PublishAsync<T>(T @event, string subject, CancellationToken ct = default)
    {
        var msg = new ServiceBusMessage(BinaryData.FromObjectAsJson(@event))
        {
            MessageId     = Guid.NewGuid().ToString(),        // enables duplicate detection
            Subject       = subject,                          // e.g. "UserCreated"
            ContentType   = "application/json",
            CorrelationId = Activity.Current?.TraceId.ToString()
        };
        msg.ApplicationProperties["eventType"] = typeof(T).Name;
        msg.ApplicationProperties["schemaVersion"] = "1.0";
        return _sender.SendMessageAsync(msg, ct);
    }

    public ValueTask DisposeAsync() => _sender.DisposeAsync();
}

// Program.cs – Microsoft.Extensions.Azure + managed identity (no connection string)
builder.Services.AddAzureClients(b =>
{
    b.AddServiceBusClientWithNamespace(builder.Configuration["ServiceBus:Fqdn"]);   // sb-users.servicebus.windows.net
    b.UseCredential(new DefaultAzureCredential());
});
builder.Services.AddSingleton<IIntegrationEventPublisher, ServiceBusPublisher>();
```

In `CreateUserCommandHandler`:

```csharp
await _publisher.PublishAsync(new UserCreatedMessage
{
    UserId = user.Id, Name = user.Name, Email = user.Email, Phone = user.Phone, DateOfBirth = user.DateOfBirth
}, subject: "UserCreated", cancellationToken);
```

## Consumer – hosted service with `ServiceBusProcessor`

(If you are not using Functions; this is the closest drop-in replacement for `Worker.cs`.)

```csharp
public sealed class UserCreatedProcessor(ServiceBusClient client, ILogger<UserCreatedProcessor> log) : BackgroundService
{
    private ServiceBusProcessor? _processor;

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _processor = client.CreateProcessor("user-events", "email", new ServiceBusProcessorOptions
        {
            AutoCompleteMessages = false,
            MaxConcurrentCalls = 8,
            PrefetchCount = 16,
            MaxAutoLockRenewalDuration = TimeSpan.FromMinutes(5)
        });

        _processor.ProcessMessageAsync += async args =>
        {
            var evt = args.Message.Body.ToObjectFromJson<UserCreatedMessage>();
            try
            {
                log.LogInformation("UserCreated {UserId} (delivery {Count})", evt!.UserId, args.Message.DeliveryCount);
                // ... business work, idempotent by MessageId ...
                await args.CompleteMessageAsync(args.Message, args.CancellationToken);
            }
            catch (JsonException ex)
            {
                await args.DeadLetterMessageAsync(args.Message, "InvalidPayload", ex.Message);
            }
            // other exceptions: not completed → lock expires/abandoned → retried → DLQ after MaxDeliveryCount
        };
        _processor.ProcessErrorAsync += args =>
        {
            log.LogError(args.Exception, "Service Bus error {Source} on {Entity}", args.ErrorSource, args.EntityPath);
            return Task.CompletedTask;
        };

        await _processor.StartProcessingAsync(stoppingToken);
    }

    public override async Task StopAsync(CancellationToken ct)
    {
        if (_processor is not null) await _processor.StopProcessingAsync(ct);
        await base.StopAsync(ct);
    }
}
```

## Infrastructure as code (Bicep)

```bicep
resource sb 'Microsoft.ServiceBus/namespaces@2024-01-01' = {
  name: 'sb-users-${env}'
  location: location
  sku: { name: 'Standard', tier: 'Standard' }
  properties: { disableLocalAuth: true }            // Entra ID only, no SAS keys
}
resource topic 'Microsoft.ServiceBus/namespaces/topics@2024-01-01' = {
  parent: sb
  name: 'user-events'
  properties: { requiresDuplicateDetection: true, duplicateDetectionHistoryTimeWindow: 'PT10M', defaultMessageTimeToLive: 'P7D' }
}
resource emailSub 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2024-01-01' = {
  parent: topic
  name: 'email'
  properties: { maxDeliveryCount: 5, deadLetteringOnMessageExpiration: true, lockDuration: 'PT1M' }
}
resource crmSub 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2024-01-01' = {
  parent: topic
  name: 'crm'
}
resource crmRule 'Microsoft.ServiceBus/namespaces/topics/subscriptions/rules@2024-01-01' = {
  parent: crmSub
  name: 'only-user-created'
  properties: { filterType: 'CorrelationFilter', correlationFilter: { label: 'UserCreated' } }  // label = Subject
}
```

RBAC: API managed identity → *Azure Service Bus Data Sender* on the topic; Function/processor identity → *Azure Service Bus Data Receiver* on the subscription.

## Design questions you should be ready for

??? How do you guarantee ordering?
Use **sessions**: set `SessionId` (e.g. employee id) on related messages and enable sessions on the queue/subscription. A session is locked to one receiver at a time, so messages are processed FIFO per session while different sessions run in parallel.
???

??? How do you avoid processing duplicates?
Enable duplicate detection with a deterministic `MessageId` for producer retries. In addition, consumers must be idempotent (processed-message table / upsert), because at-least-once delivery can still redeliver after lock expiry.
???

??? A message is larger than 256 KB – what do you do?
Use the **claim-check** pattern: store the payload in Blob Storage, send a message with the blob URI (chapter 14). Or use the Premium tier (up to 100 MB) if justified.
???

??? How do you make "save to DB + publish" atomic?
Transactional outbox: write the event to an outbox table in the same SQL transaction; a background publisher (or Function on a timer / SQL change tracking) sends to Service Bus and marks it sent. Service Bus transactions only span Service Bus entities, not SQL.
???

??? Queue vs. topic?
Queue when exactly one logical consumer type processes each message (commands). Topic when several independent consumers need the same event (integration events like UserCreated), so new consumers subscribe without changing the producer.
???

??? How do you handle DLQ messages?
Alert on DLQ count, inspect the dead-letter reason/description properties, fix the root cause, then resubmit (Service Bus Explorer, a replay Function/Logic App) or discard with an audit record. Never auto-replay blindly in a loop.
???
