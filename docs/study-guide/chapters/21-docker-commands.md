# Docker Commands

## Core concepts

| Term | Meaning |
|---|---|
| Image | Read-only template (e.g. `redis:7`, `rabbitmq:3-management`) |
| Container | Running instance of an image |
| Registry | Image store (Docker Hub, GHCR, ACR, MCR) |
| Volume | Persistent storage outside the container's writable layer |
| Port mapping | `-p host:container` exposes a container port on the host |
| Network | Virtual network; containers on the same network reach each other by name |
| Compose | YAML file describing multi-container apps |

## Run the infrastructure for this project

```bash
# Redis
docker run -d --name redis -p 6379:6379 redis:7

# RabbitMQ with management UI (http://localhost:15672, guest/guest)
docker run -d --name rabbitmq -p 5672:5672 -p 15672:15672 rabbitmq:3-management

# SQL Server (if not using LocalDB) – then change the connection string
docker run -d --name sqlserver -p 1433:1433 \
  -e "ACCEPT_EULA=Y" -e "MSSQL_SA_PASSWORD=Your_strong_Passw0rd" \
  mcr.microsoft.com/mssql/server:2022-latest
# connection string: Server=localhost,1433;Database=UsersAPI;User Id=sa;Password=Your_strong_Passw0rd;TrustServerCertificate=true
```

## Container lifecycle

```bash
docker ps                          # running containers
docker ps -a                       # all containers (incl. stopped)
docker stop redis                  # stop
docker start redis                 # start again (data in container layer is kept)
docker restart rabbitmq
docker rm redis                    # remove a stopped container
docker rm -f redis                 # force remove a running container
docker run --rm -it redis:7 redis-cli -h host.docker.internal   # throw-away container
```

## Inspect and debug

```bash
docker logs rabbitmq               # container output
docker logs -f --tail 100 redis    # follow last 100 lines
docker exec -it redis redis-cli    # run a command inside the container
docker exec -it rabbitmq bash
docker exec rabbitmq rabbitmqctl list_queues
docker inspect redis               # full JSON config (IP, mounts, env)
docker stats                       # live CPU / memory
docker top redis                   # processes in container
docker port rabbitmq               # port mappings
```

## Images

```bash
docker images                      # list local images
docker pull redis:7
docker rmi redis:7                 # remove image
docker image prune                 # remove dangling images
docker system df                   # disk usage
docker system prune -a --volumes   # remove everything unused (careful!)
```

## Volumes and networks

```bash
docker volume create redis-data
docker run -d --name redis -p 6379:6379 -v redis-data:/data redis:7 redis-server --appendonly yes
docker volume ls
docker volume inspect redis-data
docker volume rm redis-data

docker network create users-net
docker run -d --name redis --network users-net redis:7
docker run -d --name rabbitmq --network users-net rabbitmq:3-management
# inside users-net the API connects to "redis:6379" and "rabbitmq"
docker network ls
```

## Dockerfile for Users.API

```dockerfile
# build stage
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY Users.API/Users.API.csproj Users.API/
RUN dotnet restore Users.API/Users.API.csproj
COPY . .
RUN dotnet publish Users.API/Users.API.csproj -c Release -o /app/publish

# runtime stage
FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
COPY --from=build /app/publish .
ENV ASPNETCORE_URLS=http://+:8080
EXPOSE 8080
ENTRYPOINT ["dotnet", "Users.API.dll"]
```

```bash
docker build -t users-api:1.0 -f Users.API/Dockerfile .
docker run -d --name users-api -p 8080:8080 \
  -e ConnectionStrings__DefaultConnection="Server=sqlserver;Database=UsersAPI;User Id=sa;Password=...;TrustServerCertificate=true" \
  --network users-net users-api:1.0
```

Note: inside containers `localhost` means *the container itself* – the hard-coded `localhost` for Redis and RabbitMQ in the project must come from configuration (`Redis__Configuration=redis:6379`, `RabbitMq__Host=rabbitmq`) when running in Docker.

## Docker Compose

```yaml
services:
  users-api:
    build: { context: ., dockerfile: Users.API/Dockerfile }
    ports: ["8080:8080"]
    environment:
      ConnectionStrings__DefaultConnection: "Server=sqlserver;Database=UsersAPI;User Id=sa;Password=Your_strong_Passw0rd;TrustServerCertificate=true"
    depends_on: [sqlserver, redis, rabbitmq]
  users-consumer:
    build: { context: ., dockerfile: Users.Consumer/Dockerfile }
    depends_on: [rabbitmq]
  sqlserver:
    image: mcr.microsoft.com/mssql/server:2022-latest
    environment: { ACCEPT_EULA: "Y", MSSQL_SA_PASSWORD: "Your_strong_Passw0rd" }
    ports: ["1433:1433"]
  redis:
    image: redis:7
    ports: ["6379:6379"]
  rabbitmq:
    image: rabbitmq:3-management
    ports: ["5672:5672", "15672:15672"]
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      retries: 5
```

```bash
docker compose up -d               # start everything in background
docker compose ps
docker compose logs -f users-api
docker compose up -d --build       # rebuild images after code changes
docker compose stop
docker compose down                # stop and remove containers + network
docker compose down -v             # ... and volumes
docker compose exec redis redis-cli
docker compose up -d --scale users-consumer=3   # competing consumers
```
