# Cache Invalidation

> "There are only two hard things in Computer Science: cache invalidation and naming things." — Phil Karlton

## Definition

<div class="def" markdown="1">
**Cache invalidation** is the process of removing or updating cached entries when the underlying source data changes, so that clients do not keep receiving stale data.
</div>

## Invalidation in this project

Every command that changes users removes the list key **after** the database commit:

{{fig:invalidation|Figure 10.1 – Write → commit → delete key → next read repopulates the cache.}}

```csharp
// CreateUserCommandHandler, UpdateUserCommandHandler, DeleteUserHandler
await _context.SaveChangesAsync(cancellationToken);   // 1. commit to SQL first
await _cache.RemoveAsync("users_all", cancellationToken);   // 2. then invalidate
```

Why *delete* rather than *update* the cache? Deleting is idempotent and simple; the next read rebuilds the value from the source of truth. Updating the cached list in place requires duplicating the query logic and is prone to races.

Why *after* the commit? If you delete first, a concurrent reader may reload the **old** row from the database and put it back into the cache before your commit finishes.

## Invalidation strategies

| Strategy | How | Pros | Cons |
|---|---|---|---|
| **Time-based (TTL)** | Entry expires after N minutes | Zero code; bounds staleness | Stale until expiry |
| **Explicit delete on write** | `RemoveAsync(key)` in command handlers (this repo) | Fresh immediately | Must know every affected key |
| **Write-through update** | Write new value to cache on write | No miss after write | Logic duplication, races |
| **Event-driven** | Publish `UserUpdated`; a subscriber deletes keys (Redis Pub/Sub, RabbitMQ) | Decoupled; works across services | Asynchronous – small window of staleness |
| **Versioned keys** | Key includes a version: `users:v42`; bump version on write | No delete needed; atomic switch | Old versions linger until TTL |
| **Tag-based** | Group keys by tag (`users`) and evict the tag (`HybridCache.RemoveByTagAsync`) | Easy to evict related keys | Needs library support |

## Centralising invalidation with a pipeline behavior

Instead of hard-coding `"users_all"` in three handlers, mark commands with the keys they invalidate:

```csharp
public interface IInvalidatesCache
{
    IEnumerable<string> CacheKeysToInvalidate { get; }
}

public class UpdateUserCommand : IRequest<User>, IInvalidatesCache
{
    public int Id { get; set; }
    /* Name, Email, Phone, DateOfBirth … */
    public IEnumerable<string> CacheKeysToInvalidate => ["users_all", $"user:{Id}"];
}

public class CacheInvalidationBehavior<TReq, TRes>(IDistributedCache cache)
    : IPipelineBehavior<TReq, TRes> where TReq : notnull
{
    public async Task<TRes> Handle(TReq request, RequestHandlerDelegate<TRes> next, CancellationToken ct)
    {
        var response = await next();                       // handler commits first
        if (request is IInvalidatesCache inv)
            foreach (var key in inv.CacheKeysToInvalidate)
                await cache.RemoveAsync(key, ct);
        return response;
    }
}
```

## Event-driven invalidation across services

When another service caches *your* data (e.g. an Orders service caching user names), it cannot call your `RemoveAsync`. Publish an integration event instead:

```text
Users.API  --UserUpdated(UserId=5)-->  RabbitMQ  -->  Orders.API consumer
                                                      └─ cache.RemoveAsync("user:5")
```

Or with Redis Pub/Sub for cheap fan-out to all instances' local L1 caches (chapter 11).

## Pitfalls checklist

- Forgetting one write path (e.g. a bulk import or a direct SQL script) → stale cache. Keep TTL as a safety net.
- Deleting keys with `KEYS pattern*` in production — `KEYS` blocks Redis. Use `SCAN`, or keep a set of related keys, or use tags/versioned keys.
- Invalidating inside a DB transaction that later rolls back → harmless (just a miss), but updating the cache inside a rolled-back transaction is **not** harmless.
- In the repo, `Update`/`Delete` don't need to invalidate `user:{id}` today only because `GetUserByIdQuery` is not cached. Add it as soon as you cache that query.
