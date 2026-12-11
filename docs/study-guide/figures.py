"""All architecture diagrams used in the guide, keyed by name.
Chapters reference them as {{fig:name|caption}}."""
from diagrams import flow, sequence

FIGS = {}


def fig(name):
    def deco(fn):
        FIGS[name] = fn
        return fn
    return deco


@fig("layers")
def _():
    nodes = {
        "p": (150, 20, 500, 56, "Presentation Layer\nControllers, Minimal APIs, DTOs", "api"),
        "a": (150, 126, 500, 56, "Application Layer\nCommands, Queries, Handlers, Behaviors, Validators", "mediator"),
        "d": (150, 232, 500, 56, "Domain Layer\nEntities, Value Objects, Aggregates, Domain Events", "handler"),
        "i": (150, 338, 500, 56, "Infrastructure Layer\nEF Core DbContext, Redis, RabbitMQ, Email, Files", "plain"),
    }
    edges = [("p", "a", "depends on", {"dx": 50, "dy": 0}), ("a", "d", "depends on", {"dx": 50, "dy": 0}),
             ("i", "d", "implements interfaces of", {"dashed": True, "dx": 90, "dy": 0})]
    return flow(800, 410, nodes, edges)


@fig("enterprise")
def _():
    nodes = {
        "web": (20, 30, 130, 50, "Web / SPA\n(React)", "client"),
        "mob": (20, 110, 130, 50, "Mobile App", "client"),
        "gw": (200, 70, 130, 50, "API Gateway\nAuth, Rate limit", "api"),
        "u": (390, 10, 150, 50, "Users Service", "handler"),
        "o": (390, 80, 150, 50, "Orders Service", "handler"),
        "n": (390, 150, 150, 50, "Notification\nService", "consumer"),
        "db1": (600, 5, 110, 56, "Users DB", "db"),
        "db2": (600, 75, 110, 56, "Orders DB", "db"),
        "mq": (580, 160, 170, 46, "Message Broker", "broker"),
        "rc": (190, 170, 150, 56, "Redis Cache", "cache"),
    }
    edges = [
        ("web", "gw"), ("mob", "gw"), ("gw", "u"), ("gw", "o"),
        ("u", "db1"), ("o", "db2"), ("u", "mq", "", {"dashed": True}), ("o", "mq", "", {"dashed": True}),
        ("mq", "n", "events"), ("u", "rc", "", {"dashed": True}),
    ]
    return flow(760, 290, nodes, edges)


@fig("service_layer")
def _():
    nodes = {
        "c": (10, 60, 110, 50, "HTTP Client", "client"),
        "ctl": (160, 60, 150, 50, "UsersController", "api"),
        "if": (350, 60, 130, 50, "IUserService", "plain"),
        "svc": (520, 60, 130, 50, "UserService", "handler"),
        "ctx": (520, 160, 130, 50, "AppDBContext", "plain"),
        "db": (350, 155, 130, 60, "SQL Server", "db"),
    }
    edges = [("c", "ctl", "HTTP"), ("ctl", "if", "calls"), ("if", "svc", "DI resolves"), ("svc", "ctx"), ("ctx", "db", "SQL")]
    return flow(670, 230, nodes, edges)


@fig("cqrs_overview")
def _():
    nodes = {
        "c": (10, 125, 110, 50, "Client", "client"),
        "ctl": (160, 125, 140, 50, "UsersController", "api"),
        "m": (340, 125, 120, 50, "IMediator", "mediator"),
        "cmd": (510, 40, 170, 56, "Commands\nCreate / Update / Delete", "behavior"),
        "qry": (510, 205, 170, 56, "Queries\nGetUsers / GetUserById", "consumer"),
        "ch": (720, 40, 150, 56, "Command\nHandlers", "handler"),
        "qh": (720, 205, 150, 56, "Query\nHandlers", "handler"),
        "w": (910, 35, 120, 64, "Write Model\nSQL Server", "db"),
        "r": (910, 200, 120, 64, "Read Model\nRedis / SQL", "cache"),
    }
    edges = [
        ("c", "ctl"), ("ctl", "m", "Send()"), ("m", "cmd", "change state"), ("m", "qry", "read state"),
        ("cmd", "ch"), ("qry", "qh"), ("ch", "w", "write", {"dy": -14}), ("qh", "r", "read", {"dy": -14}),
        ("ch", "r", "invalidate", {"dashed": True, "dx": 18}),
    ]
    return flow(1040, 290, nodes, edges)


