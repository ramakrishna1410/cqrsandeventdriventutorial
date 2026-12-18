"""Diagrams for the Integration Tech Lead interview guide.
Registered into the shared FIGS table of docs/study-guide/figures.py."""
from diagrams import flow, sequence
from figures import fig


@fig("aspnet_pipeline")
def _():
    nodes = {
        "req": (10, 95, 100, 50, "HTTP request", "client"),
        "m1": (130, 20, 170, 40, "Exception handler", "behavior"),
        "m2": (130, 70, 170, 40, "HTTPS redirection", "behavior"),
        "m3": (130, 120, 170, 40, "CORS", "behavior"),
        "m4": (130, 170, 170, 40, "Authentication", "behavior"),
        "m5": (340, 20, 175, 40, "Authorization", "behavior"),
        "m6": (340, 70, 175, 40, "Rate limiter", "behavior"),
        "m7": (340, 120, 175, 40, "Routing → endpoint", "api"),
        "m8": (340, 170, 175, 40, "Filters + model binding", "api"),
        "ctl": (545, 85, 150, 56, "UsersController\nIMediator.Send", "api"),
        "med": (715, 85, 140, 56, "MediatR pipeline\n→ handler", "mediator"),
    }
    edges = [("req", "m1"), ("m1", "m2"), ("m2", "m3"), ("m3", "m4"),
             ("m4", "m5", "", {"via": [(320, 190), (320, 40)]}),
             ("m5", "m6"), ("m6", "m7"), ("m7", "m8"), ("m8", "ctl"), ("ctl", "med")]
    return flow(865, 225, nodes, edges)


@fig("auth_code_pkce")
def _():
    p = ["User /\nBrowser (SPA)", "Microsoft\nEntra ID", "APIM", "Users.API"]
    k = ["client", "handler", "mediator", "api"]
    m = [
        (0, 0, "create code_verifier + code_challenge"),
        (0, 1, "/authorize?code_challenge&scope=api://users/Users.Read"),
        (1, 0, "login + consent → authorization code", True),
        (0, 1, "/token  code + code_verifier"),
        (1, 0, "access_token (JWT) + id_token + refresh_token", True),
        (0, 2, "GET /users  Authorization: Bearer <JWT>"),
        (2, 2, "validate-jwt policy, rate limit"),
        (2, 3, "forward request"),
        (3, 3, "JwtBearer validates issuer/audience/signature/scope"),
        (3, 2, "200 OK", True),
        (2, 0, "200 OK", True),
    ]
    return sequence(p, m, 900, k)


@fig("client_credentials")
def _():
    p = ["Daemon / Function\n(managed identity)", "Microsoft Entra ID", "Users.API"]
    k = ["consumer", "handler", "api"]
    m = [
        (0, 1, "POST /token  grant_type=client_credentials  scope=api://users/.default"),
        (1, 0, "access_token (app roles: Users.ReadWrite.All)", True),
        (0, 2, "POST /api/users  Bearer <JWT>"),
        (2, 2, "check roles claim"),
        (2, 0, "201 Created", True),
    ]
    return sequence(p, m, 820, k)


@fig("apim_overview")
def _():
    groups = [(180, 10, 380, 250, "Azure API Management")]
    nodes = {
        "c1": (10, 30, 140, 44, "Web / SPA", "client"),
        "c2": (10, 110, 140, 44, "Partner apps", "client"),
        "c3": (10, 190, 140, 44, "Internal services", "client"),
        "gw": (200, 40, 160, 60, "Gateway\npolicies run here", "mediator"),
        "dp": (200, 130, 160, 50, "Developer portal", "plain"),
        "mp": (200, 200, 160, 46, "Management plane\n(ARM / APIOps)", "plain"),
        "pol": (380, 40, 165, 120, "inbound:\nvalidate-jwt\nrate-limit-by-key\ncache-lookup\nset-backend-service", "behavior"),
        "b1": (600, 20, 170, 46, "Users.API\n(App Service)", "api"),
        "b2": (600, 90, 170, 46, "Azure Functions", "consumer"),
        "b3": (600, 160, 170, 46, "Logic Apps", "event"),
        "b4": (600, 230, 170, 46, "Legacy SOAP / on-prem", "db"),
    }
    edges = [("c1", "gw"), ("c2", "gw"), ("c3", "gw"), ("gw", "pol", "", {"dashed": True}),
             ("pol", "b1"), ("pol", "b2"), ("pol", "b3"), ("pol", "b4")]
    return flow(790, 290, nodes, edges, groups)


