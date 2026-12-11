# Redis

## What is Redis?

<div class="def" markdown="1">
**Redis** (REmote DIctionary Server) is an open-source, in-memory **data-structure store** used as a cache, database, message broker and streaming engine. It keeps data in RAM, is single-threaded for command execution (so every command is atomic), and answers in sub-millisecond time.
</div>

| Data type | Example use | Key commands |
|---|---|---|
| String | Cached JSON, counters | `SET`, `GET`, `INCR`, `EXPIRE` |
| Hash | Object fields; how `IDistributedCache` stores entries | `HSET`, `HGET`, `HGETALL` |
| List | Queues, recent items | `LPUSH`, `RPOP`, `LRANGE` |
| Set | Unique tags, online users | `SADD`, `SMEMBERS`, `SISMEMBER` |
| Sorted set | Leaderboards, sliding-window rate limit | `ZADD`, `ZRANGE`, `ZREMRANGEBYSCORE` |
| Stream | Persistent event log with consumer groups | `XADD`, `XREADGROUP`, `XACK` |
| Pub/Sub | Fire-and-forget broadcast | `PUBLISH`, `SUBSCRIBE` |

Persistence options: **RDB** snapshots (`save 60 1000`), **AOF** append-only file (`appendonly yes`), or both. High availability: **Replication**, **Sentinel** (automatic failover), **Cluster** (sharding over 16 384 hash slots).

<div class="tip" markdown="1">
**Licence note.** Redis 7.4+ moved to source-available licences (Redis 8 adds AGPLv3 as an option). **Valkey** (Linux Foundation) is a fully open-source, protocol-compatible fork; StackExchange.Redis works with both.
</div>

## Installation

**Docker (recommended, any OS)** – see next section.

**Windows** – Redis has no native Windows build. Use Docker Desktop, WSL2 (`sudo apt install redis-server` inside Ubuntu), or Memurai (Redis-compatible Windows service).

**Ubuntu / Debian**

```bash
sudo apt update
sudo apt install redis-server
sudo systemctl enable --now redis-server
redis-cli ping          # PONG
```

**macOS**

```bash
brew install redis
brew services start redis
```

**.NET client packages**

```bash
dotnet add package Microsoft.Extensions.Caching.StackExchangeRedis   # IDistributedCache (used in repo)
dotnet add package StackExchange.Redis                               # full Redis API (locks, pub/sub, INCR)
```

## Docker setup

```bash
# plain Redis on the default port – what the project expects (localhost:6379)
docker run -d --name redis -p 6379:6379 redis:7

# with persistence and a password
docker run -d --name redis -p 6379:6379 -v redis-data:/data \
  redis:7 redis-server --appendonly yes --requirepass "S3cret!"

# Redis Stack = Redis + RedisInsight GUI on http://localhost:8001
docker run -d --name redis-stack -p 6379:6379 -p 8001:8001 redis/redis-stack:latest

# open the CLI inside the container
docker exec -it redis redis-cli
```

`docker-compose.yml` for the whole sample system:

```yaml
services:
  redis:
    image: redis:7
    ports: ["6379:6379"]
    command: ["redis-server", "--appendonly", "yes"]
    volumes: ["redis-data:/data"]
  rabbitmq:
    image: rabbitmq:3-management
    ports: ["5672:5672", "15672:15672"]
  sqlserver:
    image: mcr.microsoft.com/mssql/server:2022-latest
    environment:
      ACCEPT_EULA: "Y"
      MSSQL_SA_PASSWORD: "Your_strong_Passw0rd"
    ports: ["1433:1433"]
volumes:
  redis-data:
```

With password: `options.Configuration = "localhost:6379,password=S3cret!,abortConnect=false";`

## CLI commands (essentials)