@fig("create_flow")
def _():
    p = ["Client", "UsersController", "IMediator", "Behaviors", "CreateUser\nHandler", "SQL Server", "Redis", "RabbitMQ"]
    k = ["client", "api", "mediator", "behavior", "handler", "db", "cache", "broker"]
    m = [
        (0, 1, "POST /api/users"),
        (1, 2, "Send(CreateUserCommand)"),
        (2, 3, "Exception→Logging→Validation→…"),
        (3, 3, "FluentValidation rules pass"),
        (3, 4, "next()"),
        (4, 5, "INSERT Users"),
        (5, 4, "new Id", True),
        (4, 7, "publish UserCreatedMessage"),
        (4, 6, "DEL users_all"),
        (4, 3, "User", True),
        (3, 1, "User", True),
        (1, 0, "201 Created + Location", True),
    ]
    return sequence(p, m, 1000, k)


@fig("get_flow")
def _():
    p = ["Client", "UsersController", "Redis\n(rate limit)", "IMediator +\nCachingBehavior", "GetUsers\nHandler", "SQL Server"]
    k = ["client", "api", "cache", "behavior", "handler", "db"]
    m = [
        (0, 1, "GET /api/users"),
        (1, 2, "rate_limit:LocalUser ++"),
        (2, 1, "allowed (≤10/60s)", True),
        (1, 3, "Send(GetUsersQuery)"),
        (3, 3, "GET users_all → miss"),
        (3, 4, "next()"),
        (4, 5, "SELECT * FROM Users"),
        (5, 4, "rows", True),
        (4, 3, "List<User>", True),
        (3, 3, "SET users_all (TTL 5 min)"),
        (3, 1, "List<User>", True),
        (1, 0, "200 OK", True),
    ]
    return sequence(p, m, 960, k)


@fig("send_publish")
def _():
    nodes = {
        "s": (20, 30, 150, 50, "Send(request)", "mediator"),
        "h1": (260, 30, 190, 50, "exactly ONE\nIRequestHandler", "handler"),
        "r": (520, 30, 120, 50, "Response", "plain"),
        "p": (20, 150, 150, 50, "Publish(notification)", "event"),
        "n1": (260, 110, 190, 40, "INotificationHandler #1", "handler"),
        "n2": (260, 160, 190, 40, "INotificationHandler #2", "handler"),
        "n3": (260, 210, 190, 40, "INotificationHandler #N", "handler"),
        "v": (520, 160, 120, 40, "no result (Task)", "plain"),
    }
    edges = [("s", "h1", "through pipeline"), ("h1", "r"), ("p", "n1"), ("p", "n2"), ("p", "n3"), ("n2", "v")]
    return flow(660, 265, nodes, edges)


@fig("pipeline_onion")
def _():
    groups = [
        (20, 10, 760, 300, "ExceptionBehavior  (registered 1st = outermost)"),
        (45, 40, 710, 260, "LoggingBehavior  (2nd)"),
        (70, 70, 660, 220, "ValidatorBehavior  (3rd)"),
        (95, 100, 610, 180, "CachingBehavior  (4th) — may short-circuit on cache hit"),
        (120, 130, 560, 140, "PerformanceBehavior  (5th = innermost)"),
    ]
    nodes = {"h": (260, 175, 280, 60, "IRequestHandler.Handle()\n(your business logic)", "handler")}
    return flow(800, 320, nodes, [], groups)


@fig("next_sequence")
def _():
    p = ["Mediator", "Exception", "Logging", "Validator", "Caching", "Performance", "Handler"]
    k = ["mediator", "behavior", "behavior", "behavior", "behavior", "behavior", "handler"]
    m = [
        (0, 1, "Handle(req, next)"),
        (1, 2, "next()"),
        (2, 2, "log 'Handling…'"),
        (2, 3, "next()"),
        (3, 3, "validate → throw?"),
        (3, 4, "next()"),
        (4, 4, "cache miss"),
        (4, 5, "next()"),
        (5, 5, "start stopwatch"),
        (5, 6, "next()"),
        (6, 5, "response", True),
        (5, 4, "log elapsed ms", True),
        (4, 3, "store in Redis", True),
        (3, 2, "response", True),
        (2, 1, "log 'Handled'", True),
        (1, 0, "response", True),
    ]
    return sequence(p, m, 960, k)


