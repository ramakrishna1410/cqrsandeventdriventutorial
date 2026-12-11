# Cache-Aside Pattern

## Definition

<div class="def" markdown="1">
**Cache-aside** (also called *lazy loading*) is a caching strategy in which the **application** (not the cache, not the database) is responsible for reading from and writing to the cache. Data is loaded into the cache **only when it is first requested**.
</div>

Algorithm:

1. Look for the key in the cache.
2. **Hit** → return the cached value.
3. **Miss** → load from the database.
4. Store the result in the cache with a TTL.
5. Return the result.
6. On writes: update the database, then **invalidate** (delete) the cache key.

{{fig:cache_aside|Figure 9.1 – Cache-aside read path. Writes update the database and delete the cache key.}}

## Implementation in the project

The pattern is implemented **once**, generically, in `CachingBehavior`, and enabled per query via `ICacheable`:

```csharp
public class GetUsersQuery : IRequest<List<User>>, ICacheable
{
    public string CacheKey => "users_all";
    public int ExpirationMinutes => 5;
}
```

```csharp
// CachingBehavior.Handle (abridged)
if (request is not ICacheable cacheable) return await next();            // not cacheable

var cachedData = await _cache.GetStringAsync(cacheable.CacheKey, ct);    // 1. look up
if (!string.IsNullOrEmpty(cachedData))
    return JsonSerializer.Deserialize<TResponse>(cachedData)!;           // 2. hit

var response = await next();                                             // 3. miss → handler → DB
await _cache.SetStringAsync(cacheable.CacheKey,                          // 4. populate
    JsonSerializer.Serialize(response),
    new DistributedCacheEntryOptions
    { AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(cacheable.ExpirationMinutes) }, ct);
return response;                                                         // 5. return
```

Step 6 (invalidate on write) lives in each command handler: `await _cache.RemoveAsync("users_all", ct);`

## Extending it: caching GetUserById

```csharp
public class GetUserByIdQuery : IRequest<User?>, ICacheable
{
    public int Id { get; set; }
    public string CacheKey => $"user:{Id}";
    public int ExpirationMinutes => 10;
}

// UpdateUserCommandHandler / DeleteUserHandler must now also remove the per-user key:
await _cache.RemoveAsync($"user:{request.Id}", ct);
await _cache.RemoveAsync("users_all", ct);
```

<div class="warn" markdown="1">
**Caching `null`.** With the current behavior a missing user would be cached as the JSON string `"null"` – later reads return `null` from cache for 10 minutes even if the user is created. Either skip caching when `response is null`, or cache "not found" deliberately with a short TTL (*negative caching*) to protect the DB from repeated lookups of non-existent ids.
</div>

## Comparison with other caching strategies

| Strategy | Read | Write | Pros | Cons |
|---|---|---|---|---|
| **Cache-aside** | App checks cache, loads DB on miss | App writes DB, deletes key | Simple; cache holds only requested data; cache outage = slower, not broken | First request after expiry is slow; risk of stale data |
| Read-through | Cache library loads DB on miss | – | App code simpler | Cache needs a DB loader |
| Write-through | – | Write cache + DB synchronously | Cache always fresh | Slower writes; caches data that may never be read |
| Write-behind (write-back) | – | Write cache; DB updated later asynchronously | Very fast writes | Data loss risk if cache fails |
| Refresh-ahead | Cache refreshes hot keys before expiry | – | No miss latency for hot keys | Complexity, wasted refreshes |

## Problems and solutions

| Problem | Description | Solution |
|---|---|---|
| **Cache stampede** (dog-piling) | A hot key expires; hundreds of requests miss simultaneously and all hit the DB | Lock / single-flight (`SemaphoreSlim`, Redis lock), `HybridCache`, early refresh, TTL jitter |
| **Cache penetration** | Requests for keys that never exist always reach the DB | Negative caching, Bloom filter, input validation |
| **Cache avalanche** | Many keys expire at the same moment | Random jitter on TTL, staggered warm-up |
| **Stale data** | Cache not invalidated after write | Delete-on-write, short TTL, event-driven invalidation |
| **Race between write & read** | Reader loads old value from DB, writer deletes key, reader stores old value | Short TTL; delete again after a small delay ("double delete"); versioned keys |
| **Large values** | Serialising big lists is slow | Paging, cache per page, compression |

Single-flight with `SemaphoreSlim` (per instance):

```csharp
private static readonly SemaphoreSlim _lock = new(1, 1);

var cached = await _cache.GetStringAsync(key, ct);
if (cached is null)
{
    await _lock.WaitAsync(ct);
    try
    {
        cached = await _cache.GetStringAsync(key, ct);        // double-check after acquiring
        if (cached is null)
        {
            var data = await next();
            cached = JsonSerializer.Serialize(data);
            var ttl = TimeSpan.FromMinutes(5) + TimeSpan.FromSeconds(Random.Shared.Next(0, 30)); // jitter
            await _cache.SetStringAsync(key, cached,
                new() { AbsoluteExpirationRelativeToNow = ttl }, ct);
        }
    }
    finally { _lock.Release(); }
}
```

## What to cache – checklist

- ✅ Read-heavy, rarely changing data (lists, lookups, profiles, configuration).
- ✅ Expensive computations or aggregations.
- ✅ Results of slow external API calls.
- ❌ Data that must be 100% consistent at every read (account balances during transfer).
- ❌ Per-request unique data with no reuse.
- ❌ Sensitive data without encryption/proper access control on the cache server.