```text
redis-cli -h localhost -p 6379        # connect  (add -a <password> if needed)
PING                                  # PONG
SET greeting "hello"                  # OK
GET greeting                          # "hello"
SET otp:42 1234 EX 60                 # value with 60s TTL
SETNX lock:job 1                      # set only if not exists
INCR rate_limit:LocalUser             # atomic counter
DEL greeting
EXISTS greeting                       # 0
KEYS UsersApi*                        # dev only – blocks the server on big DBs
SCAN 0 MATCH UsersApi* COUNT 100      # production-safe iteration
TYPE UsersApiusers_all                # hash
HGETALL UsersApiusers_all             # data / absexp / sldexp fields
DBSIZE
FLUSHDB                               # delete all keys in current DB (careful!)
INFO memory
MONITOR                               # live stream of every command (debug only)
```

Full cheat-sheet in chapter 22.

## TTL (Time To Live)

Every key may have an expiry. Redis removes expired keys lazily (on access) and actively (sampling in the background).

```text
SET session:abc "data" EX 300     # expire in 300 s   (PX = milliseconds)
EXPIRE session:abc 600            # change TTL
TTL session:abc                   # seconds left;  -1 = no expiry, -2 = key does not exist
PTTL session:abc                  # milliseconds left
PERSIST session:abc               # remove expiry
EXPIREAT session:abc 1798761600   # expire at a Unix timestamp
SET session:abc "new" KEEPTTL     # overwrite value, keep existing TTL
```

In .NET through `IDistributedCache` the TTL comes from `DistributedCacheEntryOptions`; with StackExchange.Redis directly: `db.StringSetAsync(key, value, TimeSpan.FromMinutes(5))`.

**Eviction policies** (when `maxmemory` is reached): `noeviction` (default – writes fail), `allkeys-lru` (best for pure caches), `volatile-lru`, `allkeys-lfu`, `volatile-ttl`, `allkeys-random`…

## Absolute expiration

The entry expires at a **fixed point in time**, no matter how often it is read.

```csharp
new DistributedCacheEntryOptions
{
    AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(5)       // used by CachingBehavior & RateLimitServce
    // or AbsoluteExpiration = DateTimeOffset.UtcNow.Date.AddDays(1)  // midnight
};
```

Use when data must be refreshed periodically regardless of popularity (prices, lists that change).

## Sliding expiration

The entry expires if it is **not accessed** for the given period. Every `Get`/`Refresh` pushes the expiry forward.

```csharp
new DistributedCacheEntryOptions
{
    SlidingExpiration = TimeSpan.FromMinutes(2),
    AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(1)   // cap: never older than 1 hour
};
```

| | Absolute | Sliding |
|---|---|---|
| Expires | At a fixed time | After N idle minutes |
| Popular keys | Still refreshed periodically | May live forever (stale!) unless capped |
| Typical use | Product lists, reports | Sessions, user carts, tokens |
| Recommendation | Default for data caches | Always combine with an absolute cap |

With the Redis provider, a sliding read costs an extra round trip to update the TTL (`RefreshAsync` semantics).

## Rate limiting with Redis

The project limits `GET /api/users` to **10 requests per 60 seconds**:

{{file:Users.API/RateLimitServce.cs}}

{{fig:rate_limit|Figure 11.1 – Counter per client stored in Redis; over the limit the controller returns 429.}}

<div class="warn" markdown="1">
**Two subtle problems in this implementation (good interview discussion):**

1. **Race condition** – `GET` then `SET` is not atomic. Two concurrent requests can both read `9` and both write `10`, letting extra requests through.
2. **Window keeps moving** – every allowed request re-sets the TTL to 60 s, so a steady client never gets its counter reset (the window is not fixed). Also the client id is hard-coded as `"LocalUser"`, so all callers share one bucket.
</div>

### Atomic fixed-window limiter with StackExchange.Redis

```csharp
public class RedisRateLimitService(IConnectionMultiplexer redis) : IRateLimitService
{
    public async Task<bool> IsRequestAllowedAsync(string clientId, int maxRequests, int windowSeconds)
    {
        var db = redis.GetDatabase();
        var key = $"rate_limit:{clientId}";
        var count = await db.StringIncrementAsync(key);          // atomic INCR
        if (count == 1)
            await db.KeyExpireAsync(key, TimeSpan.FromSeconds(windowSeconds)); // start window once
        return count <= maxRequests;
    }
}
// Program.cs
builder.Services.AddSingleton<IConnectionMultiplexer>(_ => ConnectionMultiplexer.Connect("localhost:6379"));
// Controller: use a real client id, e.g. User.Identity?.Name ?? HttpContext.Connection.RemoteIpAddress?.ToString()
```