@fig("cache_aside")
def _():
    p = ["Application\n(CachingBehavior)", "Cache (Redis)", "Database (SQL)"]
    k = ["behavior", "cache", "db"]
    m = [
        (0, 1, "1. GET users_all"),
        (1, 0, "2a. HIT → value (return it, done)", True),
        (1, 0, "2b. MISS → nil", True),
        (0, 2, "3. SELECT * FROM Users"),
        (2, 0, "4. rows", True),
        (0, 1, "5. SET users_all value EX 300"),
        (0, 0, "6. return data to caller"),
        (0, 2, "Write path: UPDATE / INSERT / DELETE"),
        (0, 1, "then DEL users_all (invalidate)"),
    ]
    return sequence(p, m, 720, k)

@fig("mem_vs_dist")
def _():
    groups = [(10, 10, 330, 230, "IMemoryCache (per process)"), (370, 10, 360, 230, "IDistributedCache (shared)")]
    nodes = {
        "lb": (110, 40, 130, 40, "Load Balancer", "plain"),
        "a1": (30, 110, 130, 46, "API #1\n[memory cache]", "api"),
        "a2": (190, 110, 130, 46, "API #2\n[memory cache]", "api"),
        "n": (40, 180, 270, 46, "Each copy may be different / stale", "event"),
        "lb2": (485, 40, 130, 40, "Load Balancer", "plain"),
        "b1": (395, 110, 130, 46, "API #1", "api"),
        "b2": (575, 110, 130, 46, "API #2", "api"),
        "r": (485, 175, 130, 56, "Redis", "cache"),
    }
    edges = [("lb", "a1"), ("lb", "a2"), ("lb2", "b1"), ("lb2", "b2"), ("b1", "r"), ("b2", "r")]
    return flow(740, 250, nodes, edges, groups)


@fig("invalidation")
def _():
    nodes = {
        "cmd": (20, 80, 170, 56, "Create / Update /\nDelete Handler", "handler"),
        "db": (320, 10, 130, 64, "SQL Server", "db"),
        "r": (320, 140, 130, 64, "Redis", "cache"),
        "q": (560, 144, 180, 56, "Next GetUsersQuery", "consumer"),
    }
    edges = [
        ("cmd", "db", "1. SaveChangesAsync"),
        ("cmd", "r", "2. RemoveAsync(\"users_all\")"),
        ("q", "r", "3. miss → reload\n& cache", {"dy": -24}),
    ]
    return flow(750, 220, nodes, edges)


@fig("rate_limit")
def _():
    nodes = {
        "c": (10, 70, 110, 50, "Client", "client"),
        "api": (170, 70, 150, 50, "UsersController\nGetUsers()", "api"),
        "r": (390, 60, 170, 70, "Redis\nrate_limit:LocalUser", "cache"),
        "ok": (620, 20, 150, 44, "count ≤ 10 → 200", "handler"),
        "no": (620, 120, 150, 44, "count > 10 → 429", "cache"),
    }
    edges = [("c", "api"), ("api", "r", "GET / SET count\nTTL 60s", {"dy": -18}), ("r", "ok"), ("r", "no")]
    return flow(790, 180, nodes, edges)


@fig("redis_lock")
def _():
    p = ["Worker A", "Redis", "Worker B"]
    k = ["api", "cache", "api"]
    m = [
        (0, 1, "SET lock:job1 tokenA NX PX 30000"),
        (1, 0, "OK (lock acquired)", True),
        (2, 1, "SET lock:job1 tokenB NX PX 30000"),
        (1, 2, "nil (busy → retry later)", True),
        (0, 0, "do critical work"),
        (0, 1, "EVAL: if GET==tokenA then DEL"),
        (1, 0, "1 (released)", True),
        (2, 1, "SET lock:job1 tokenB NX PX 30000"),
        (1, 2, "OK", True),
    ]
    return sequence(p, m, 760, k)


@fig("pubsub")
def _():
    nodes = {
        "p": (20, 80, 140, 50, "Publisher\nPUBLISH users", "api"),
        "ch": (240, 75, 150, 60, "Redis channel\n'users'", "cache"),
        "s1": (470, 15, 150, 44, "Subscriber A", "consumer"),
        "s2": (470, 83, 150, 44, "Subscriber B", "consumer"),
        "s3": (470, 151, 150, 44, "Subscriber C", "consumer"),
    }
    edges = [("p", "ch", "message"), ("ch", "s1"), ("ch", "s2"), ("ch", "s3")]
    return flow(640, 210, nodes, edges)