@fig("functions_model")
def _():
    nodes = {
        "t1": (10, 20, 170, 40, "HTTP trigger", "client"),
        "t2": (10, 75, 170, 40, "Service Bus trigger", "broker"),
        "t3": (10, 130, 170, 40, "Timer trigger (CRON)", "plain"),
        "t4": (10, 185, 170, 40, "Event Grid / Blob trigger", "event"),
        "f": (270, 85, 200, 70, "Function\n(isolated worker, .NET)\nstateless code", "consumer"),
        "o1": (560, 30, 190, 40, "Output: Service Bus", "broker"),
        "o2": (560, 90, 190, 40, "Output: Cosmos DB / SQL", "db"),
        "o3": (560, 150, 190, 40, "Output: Blob / Queue", "plain"),
        "ai": (560, 210, 190, 40, "Application Insights", "handler"),
    }
    edges = [("t1", "f"), ("t2", "f"), ("t3", "f"), ("t4", "f"), ("f", "o1"), ("f", "o2"), ("f", "o3"),
             ("f", "ai", "telemetry", {"dashed": True})]
    return flow(760, 260, nodes, edges)


@fig("servicebus_topic")
def _():
    groups = [(190, 10, 360, 260, "Service Bus namespace")]
    nodes = {
        "p": (10, 110, 150, 56, "Users.API\nServiceBusSender", "api"),
        "t": (210, 105, 130, 66, "Topic\nuser-events", "broker"),
        "s1": (380, 30, 150, 46, "Sub: email\nfilter: all", "mediator"),
        "s2": (380, 115, 150, 46, "Sub: audit\nfilter: all", "mediator"),
        "s3": (380, 200, 150, 46, "Sub: crm\nSQL: Country='IN'", "mediator"),
        "c1": (590, 30, 170, 46, "Email Function", "consumer"),
        "c2": (590, 115, 170, 46, "Audit Logic App", "event"),
        "c3": (590, 200, 170, 46, "CRM sync service", "consumer"),
    }
    edges = [("p", "t", "send"), ("t", "s1"), ("t", "s2"), ("t", "s3"),
             ("s1", "c1", "peek-lock"), ("s2", "c2"), ("s3", "c3")]
    return flow(770, 280, nodes, edges, groups)


@fig("eventgrid")
def _():
    nodes = {
        "s1": (10, 20, 170, 44, "Blob Storage\n(BlobCreated)", "db"),
        "s2": (10, 85, 170, 44, "Resource events\n(ARM)", "plain"),
        "s3": (10, 150, 170, 44, "Custom topic\n(UserCreated)", "api"),
        "eg": (250, 70, 160, 70, "Event Grid\nfilter + push\n+ retry/dead-letter", "event"),
        "h1": (480, 10, 170, 40, "Azure Function", "consumer"),
        "h2": (480, 60, 170, 40, "Logic App", "event"),
        "h3": (480, 110, 170, 40, "Service Bus queue", "broker"),
        "h4": (480, 160, 170, 40, "Webhook (HTTPS)", "client"),
    }
    edges = [("s1", "eg"), ("s2", "eg"), ("s3", "eg"), ("eg", "h1"), ("eg", "h2"), ("eg", "h3"), ("eg", "h4")]
    return flow(660, 210, nodes, edges)


@fig("logicapp")
def _():
    nodes = {
        "t": (10, 60, 160, 56, "Trigger: Service Bus\ntopic subscription", "broker"),
        "a1": (200, 60, 140, 56, "Parse JSON\n(UserCreated)", "plain"),
        "c": (370, 60, 140, 56, "Condition\nCountry == IN?", "mediator"),
        "a2": (550, 10, 170, 46, "Office 365: send\nwelcome email", "event"),
        "a3": (550, 120, 170, 46, "Dataverse / SAP\nconnector: upsert", "handler"),
        "a4": (760, 60, 100, 56, "Complete\nmessage", "consumer"),
    }
    edges = [("t", "a1"), ("a1", "c"), ("c", "a2", "true"), ("c", "a3", "false"), ("a2", "a4"), ("a3", "a4")]
    return flow(870, 180, nodes, edges)


