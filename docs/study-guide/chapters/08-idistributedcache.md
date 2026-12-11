# IDistributedCache

## Definition

<div class="def" markdown="1">
**`IDistributedCache`** (namespace `Microsoft.Extensions.Caching.Distributed`) is an abstraction over a cache that is **external to the application process** and shared by all instances – Redis, SQL Server, NCache, Cosmos DB, or an in-memory fake for development.
</div>

```csharp
public interface IDistributedCache
{
    byte[]? Get(string key);                 Task<byte[]?> GetAsync(string key, CancellationToken token = default);
    void Set(string key, byte[] value, DistributedCacheEntryOptions options);
    Task SetAsync(string key, byte[] value, DistributedCacheEntryOptions options, CancellationToken token = default);
    void Refresh(string key);                Task RefreshAsync(string key, CancellationToken token = default);
    void Remove(string key);                 Task RemoveAsync(string key, CancellationToken token = default);
}
// extension methods: GetStringAsync, SetStringAsync
```

The interface works with **byte arrays**, so objects must be **serialised** (the project uses `System.Text.Json`).

{{fig:mem_vs_dist|Figure 8.1 – In-memory caches are per instance; a distributed cache is shared by every instance behind the load balancer.}}

## Implementations

| Registration | Store | Package |
|---|---|---|
| `AddDistributedMemoryCache()` | Process memory (dev/test only, not really distributed) | built-in |
| `AddStackExchangeRedisCache(...)` | Redis | `Microsoft.Extensions.Caching.StackExchangeRedis` |
| `AddDistributedSqlServerCache(...)` | SQL Server table | `Microsoft.Extensions.Caching.SqlServer` |
| `AddCosmosCache(...)` | Azure Cosmos DB | `Microsoft.Extensions.Caching.Cosmos` |

## Registration in the project

{{file:Users.API/Program.cs#L86-97}}

- `Configuration` – the StackExchange.Redis connection string (`host:port,password=...,ssl=true,abortConnect=false`).
- `InstanceName` – a prefix added to every key. The key `users_all` is stored in Redis as **`UsersApiusers_all`**. (Use `"UsersApi:"` for a nicer `UsersApi:users_all`.)

Changing caching technology only needs a different registration – handlers and behaviors depend on the interface:

```csharp
// builder.Services.AddDistributedMemoryCache();   // dev without Redis (commented in repo)
builder.Services.AddStackExchangeRedisCache(o => { o.Configuration = "localhost:6379"; o.InstanceName = "UsersApi"; });
```

## Reading and writing objects

```csharp
// write
var json = JsonSerializer.Serialize(users);
await _cache.SetStringAsync("users_all", json, new DistributedCacheEntryOptions
{
    AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(5),
    // SlidingExpiration = TimeSpan.FromMinutes(2)
}, ct);

// read
var cached = await _cache.GetStringAsync("users_all", ct);
var users = cached is null ? null : JsonSerializer.Deserialize<List<User>>(cached);

// remove (invalidate)
await _cache.RemoveAsync("users_all", ct);

// reset the sliding expiration without reading the value
await _cache.RefreshAsync("users_all", ct);
```

A reusable extension makes call sites cleaner:

```csharp
public static class DistributedCacheExtensions
{
    public static async Task<T?> GetAsync<T>(this IDistributedCache c, string key, CancellationToken ct = default)
    {
        var s = await c.GetStringAsync(key, ct);
        return s is null ? default : JsonSerializer.Deserialize<T>(s);
    }

    public static Task SetAsync<T>(this IDistributedCache c, string key, T value, TimeSpan ttl, CancellationToken ct = default) =>
        c.SetStringAsync(key, JsonSerializer.Serialize(value),
            new DistributedCacheEntryOptions { AbsoluteExpirationRelativeToNow = ttl }, ct);
}
```

## How the Redis implementation stores data

`RedisCache` stores each entry as a Redis **HASH** with fields:

| Field | Meaning |
|---|---|
| `data` | the byte[] value (here: the JSON string) |
| `absexp` | absolute expiration in ticks (or -1) |
| `sldexp` | sliding expiration in ticks (or -1) |

…and sets the Redis key TTL accordingly. Inspecting it with `redis-cli`:

```text
127.0.0.1:6379> KEYS UsersApi*
1) "UsersApiusers_all"
127.0.0.1:6379> TYPE UsersApiusers_all
hash
127.0.0.1:6379> HGET UsersApiusers_all data
"[{\"Id\":1,\"Name\":\"Asha Rao\",\"Email\":\"asha.rao@example.com\",...}]"
127.0.0.1:6379> TTL UsersApiusers_all
(integer) 287
```

## IMemoryCache vs. IDistributedCache

| | IMemoryCache | IDistributedCache |
|---|---|---|
| Location | Inside the app process | External server (Redis, SQL…) |
| Shared across instances | No | Yes |
| Survives app restart | No | Yes |
| Stored as | .NET object reference | `byte[]` – needs serialisation |
| Latency | Nanoseconds | ~0.2–1 ms network round trip |
| Max size | Limited by app RAM | Limited by cache server |
| Invalidation | Local only | Global – one `Remove` affects all instances |
| Typical use | Single server, hot reference data, L1 | Web farms, containers, microservices |

<div class="tip" markdown="1">
**Rule of thumb.** If your API runs in more than one container/pod, cache shared *business data* in a distributed cache. Otherwise each instance has its own copy, and an update handled by instance A won't invalidate the copy cached on instance B.
</div>