@fig("domain_events")
def _():
    nodes = {
        "h": (10, 90, 230, 56, "CreateUserCommandHandler", "handler"),
        "m": (270, 90, 160, 56, "IMediator.Publish\n(UserCreatedEvent)", "mediator"),
        "e1": (500, 30, 210, 50, "UserCreatedEventHandler\n(welcome email)", "event"),
        "e2": (500, 150, 210, 50, "UserAuditHandler\n(audit trail)", "event"),
    }
    edges = [("h", "m", "after\nSaveChanges", {"dy": -22}), ("m", "e1"), ("m", "e2")]
    return flow(730, 220, nodes, edges)


@fig("domain_vs_integration")
def _():
    groups = [(10, 10, 450, 250, "Users.API process (one bounded context)"), (610, 10, 180, 250, "Users.Consumer process")]
    nodes = {
        "h": (30, 50, 170, 50, "CreateUser Handler", "handler"),
        "de": (250, 35, 190, 64, "Domain event\nUserCreatedEvent\n(in-memory, MediatR)", "event"),
        "dh": (250, 130, 190, 46, "Notification handlers", "handler"),
        "mq": (480, 190, 110, 50, "RabbitMQ", "broker"),
        "c": (625, 185, 150, 60, "Worker\n(UserCreatedMessage)", "consumer"),
    }
    edges = [
        ("h", "de", "Publish()", {"dy": -12}), ("de", "dh", "same process", {"dx": 55, "dy": 0}),
        ("h", "mq", "Integration event (JSON over AMQP)", {"via": [(115, 215)], "dx": 170, "dy": -10}),
        ("mq", "c", "async", {"dy": -12}),
    ]
    return flow(800, 270, nodes, edges, groups)

@fig("rabbit_arch")
def _():
    groups = [(270, 10, 440, 165, "RabbitMQ broker (localhost:5672)")]
    nodes = {
        "p": (10, 70, 170, 56, "Producer\nRabbitMqPublisher", "api"),
        "x": (290, 70, 140, 56, "Default exchange\n(\"\")", "mediator"),
        "q": (520, 70, 170, 56, "Queue\nuser-created", "broker"),
        "c": (790, 70, 170, 56, "Consumer\nUsers.Consumer Worker", "consumer"),
    }
    edges = [
        ("p", "x", "BasicPublish\nkey=user-created", {"dy": -28}),
        ("x", "q", "route by\nqueue name", {"dy": -28}),
        ("q", "c", "deliver\n(push)", {"dy": -28}),
        ("c", "q", "BasicAck(deliveryTag)", {"via": [(875, 155), (605, 155)], "dashed": True}),
    ]
    return flow(970, 185, nodes, edges, groups)

@fig("exchanges")
def _():
    nodes = {
        "d": (20, 20, 150, 46, "direct\nkey == binding", "mediator"),
        "f": (20, 95, 150, 46, "fanout\nall bound queues", "mediator"),
        "t": (20, 170, 150, 46, "topic\nuser.*.created", "mediator"),
        "q1": (300, 20, 160, 46, "email-queue", "broker"),
        "q2": (300, 95, 160, 46, "audit-queue", "broker"),
        "q3": (300, 170, 160, 46, "analytics-queue", "broker"),
    }
    edges = [("d", "q1", "user-created"), ("f", "q1"), ("f", "q2"), ("f", "q3"), ("t", "q3", "user.eu.created")]
    return flow(480, 230, nodes, edges)


@fig("ready_unacked")
def _():
    nodes = {
        "pub": (10, 70, 120, 50, "Publish", "api"),
        "rd": (190, 70, 150, 50, "Ready\n(waiting in queue)", "broker"),
        "un": (410, 70, 150, 50, "Unacked\n(delivered, in flight)", "behavior"),
        "gone": (630, 10, 200, 46, "Removed\n(BasicAck)", "handler"),
        "dlq": (630, 125, 200, 56, "Dead-letter queue\nNack(requeue:false) + DLX", "cache"),
    }
    edges = [
        ("pub", "rd"), ("rd", "un", "deliver"), ("un", "gone", "ack"),
        ("un", "rd", "Nack(requeue:true) /\nconsumer crash", {"via": [(485, 165), (265, 165)], "dashed": True, "dy": 14}),
        ("un", "dlq", "reject"),
    ]
    return flow(840, 200, nodes, edges)