@fig("azure_target")
def _():
    groups = [(140, 10, 640, 390, "Azure subscription (VNet, private endpoints, managed identities)")]
    nodes = {
        "cl": (10, 150, 110, 56, "Clients\nSPA / partners", "client"),
        "fd": (160, 150, 120, 56, "Front Door\n+ WAF", "plain"),
        "apim": (310, 150, 120, 56, "API\nManagement", "mediator"),
        "app": (470, 150, 140, 56, "Users.API\nApp Service / ACA", "api"),
        "sql": (650, 30, 120, 60, "Azure SQL", "db"),
        "redis": (650, 120, 120, 60, "Azure Cache\nfor Redis", "cache"),
        "sb": (650, 215, 120, 50, "Service Bus\ntopic", "broker"),
        "fn": (470, 320, 140, 56, "Functions\n(consumers)", "consumer"),
        "la": (650, 320, 120, 56, "Logic Apps", "event"),
        "id": (310, 40, 120, 50, "Microsoft\nEntra ID", "handler"),
        "kv": (160, 320, 120, 50, "Key Vault\n(secrets via MI)", "handler"),
        "ai": (310, 320, 130, 50, "App Insights\n+ Log Analytics", "handler"),
    }
    edges = [("cl", "fd"), ("fd", "apim"), ("apim", "app"), ("app", "sql"), ("app", "redis"), ("app", "sb"),
             ("sb", "fn"), ("sb", "la"), ("apim", "id", "validate token", {"dashed": True, "dx": 50, "dy": 0})]
    return flow(790, 410, nodes, edges, groups)


@fig("strangler")
def _():
    nodes = {
        "c": (10, 90, 110, 50, "Clients", "client"),
        "f": (160, 85, 150, 60, "Facade\n(APIM / YARP)", "mediator"),
        "old": (380, 20, 200, 56, "Legacy monolith\n(WCF / ASMX / on-prem)", "db"),
        "new": (380, 150, 200, 56, "New .NET 10 APIs\n(Azure)", "handler"),
        "n": (620, 85, 190, 60, "Move one route at a time;\nretire legacy when empty", "plain"),
    }
    edges = [("c", "f"), ("f", "old", "/orders/* (not yet)", {"dy": -14}), ("f", "new", "/users/* (migrated)", {"dy": 14})]
    return flow(820, 220, nodes, edges)


@fig("cicd")
def _():
    nodes = {
        "dev": (10, 70, 110, 50, "Developer\nfeature branch", "client"),
        "pr": (150, 70, 120, 50, "Pull request\npolicies + review", "plain"),
        "ci": (300, 70, 140, 50, "CI: restore, build,\ntest, scan, publish", "behavior"),
        "art": (470, 70, 110, 50, "Artifact\n(zip / image)", "plain"),
        "dv": (610, 10, 120, 44, "Dev", "handler"),
        "qa": (610, 75, 120, 44, "QA (approval)", "handler"),
        "pd": (610, 140, 120, 44, "Prod: slot swap", "handler"),
        "iac": (300, 150, 140, 50, "Bicep / Terraform\n+ APIOps", "mediator"),
    }
    edges = [("dev", "pr"), ("pr", "ci", "merge"), ("ci", "art"), ("art", "dv"), ("dv", "qa"), ("qa", "pd"),
             ("iac", "art", "infra + APIM", {"dashed": True})]
    return flow(740, 210, nodes, edges)


@fig("observability")
def _():
    nodes = {
        "a": (10, 30, 150, 46, "APIM", "mediator"),
        "b": (10, 100, 150, 46, "Users.API", "api"),
        "c": (10, 170, 150, 46, "Function consumer", "consumer"),
        "otel": (230, 85, 170, 70, "OpenTelemetry /\nApp Insights SDK\n(traceparent header)", "behavior"),
        "law": (470, 85, 160, 70, "Log Analytics\nworkspace", "db"),
        "q1": (680, 20, 185, 40, "KQL queries", "plain"),
        "q2": (680, 75, 185, 40, "Workbooks / dashboards", "plain"),
        "q3": (680, 130, 185, 40, "Alerts → Teams / PagerDuty", "event"),
        "q4": (680, 185, 185, 40, "Application Map", "plain"),
    }
    edges = [("a", "otel"), ("b", "otel"), ("c", "otel"), ("otel", "law", "logs, traces,\nmetrics", {"dy": -20}),
             ("law", "q1"), ("law", "q2"), ("law", "q3"), ("law", "q4")]
    return flow(875, 240, nodes, edges)


@fig("claim_check")
def _():
    nodes = {
        "p": (10, 70, 140, 50, "Producer", "api"),
        "blob": (220, 5, 150, 60, "Blob Storage\n(large payload)", "db"),
        "sb": (220, 120, 150, 50, "Service Bus\n{ blobUri }", "broker"),
        "c": (440, 70, 140, 50, "Consumer", "consumer"),
    }
    edges = [("p", "blob", "1. upload"), ("p", "sb", "2. send ref"), ("sb", "c", "3. receive"),
             ("c", "blob", "4. download", {"dashed": True})]
    return flow(600, 185, nodes, edges)
