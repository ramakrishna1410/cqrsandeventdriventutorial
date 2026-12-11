# Interview Questions and Answers

Short, interview-ready answers. Where possible each answer points to code in the sample project so you can say *"in my project I did…"*.

## Architecture and service layer

??? 1. What is the difference between layered, clean and vertical-slice architecture?
Layered splits code horizontally (UI → business → data) and upper layers depend on lower ones. Clean/Onion puts the domain at the centre with dependencies pointing inward; infrastructure implements interfaces defined by inner layers. Vertical slice organises code by feature/use case, each slice containing everything it needs. My project uses vertical slices (`Features/Users/Commands/CreateUser`) inside a single API.
???

??? 2. What problems does a classic service layer have as an app grows?
Service classes become large ("god services"), have many dependencies, mix reads and writes, and repeat cross-cutting code like logging, validation and caching in every method.
???

??? 3. Scoped vs. transient vs. singleton – where did you use each?
`AppDBContext` and the rate-limit service are scoped (per request); pipeline behaviors are transient; `RabbitMqPublisher` and the Redis cache are singletons. Never inject a scoped service into a singleton (captive dependency).
???

## CQRS

??? 4. Explain CQRS in one minute.
Separate the operations that change state (commands) from those that read state (queries), each with its own model and handler. That lets you optimise, secure and scale them independently – e.g. caching only queries. It can go further with a separate read database updated from events, at the cost of eventual consistency.
???

??? 5. Is CQRS always used with Event Sourcing or two databases?
No. Both are optional. My project uses one SQL Server database with separate command and query handlers plus a Redis cache for reads.
???

??? 6. Should commands return data?
Pure CQRS says no. In practice returning the new Id or created resource is accepted – my `CreateUserCommand` returns the `User` so the controller can return 201 with a Location header.
???

??? 7. What are the downsides of CQRS?
More types and files, indirection that makes navigation harder, a learning curve, and – if you separate stores – eventual consistency and synchronisation complexity. Not worth it for trivial CRUD.
???

## MediatR

??? 8. What is MediatR and what pattern does it implement?
An in-process implementation of the Mediator pattern. Senders depend only on `IMediator`/`ISender`; MediatR resolves the right handler from DI and runs it through a pipeline of behaviors.
???

??? 9. Difference between IRequest and INotification?
`IRequest<T>` has exactly one handler, is dispatched with `Send` and returns a response. `INotification` can have zero or many handlers, is dispatched with `Publish` and returns nothing.
???

??? 10. What happens if there are two handlers for one IRequest?
The container resolves one of them (typically the last registered), so behavior becomes unpredictable – a design error. With zero handlers `Send` throws `InvalidOperationException`.
???

??? 11. How are handlers registered?
By assembly scanning: `AddMediatR(cfg => cfg.RegisterServicesFromAssembly(typeof(Program).Assembly))` registers all handlers, pre/post processors and `IMediator`. Pipeline behaviors must be registered explicitly.
???

??? 12. Does Publish go through pipeline behaviors?
No, `IPipelineBehavior` wraps only requests sent with `Send`. Notification handlers run via the configured `INotificationPublisher` (sequential by default, or `TaskWhenAllPublisher` for parallel).
???

??? 13. Is MediatR free?
Versions up to 12.x are Apache-2.0. Since v13 it uses a commercial licence with a free community tier; without a key it logs a warning. Alternatives: a hand-written dispatcher, Wolverine, Mediator (source-generated), Brighter.
???

## Pipeline behaviors

??? 14. What is a pipeline behavior?
A generic wrapper around every MediatR request, similar to middleware, implementing `IPipelineBehavior<TRequest,TResponse>`. It can run code before/after the handler, short-circuit, or catch exceptions. I implemented logging, validation, exception, performance and caching behaviors.
???

??? 15. How is the execution order determined?
By DI registration order: the first registered behavior is the outermost. In my project: Exception → Logging → Validator → Caching → Performance → Handler.
???

??? 16. What does next() do and what if you don't call it?
`next` is a delegate that invokes the rest of the pipeline and eventually the handler. Not calling it short-circuits – used by my CachingBehavior on a cache hit. Calling it twice runs the handler twice.
???

??? 17. Why is ExceptionBehavior registered first?
Being outermost, its `try/catch` around `await next()` sees exceptions from all inner behaviors and the handler. It logs and rethrows with `throw;` to keep the stack trace.
???