@fig("ddd_aggregate")
def _():
    groups = [(10, 10, 620, 220, "Employee Aggregate (consistency boundary)")]
    nodes = {
        "root": (220, 45, 200, 56, "Employee  «Aggregate Root»\nId, Name, DateOfBirth", "handler"),
        "e": (30, 150, 160, 50, "Email «Value Object»", "consumer"),
        "p": (240, 150, 160, 50, "Phone «Value Object»", "consumer"),
        "a": (450, 150, 160, 50, "Address «Entity»", "plain"),
        "ev": (680, 50, 160, 56, "EmployeeRegistered\n«Domain Event»", "event"),
        "repo": (680, 160, 160, 50, "IEmployeeRepository", "db"),
    }
    edges = [("root", "e"), ("root", "p"), ("root", "a"), ("root", "ev", "raises"), ("repo", "root", "loads / saves\nwhole aggregate", {"dy": 18})]
    return flow(860, 245, nodes, edges, groups)


@fig("full_system")
def _():
    groups = [(160, 10, 470, 330, "Users.API (ASP.NET Core, .NET 10)"), (700, 230, 200, 110, "Users.Consumer (Worker)")]
    nodes = {
        "cl": (10, 140, 120, 50, "Client / React\n/ Swagger", "client"),
        "auth": (180, 40, 180, 44, "JWT AuthController", "api"),
        "ctl": (180, 140, 180, 50, "UsersController", "api"),
        "pl": (400, 40, 210, 70, "MediatR pipeline\nException→Logging→Validation\n→Caching→Performance", "behavior"),
        "h": (400, 140, 210, 50, "Command / Query Handlers", "handler"),
        "ev": (400, 230, 210, 50, "Domain events\n(INotification)", "event"),
        "sql": (700, 20, 160, 64, "SQL Server\n(EF Core)", "db"),
        "redis": (700, 110, 160, 64, "Redis\ncache + rate limit", "cache"),
        "mq": (440, 365, 180, 46, "RabbitMQ\nuser-created", "broker"),
        "w": (720, 270, 160, 50, "Worker\nBackgroundService", "consumer"),
    }
    edges = [
        ("cl", "ctl", "HTTPS"), ("cl", "auth", "login"), ("ctl", "pl", "Send()"), ("pl", "h"),
        ("h", "sql"), ("h", "redis", "invalidate"), ("pl", "redis", "cache-aside", {"dy": -12}),
        ("h", "ev", "Publish()", {"dashed": True}), ("h", "mq", "publish", {"via": [(380, 215), (380, 388)]}),
        ("mq", "w", "consume + ack"), ("ctl", "redis", "rate limit", {"via": [(270, 210), (650, 210), (650, 160)], "dashed": True}),
    ]
    return flow(910, 420, nodes, edges, groups)


@fig("cap")
def _():
    nodes = {
        "c": (230, 10, 200, 50, "Consistency\nevery read sees latest write", "handler"),
        "a": (20, 190, 200, 50, "Availability\nevery request gets a reply", "api"),
        "p": (440, 190, 200, 50, "Partition tolerance\nsurvives network splits", "event"),
    }
    edges = [("c", "a", "CA (single node)", {"dx": -40}), ("c", "p", "CP: SQL, ZooKeeper", {"dx": 50}), ("a", "p", "AP: Cassandra, DNS", {"dy": 16})]
    return flow(660, 255, nodes, edges)


@fig("outbox")
def _():
    nodes = {
        "h": (20, 70, 160, 56, "Command Handler", "handler"),
        "db": (250, 55, 180, 86, "SQL Server\nUsers + OutboxMessages\n(one transaction)", "db"),
        "relay": (500, 70, 150, 56, "Outbox relay\n(background job)", "behavior"),
        "mq": (720, 75, 130, 46, "RabbitMQ", "broker"),
    }
    edges = [("h", "db", "SaveChanges"), ("relay", "db", "poll unsent", {"dy": -14}), ("relay", "mq", "publish → mark sent")]
    return flow(870, 160, nodes, edges)


def render(name):
    return FIGS[name]()