### Sliding-window log with a sorted set (Lua for atomicity)

```lua
-- KEYS[1]=key  ARGV[1]=now(ms)  ARGV[2]=window(ms)  ARGV[3]=limit
redis.call('ZREMRANGEBYSCORE', KEYS[1], 0, ARGV[1] - ARGV[2])
local n = redis.call('ZCARD', KEYS[1])
if n < tonumber(ARGV[3]) then
  redis.call('ZADD', KEYS[1], ARGV[1], ARGV[1])
  redis.call('PEXPIRE', KEYS[1], ARGV[2])
  return 1
end
return 0
```

| Algorithm | Idea | Accuracy | Memory |
|---|---|---|---|
| Fixed window | Counter per time window | Bursts at window edges | 1 key |
| Sliding log | Timestamp of every request | Exact | O(requests) |
| Sliding window counter | Weighted current + previous window | Good approximation | 2 keys |
| Token bucket | Tokens refill at rate r, capacity b | Allows controlled bursts | 2 fields |
| Leaky bucket | Queue drains at constant rate | Smooth output | queue |

For a single API, ASP.NET Core's built-in `AddRateLimiter` (fixed/sliding/token bucket/concurrency) is in-memory per instance; Redis is needed when the limit must be **global across instances**.

## Distributed locks

When several instances must ensure that **only one** performs a task (process a payment, run a nightly job), use a lock stored in Redis.

{{fig:redis_lock|Figure 11.2 – SET NX PX acquires the lock atomically; release only if you still own it.}}

```text
SET lock:job1 <unique-token> NX PX 30000     # NX = only if absent, PX = auto-expire (avoid deadlock)
```

Release safely with Lua (never delete someone else's lock):

```lua
if redis.call("GET", KEYS[1]) == ARGV[1] then return redis.call("DEL", KEYS[1]) else return 0 end
```

C# with StackExchange.Redis built-ins:

```csharp
var db = redis.GetDatabase();
var token = Guid.NewGuid().ToString();
if (await db.LockTakeAsync("lock:monthly-report", token, TimeSpan.FromSeconds(30)))
{
    try { await GenerateReportAsync(); }
    finally { await db.LockReleaseAsync("lock:monthly-report", token); }
}
else
{
    // someone else holds the lock – skip or retry later
}
```

Rules: always set an expiry; use a unique token per owner; keep the critical section shorter than the TTL (or extend it with `LockExtendAsync`); for stronger guarantees across independent Redis masters use the **Redlock** algorithm (`RedLock.net`); for correctness-critical work also use **fencing tokens** or DB constraints, because a paused process may still think it owns an expired lock.

## Pub/Sub

Redis Pub/Sub broadcasts messages to all **currently connected** subscribers of a channel. Messages are **not stored** – if no one is listening, they are lost.

{{fig:pubsub|Figure 11.3 – One PUBLISH, every subscriber receives a copy.}}

CLI demo (two terminals):

```text
# terminal 1                       # terminal 2
SUBSCRIBE users                    PUBLISH users "UserUpdated:5"
PSUBSCRIBE user.*                  (integer) 1   <- number of receivers
```

C#:

```csharp
var sub = redis.GetSubscriber();

// subscriber (e.g. every API instance clears its local L1 cache)
await sub.SubscribeAsync(RedisChannel.Literal("cache-invalidation"), (channel, key) =>
{
    memoryCache.Remove(key!);
});

// publisher (in UpdateUserCommandHandler)
await sub.PublishAsync(RedisChannel.Literal("cache-invalidation"), "users_all");
```

| Redis Pub/Sub | Redis Streams | RabbitMQ |
|---|---|---|
| Fire-and-forget, no persistence | Persistent log, consumer groups, ACK | Persistent queues, ACK/NACK, routing, DLQ |
| At-most-once | At-least-once | At-least-once |
| Cache invalidation, live notifications | Lightweight event processing | Business-critical integration events |
