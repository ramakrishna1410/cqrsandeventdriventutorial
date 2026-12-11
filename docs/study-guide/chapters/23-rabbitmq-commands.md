# RabbitMQ Commands

## Management UI

Open **http://localhost:15672** (user `guest`, password `guest` – only valid from localhost).

| Tab | What to look at |
|---|---|
| Overview | Message rates, totals of Ready / Unacked, node health |
| Connections | `users-api`, `Users.Consumer` connections, client properties |
| Channels | Prefetch, unacked count per channel |
| Exchanges | Default `(AMQP default)`, `amq.direct`, `amq.fanout`, `amq.topic`, custom exchanges |
| Queues | `user-created` – Ready, Unacked, Total, consumers; *Get messages* to peek; *Publish message*; *Purge* |
| Admin | Users, virtual hosts, policies (DLX, TTL, max-length) |

## rabbitmqctl (inside the container)

```bash
docker exec -it rabbitmq bash          # or prefix each command with: docker exec rabbitmq
```

| Command | Description |
|---|---|
| `rabbitmqctl status` | Node status |
| `rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers` | Queue depths – Ready vs. Unacked |
| `rabbitmqctl list_exchanges name type` | Exchanges |
| `rabbitmqctl list_bindings` | Exchange → queue bindings |
| `rabbitmqctl list_connections name user state` | Connections |
| `rabbitmqctl list_channels connection prefetch_count messages_unacknowledged` | Channels |
| `rabbitmqctl list_consumers` | Consumers per queue |
| `rabbitmqctl purge_queue user-created` | Delete all Ready messages |
| `rabbitmqctl delete_queue user-created` | Delete a queue (needed when changing `durable`) |
| `rabbitmqctl add_user app S3cret` | Create user |
| `rabbitmqctl set_user_tags app administrator` | Give management access |
| `rabbitmqctl set_permissions -p / app ".*" ".*" ".*"` | configure/write/read permissions |
| `rabbitmqctl delete_user guest` | Remove default user (production) |
| `rabbitmqctl add_vhost users` / `list_vhosts` | Virtual hosts |
| `rabbitmqctl set_policy DLX "^user-" '{"dead-letter-exchange":"dlx"}' --apply-to queues` | Policy: DLX for matching queues |
| `rabbitmqctl set_policy TTL "^user-" '{"message-ttl":60000}' --apply-to queues` | Message TTL policy |
| `rabbitmq-diagnostics ping` / `check_running` | Health checks |
| `rabbitmq-plugins enable rabbitmq_management` | Enable the UI plugin |
| `rabbitmq-plugins list` | Installed plugins |

## rabbitmqadmin (HTTP API CLI)

```bash
rabbitmqadmin list queues name messages_ready messages_unacknowledged
rabbitmqadmin declare queue name=user-created durable=true
rabbitmqadmin declare exchange name=users.events type=fanout durable=true
rabbitmqadmin declare binding source=users.events destination=user-created
rabbitmqadmin publish exchange=amq.default routing_key=user-created \
  payload='{"UserId":99,"Name":"Test","Email":"t@x.com","Phone":"1","DateOfBirth":"1990-01-01"}'
rabbitmqadmin get queue=user-created count=5 ackmode=ack_requeue_true   # peek without consuming
rabbitmqadmin purge queue name=user-created
rabbitmqadmin delete queue name=user-created
```

Publishing the JSON above while `Users.Consumer` runs is a quick way to test the consumer without calling the API.

## HTTP API with curl

```bash
curl -u guest:guest http://localhost:15672/api/overview
curl -u guest:guest http://localhost:15672/api/queues/%2F/user-created
curl -u guest:guest -X DELETE http://localhost:15672/api/queues/%2F/user-created/contents   # purge
```

## .NET client API cheat-sheet (RabbitMQ.Client 6.x → 7.x)

| Purpose | 6.x (repo) | 7.x |
|---|---|---|
| Connect | `factory.CreateConnection()` | `await factory.CreateConnectionAsync()` |
| Channel | `connection.CreateModel()` → `IModel` | `await connection.CreateChannelAsync()` → `IChannel` |
| Declare queue | `QueueDeclare(...)` | `QueueDeclareAsync(...)` |
| Declare exchange | `ExchangeDeclare(name, type, durable)` | `ExchangeDeclareAsync(...)` |
| Bind | `QueueBind(queue, exchange, key)` | `QueueBindAsync(...)` |
| Publish | `BasicPublish(exchange, key, props, body)` | `BasicPublishAsync(exchange, key, mandatory, props, body)` |
| Consumer | `EventingBasicConsumer.Received` | `AsyncEventingBasicConsumer.ReceivedAsync` |
| Consume | `BasicConsume(queue, autoAck, consumer)` | `BasicConsumeAsync(...)` |
| Ack / Nack | `BasicAck(tag, multiple)` / `BasicNack(tag, multiple, requeue)` | `BasicAckAsync` / `BasicNackAsync` |
| Prefetch | `BasicQos(0, 10, false)` | `BasicQosAsync(0, 10, false)` |
| Confirms | `ConfirmSelect()` + `WaitForConfirmsOrDie()` | `CreateChannelOptions(publisherConfirmationsEnabled: true, …)` |

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `BrokerUnreachableException` | RabbitMQ not running / wrong host or port | `docker ps`, check 5672 mapping, host name |
| `ACCESS_REFUSED` with guest | `guest` only works from localhost | Create a user, or connect via localhost |
| `PRECONDITION_FAILED - inequivalent arg 'durable'` | Queue re-declared with different settings | Delete the queue, declare consistently in producer & consumer |
| Ready keeps growing | Consumer down or too slow | Start/scale consumers, check errors |
| Unacked keeps growing | Consumer never ACKs / stuck | Ensure `BasicAck` on every path, set prefetch |
| Same message processed repeatedly | `Nack(requeue:true)` on a poison message | Dead-letter it after N attempts |
| Messages gone after restart | Non-durable queue / non-persistent messages | `durable: true`, `Persistent = true`, quorum queues |