??? 18. Why does PerformanceBehavior not log cache hits in your project?
It's innermost, after CachingBehavior. On a hit CachingBehavior returns without calling `next()`, so PerformanceBehavior never executes. Register it first to measure end-to-end time.
???

??? 19. How do you apply a behavior only to some requests?
Check a marker interface inside the behavior (`request is ICacheable`), use a generic constraint (`where TRequest : ICacheable`), or register a closed generic for a specific request type.
???

## FluentValidation

??? 20. Why FluentValidation over DataAnnotations?
Rules are in separate testable classes, support complex/conditional/async rules, and can run anywhere – including the MediatR pipeline, so validation happens for every caller, not only MVC controllers.
???

??? 21. How did you integrate validation with MediatR?
`AddValidatorsFromAssemblyContaining<CreateUserCommandValidator>()` registers validators; `ValidatorBehavior` gets `IEnumerable<IValidator<TRequest>>`, runs them with `Task.WhenAll`, aggregates failures and throws `ValidationException` before the handler runs.
???

??? 22. How do you return 400 instead of 500 for validation errors?
Map `ValidationException` in a global `IExceptionHandler` (or middleware) to a `ValidationProblemDetails` with status 400.
???

## Caching and Redis

??? 23. IMemoryCache vs. IDistributedCache?
`IMemoryCache` keeps objects in the process – fastest, but per-instance and lost on restart. `IDistributedCache` stores serialised bytes in an external store like Redis, shared by all instances and surviving restarts. I started with IMemoryCache and moved to Redis to support multiple instances.
???

??? 24. Explain the cache-aside pattern.
The app checks the cache; on a miss it loads from the DB and stores the result with a TTL; on writes it updates the DB and deletes the cache key. In my project `CachingBehavior` does the read side for `ICacheable` queries and command handlers call `RemoveAsync("users_all")`.
???

??? 25. Why delete the cache key after a write instead of updating it?
Deleting is simple and idempotent and avoids races and duplicated query logic; the next read rebuilds from the source of truth. Delete after the DB commit, not before.
???

??? 26. Absolute vs. sliding expiration?
Absolute expires at a fixed time regardless of use; sliding expires after a period of inactivity and resets on each access. Combine sliding with an absolute cap so hot entries can't live forever.
???

??? 27. What is a cache stampede and how do you prevent it?
When a popular key expires, many concurrent requests miss and all hit the DB. Prevent with locking/single-flight, `HybridCache`, early refresh, and TTL jitter.
???

??? 28. Why is Redis fast?
In-memory data, efficient data structures, single-threaded command execution (no locks), I/O multiplexing, and a simple protocol (RESP).
???

??? 29. How do you implement rate limiting with Redis?
Fixed window: `INCR rate:{client}` and set `EXPIRE` when the count is 1; reject when above the limit. Sliding log: sorted set of timestamps trimmed with `ZREMRANGEBYSCORE`, done atomically in Lua. My project's version uses GET+SET, which is not atomic – I'd switch to INCR.
???

??? 30. How do you implement a distributed lock in Redis?
`SET key token NX PX ttl` to acquire; release with a Lua script that deletes only if the value equals my token. Always use an expiry. For multi-master safety use Redlock; for critical correctness add fencing tokens.
???

??? 31. Redis Pub/Sub vs. RabbitMQ?
Pub/Sub is fire-and-forget: no persistence, no ACK, subscribers offline miss messages – good for cache invalidation broadcasts. RabbitMQ persists messages in queues with acknowledgements, retries and DLQs – good for business events.
???

??? 32. What eviction policy would you use for a cache?
`allkeys-lru` (or `allkeys-lfu`) with `maxmemory` set, so Redis evicts least-recently/frequently used keys instead of failing writes.
???

## Events and RabbitMQ

??? 33. Domain event vs. integration event?
A domain event is in-process within one bounded context (MediatR `INotification`, e.g. `UserCreatedEvent`). An integration event crosses service boundaries through a broker as a versioned contract (e.g. `UserCreatedMessage` over RabbitMQ to `Users.Consumer`).
???

??? 34. Explain exchanges, queues and bindings.
Producers publish to an exchange with a routing key; bindings define which queues receive which keys; consumers read from queues. Exchange types: direct, fanout, topic, headers. My project uses the default exchange, which routes by queue name.
???

??? 35. What is the difference between Ready and Unacked?
Ready messages wait in the queue; Unacked messages were delivered to a consumer that hasn't acknowledged them yet. If the consumer dies, unacked messages go back to Ready.
???

