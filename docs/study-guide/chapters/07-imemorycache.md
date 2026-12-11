# IMemoryCache

## Definition

<div class="def" markdown="1">
**`IMemoryCache`** (namespace `Microsoft.Extensions.Caching.Memory`) is an in-process, in-memory key/value cache. Entries are stored as **live .NET objects** inside the web server's own memory.
</div>

- Fastest possible cache – no network, no serialisation.
- Lost when the process restarts; **not shared** between multiple instances of the API.
- Thread-safe; supports absolute/sliding expiration, priorities, size limits, eviction callbacks.

## Registration

```csharp
builder.Services.AddMemoryCache();                      // commented out in the repo's Program.cs
// optional limits
builder.Services.AddMemoryCache(o => { o.SizeLimit = 1024; o.CompactionPercentage = 0.25; });
```

## The project's first caching implementation

Before switching to Redis, `CachingBehavior` used `IMemoryCache`. The code is kept (commented) in the file:

```csharp
private readonly IMemoryCache _cache;

public async Task<TResponse> Handle(TRequest request,
    RequestHandlerDelegate<TResponse> next, CancellationToken cancellationToken)
{
    if (request is not ICacheable cacheable)
        return await next();

    if (_cache.TryGetValue(cacheable.CacheKey, out TResponse? cachedResponse))
    {
        _logger.LogInformation("Cache Hit: {CacheKey}", cacheable.CacheKey);
        return cachedResponse!;
    }

    _logger.LogInformation("Cache Miss: {CacheKey}", cacheable.CacheKey);
    var response = await next();

    _cache.Set(cacheable.CacheKey, response,
               TimeSpan.FromMinutes(cacheable.ExpirationMinutes));
    return response;
}
```

…and the handlers invalidated with `_cache.Remove("users_all");` (still visible as comments in the command handlers).

## API reference

```csharp
// read
bool found = cache.TryGetValue("users_all", out List<User>? users);
var u = cache.Get<User>("user:5");

// write
cache.Set("user:5", user, TimeSpan.FromMinutes(5));
cache.Set("user:5", user, new MemoryCacheEntryOptions
{
    AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(30),
    SlidingExpiration = TimeSpan.FromMinutes(5),
    Priority = CacheItemPriority.High,
    Size = 1                                   // required when SizeLimit is set
}.RegisterPostEvictionCallback((key, value, reason, state) =>
    Console.WriteLine($"{key} evicted: {reason}")));

// get-or-create (cache-aside in one call)
var list = await cache.GetOrCreateAsync("users_all", async entry =>
{
    entry.AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(5);
    return await db.Users.AsNoTracking().ToListAsync();
});

// remove
cache.Remove("users_all");
```

## Expiration options

| Option | Behaviour |
|---|---|
| `AbsoluteExpiration` | Expires at a fixed date/time |
| `AbsoluteExpirationRelativeToNow` | Expires N minutes after being added, regardless of use |
| `SlidingExpiration` | Expires if not accessed for N minutes; each read resets the timer |
| Both together | Sliding, but never longer than the absolute limit (recommended) |
| Change tokens | `AddExpirationToken(...)` – expire when a file/config/cancellation token changes |

<div class="warn" markdown="1">
**Pitfalls.** (1) The cached object is the *same instance* for all callers – if one caller mutates it, everyone sees the change. Cache immutable objects or copies. (2) Without `SizeLimit` the cache can grow until the process runs out of memory. (3) `GetOrCreate` does not lock – under load several requests may execute the factory at the same time (cache stampede).
</div>

## HybridCache (.NET 9+)

`Microsoft.Extensions.Caching.Hybrid` combines an in-memory L1 with a distributed L2 (e.g. Redis), adds **stampede protection** and tag-based invalidation:

```csharp
builder.Services.AddHybridCache();
var users = await hybridCache.GetOrCreateAsync("users_all",
    async ct => await db.Users.ToListAsync(ct), tags: ["users"]);
await hybridCache.RemoveByTagAsync("users");
```

## When IMemoryCache is the right choice

- Single-instance apps, desktop/worker apps.
- Reference data that is identical everywhere and tolerates being slightly stale (countries, settings).
- As an L1 in front of Redis for very hot keys.

For load-balanced APIs where all instances must see the same data and invalidation must be global, use `IDistributedCache` (next chapter).
