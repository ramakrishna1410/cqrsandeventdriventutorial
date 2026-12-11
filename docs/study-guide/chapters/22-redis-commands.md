# Redis Commands

Run `docker exec -it redis redis-cli` (or `redis-cli -h <host> -p 6379 -a <password>`).

## Connection and server

| Command | Description |
|---|---|
| `PING` | Health check → `PONG` |
| `AUTH <password>` | Authenticate |
| `SELECT 1` | Switch logical database (0–15) |
| `INFO` / `INFO memory` / `INFO stats` | Server statistics (hits/misses in `stats`) |
| `DBSIZE` | Number of keys in current DB |
| `CONFIG GET maxmemory` | Read config |
| `CONFIG SET maxmemory-policy allkeys-lru` | Change eviction policy |
| `CLIENT LIST` | Connected clients |
| `MONITOR` | Stream all commands (debug only – heavy) |
| `SLOWLOG GET 10` | Slowest recent commands |
| `FLUSHDB` / `FLUSHALL` | Delete all keys in DB / all DBs (**dangerous**) |
| `SAVE` / `BGSAVE` | Snapshot to disk |

## Keys and expiry

| Command | Description |
|---|---|
| `KEYS pattern` | Find keys (**blocking**, dev only) |
| `SCAN 0 MATCH UsersApi* COUNT 100` | Iterate keys safely |
| `EXISTS key` | 1 if exists |
| `TYPE key` | string / hash / list / set / zset / stream |
| `DEL key [key…]` / `UNLINK key` | Delete (UNLINK = non-blocking) |
| `RENAME key newkey` | Rename |
| `EXPIRE key 60` / `PEXPIRE key 60000` | Set TTL |
| `TTL key` / `PTTL key` | Remaining TTL (-1 none, -2 missing) |
| `PERSIST key` | Remove TTL |
| `OBJECT ENCODING key` | Internal encoding |
| `MEMORY USAGE key` | Bytes used by key |

## Strings

```text
SET user:1 '{"id":1,"name":"Asha"}'      GET user:1
SET user:1 '...' EX 300                   # with TTL
SET lock:job token NX PX 30000            # only if not exists, ms TTL
SETEX otp:42 60 1234                      # set + TTL (seconds)
MSET a 1 b 2                              MGET a b
INCR counter        INCRBY counter 5      DECR counter
APPEND log "line"   STRLEN log
GETDEL key          GETEX key EX 100
```

## Hashes (how IDistributedCache stores entries)

```text
HSET employee:1 name "Asha" email "asha@example.com" phone "+91-98..."
HGET employee:1 name
HGETALL employee:1
HMGET employee:1 name email
HINCRBY employee:1 logins 1
HDEL employee:1 phone
HEXISTS employee:1 email
HKEYS employee:1     HVALS employee:1     HLEN employee:1
HGETALL UsersApiusers_all                 # → data, absexp, sldexp
```

## Lists

```text
LPUSH queue:emails "a@x.com"     RPUSH queue:emails "b@x.com"
LPOP queue:emails                RPOP queue:emails
BRPOP queue:emails 5             # blocking pop with 5s timeout
LRANGE queue:emails 0 -1         LLEN queue:emails
LTRIM recent:users 0 99          # keep last 100
```

## Sets and sorted sets

```text
SADD online:users 1 2 3      SMEMBERS online:users     SISMEMBER online:users 2
SREM online:users 3          SCARD online:users        SINTER a b   SUNION a b

ZADD leaderboard 100 "asha" 80 "ravi"
ZRANGE leaderboard 0 -1 WITHSCORES      ZREVRANGE leaderboard 0 9 WITHSCORES
ZINCRBY leaderboard 5 "ravi"            ZRANK leaderboard "asha"
ZREMRANGEBYSCORE ratelog:1 0 1717000000000   ZCARD ratelog:1
```

## Pub/Sub

```text
SUBSCRIBE users                  PSUBSCRIBE user.*
PUBLISH users "UserCreated:1"    UNSUBSCRIBE users
PUBSUB CHANNELS                  PUBSUB NUMSUB users
```

## Streams

```text
XADD user-events * type UserCreated id 1
XRANGE user-events - +
XGROUP CREATE user-events email-svc $ MKSTREAM
XREADGROUP GROUP email-svc c1 COUNT 10 BLOCK 5000 STREAMS user-events >
XACK user-events email-svc 1717000000000-0
XPENDING user-events email-svc
```

## Transactions and scripting

```text
MULTI
INCR rate:1
EXPIRE rate:1 60
EXEC                                # atomic batch (DISCARD to cancel)

WATCH balance:1                     # optimistic locking with MULTI/EXEC

EVAL "if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) else return 0 end" 1 lock:job token
```

## Project-specific recipes

```text
SCAN 0 MATCH UsersApi* COUNT 100            # see keys created by the API
HGET UsersApiusers_all data                 # cached JSON of GET /api/users
TTL UsersApiusers_all                       # seconds until it expires (≤ 300)
DEL UsersApiusers_all                       # force a cache miss
HGET UsersApirate_limit:LocalUser data      # current request count
DEL UsersApirate_limit:LocalUser            # reset rate limit while testing
INFO stats                                  # keyspace_hits / keyspace_misses → hit ratio
```

## StackExchange.Redis equivalents

| CLI | C# (`IDatabase db = mux.GetDatabase()`) |
|---|---|
| `SET k v EX 60` | `db.StringSetAsync("k", "v", TimeSpan.FromSeconds(60))` |
| `GET k` | `db.StringGetAsync("k")` |
| `INCR k` | `db.StringIncrementAsync("k")` |
| `EXPIRE k 60` | `db.KeyExpireAsync("k", TimeSpan.FromSeconds(60))` |
| `DEL k` | `db.KeyDeleteAsync("k")` |
| `HSET h f v` | `db.HashSetAsync("h", "f", "v")` |
| `ZADD z s m` | `db.SortedSetAddAsync("z", "m", s)` |
| `PUBLISH c m` | `mux.GetSubscriber().PublishAsync(RedisChannel.Literal("c"), "m")` |
| `SET k t NX PX` | `db.LockTakeAsync("k", "t", ttl)` |
| `EVAL` | `db.ScriptEvaluateAsync(script, keys, values)` |