??? 36. Why use manual ACK?
With `autoAck: true` a message is removed as soon as it's delivered, so a crash during processing loses it. With manual ack (`autoAck: false` + `BasicAck` after success, as in my Worker) the message is redelivered if processing fails.
???

??? 37. When would you Nack with requeue = false?
For poison messages that can never succeed (invalid format, business rule violation). With a dead-letter exchange they move to a DLQ for inspection instead of looping forever.
???

??? 38. How do you make sure messages survive a broker restart?
Declare the queue `durable: true`, publish with `Persistent = true`, use publisher confirms, and ideally use quorum queues for replication.
???

??? 39. What is prefetch (QoS)?
`BasicQos(prefetchCount: n)` limits how many unacked messages a consumer can have at once, giving fair dispatch across competing consumers and protecting a consumer from overload.
???

??? 40. How do you handle duplicate messages?
Assume at-least-once delivery and make consumers idempotent: store processed MessageIds, use upserts, or design operations that are naturally idempotent.
???

??? 41. What is the dual-write problem and the Outbox pattern?
Writing to the DB and publishing to the broker are two separate operations; one can fail. Outbox: save the message in an outbox table in the same DB transaction as the business data, and have a background process publish it and mark it sent.
???

??? 42. How do you share message contracts between services?
A versioned contracts library/NuGet package, or schema documentation (JSON Schema/AsyncAPI). Evolve additively, include MessageId/CorrelationId/timestamp, never expose entities.
???

## Distributed systems and DDD

??? 43. Explain the CAP theorem.
During a network partition a distributed system must choose between consistency (refuse/ block) and availability (answer, maybe stale). Partition tolerance is not optional in real networks.
???

??? 44. What is eventual consistency? Give an example from your project.
Replicas/derived data converge over time rather than instantly. The Redis-cached user list may lag the database until invalidation or TTL; the consumer processes `UserCreated` slightly after the API responds.
???

??? 45. Name resilience patterns you'd use.
Timeouts, retries with exponential backoff and jitter, circuit breaker, bulkhead, fallback to cache, idempotency, outbox/inbox, DLQs, health checks.
???

??? 46. Entity vs. value object?
An entity has an identity that persists through changes (Employee #5). A value object has no identity, is immutable and compared by value (Email, Phone, Money).
???

??? 47. What is an aggregate root?
The single entry point of a cluster of objects that must stay consistent together. External code references only the root, all changes go through its methods, and one transaction modifies one aggregate.
???

??? 48. What is a bounded context?
A boundary where a particular model and its language apply consistently. "User" for authentication and "Employee" for HR can be different models in different contexts.
???

## Project-specific / scenario questions

??? 49. Walk me through what happens when POST /api/users is called.
Model binding creates `CreateUserCommand` → `IMediator.Send` → Exception, Logging, Validator (FluentValidation), Caching (skipped), Performance behaviors → `CreateUserCommandHandler` saves via EF Core, publishes `UserCreatedMessage` to RabbitMQ, removes `users_all` from Redis → returns `User` → controller returns 201 with Location. Separately the Worker consumes the message and ACKs it.
???

??? 50. What would you improve in this project for production?
Map exceptions to proper status codes (400/404); fix the non-atomic rate limiter and use a real client id; reuse a single RabbitMQ connection, durable queues, persistent messages, publisher confirms; Outbox for reliable publishing; DLQ and error handling in the consumer; shared contracts library; move secrets (JWT key, connection strings) to user-secrets/Key Vault; enable `[Authorize]`; use `DateOnly` and length limits plus a unique index on email; add health checks, OpenTelemetry, and tests.
???

??? 51. A user updated their email but GET /api/users still shows the old one. How do you debug?
Check that the update handler ran and committed, that it deleted the right key (with the instance prefix: `UsersApiusers_all`), check `TTL` and contents in `redis-cli`, check if another instance has a local memory cache, check for a read-after-delete race, and check logs for Cache Hit/Miss.
???

??? 52. RabbitMQ is down. What happens to POST /api/users in the current code and how would you fix it?
The user is saved, then `PublishUserCreated` throws `BrokerUnreachableException`, so the API returns 500 although the user exists, and the event is lost. Fix with the Outbox pattern (or at least catch, log and retry asynchronously), plus health checks and alerts.
???

??? 53. How would you scale this API to 5 instances?
It's already stateless with a shared Redis cache. Make the rate limiter atomic/global, keep JWT validation stateless, scale consumers as competing consumers on the same queue, use connection pooling for SQL, and add a load balancer with health checks.
???
