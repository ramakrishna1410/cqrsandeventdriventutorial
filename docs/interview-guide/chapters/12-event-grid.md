# Azure Event Grid (and Event Hubs)

## Event Grid

<div class="def" markdown="1">
**Azure Event Grid** is a fully managed, **push-based event routing** service. Event **sources** (Azure services or your apps via custom topics) publish events to **topics**. **Event subscriptions** filter them and push them to **handlers** (Functions, Logic Apps, Service Bus, Event Hubs, Storage queues, webhooks), with retries and dead-lettering.
</div>

{{fig:eventgrid|Figure 12.1 – Sources publish; Event Grid filters and pushes to many handler types.}}

| Concept | Meaning |
|---|---|
| System topic | Events from Azure resources (Blob Storage, Resource groups, Key Vault, Service Bus, ACR…) |
| Custom topic | Your application publishes its own events (`Contoso.Users.UserCreated`) |
| Domain | Many topics under one endpoint (multi-tenant SaaS) |
| Namespace (MQTT + pull delivery) | Newer model: MQTT broker and pull-based queues |
| Event subscription | Filter (event type, subject begins/ends with, advanced filters on data) + handler + retry policy + dead-letter blob container |
| Schemas | **CloudEvents 1.0** (CNCF standard, recommended) or Event Grid schema |
| Delivery | At-least-once, exponential retry up to 24 h, then dead-letter |
| Security | Entra ID / managed identity publishing, webhook validation handshake, private endpoints |

## Publishing UserCreated as a CloudEvent

```csharp
// Azure.Messaging.EventGrid
var client = new EventGridPublisherClient(new Uri(cfg["EventGrid:TopicEndpoint"]!), new DefaultAzureCredential());

var evt = new CloudEvent(
    source: "/contoso/users-api",
    type: "Contoso.Users.UserCreated.v1",
    jsonSerializableData: new { user.Id, user.Name, user.Email })
{
    Subject = $"users/{user.Id}",
    Id = Guid.NewGuid().ToString()
};
await client.SendEventAsync(evt, ct);
```

Resulting payload:

```json
{
  "specversion": "1.0",
  "type": "Contoso.Users.UserCreated.v1",
  "source": "/contoso/users-api",
  "subject": "users/42",
  "id": "8c1d6c44-7f4e-4b5b-9c8e-1d3c8c3c2a10",
  "time": "2026-12-18T09:15:00Z",
  "datacontenttype": "application/json",
  "data": { "id": 42, "name": "Asha Rao", "email": "asha.rao@example.com" }
}
```

## Handling events

```csharp
[Function("OnUserCreated")]
public void Run([EventGridTrigger] CloudEvent e, ILogger<OnUserCreated> log)
{
    var data = e.Data!.ToObjectFromJson<UserCreatedData>();
    log.LogInformation("{Type} for {Subject}: {Email}", e.Type, e.Subject, data!.Email);
}
```

Webhook handlers must answer the **validation handshake** (`Microsoft.EventGrid.SubscriptionValidationEvent` → echo `validationCode`, or the CloudEvents `OPTIONS` abuse-protection request with `WebHook-Allowed-Origin`), which proves you own the endpoint.

## Classic integration scenario: file-based employee import

```text
HR system drops employees.csv → Blob container "imports"
  → Event Grid system topic: Microsoft.Storage.BlobCreated (filter: subject ends with .csv)
    → Service Bus queue "imports"        (buffer + retry + DLQ)
      → Function: parse CSV, send CreateUserCommand per row via MediatR (or a bulk command)
        → Users DB, then UserCreated events → Service Bus topic
```

Why route Event Grid → Service Bus instead of straight to a Function? Event Grid retries for 24 h but doesn't hold work for slow consumers, and you get peek-lock, DLQ, sessions and backpressure from Service Bus.

## Event Hubs in one page

| | Event Hubs |
|---|---|
| Model | Partitioned, append-only log; consumers track their own position (checkpoints in Blob) |
| Use | Telemetry, clickstream, logs, CDC streams, IoT ingestion, Kafka-compatible endpoint |
| Ordering | Per partition (partition key) |
| Replay | Yes, within retention (1–90 days; Capture to Blob/ADLS for longer) |
| Consumers | Consumer groups; `EventProcessorClient`; Functions Event Hubs trigger; Stream Analytics; Fabric |

```csharp
await using var producer = new EventHubProducerClient(fqdn, "user-activity", new DefaultAzureCredential());
using EventDataBatch batch = await producer.CreateBatchAsync(new CreateBatchOptions { PartitionKey = userId.ToString() });
batch.TryAdd(new EventData(BinaryData.FromObjectAsJson(new { userId, action = "Login", at = DateTime.UtcNow })));
await producer.SendAsync(batch);
```

## Event Grid vs. Service Bus vs. Event Hubs – interview answer

> "Event Grid is for **reacting** to discrete events with push delivery and massive fan-out, e.g. a blob was uploaded or a user was created and five systems want to know. Service Bus is for **high-value messages** that must be processed reliably, with ordering, transactions and dead-lettering, e.g. 'create the payroll record'. Event Hubs is for **streams** of telemetry where you need partitions and replay. I often combine them: Event Grid notifications land in a Service Bus queue for reliable processing, and telemetry goes to Event Hubs."
