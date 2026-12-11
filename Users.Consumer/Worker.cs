using RabbitMQ.Client;
using RabbitMQ.Client.Events;
using System.Text;
using System.Text.Json;
using Users.Consumer.Consumer;

namespace Users.Consumer
{
    //public class Worker(ILogger<Worker> logger) : BackgroundService
    //{
    //    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    //    {
    //        while (!stoppingToken.IsCancellationRequested)
    //        {
    //            if (logger.IsEnabled(LogLevel.Information))
    //            {
    //                logger.LogInformation("Worker running at: {time}", DateTimeOffset.Now);
    //            }
    //            await Task.Delay(1000, stoppingToken);
    //        }
    //    }
    //}
    public class Worker : BackgroundService
    {
        private readonly ILogger<Worker> _logger;

        public Worker(
            ILogger<Worker> logger)
        {
            _logger = logger;
        }

        protected override Task ExecuteAsync(
            CancellationToken stoppingToken)
        {
            var factory = new ConnectionFactory
            {
                HostName = "localhost"
            };

            var connection =
                factory.CreateConnection();

            var channel =
                connection.CreateModel();

            channel.QueueDeclare(
                queue: "user-created",
                durable: false,
                exclusive: false,
                autoDelete: false,
                arguments: null);

            var consumer =
                new EventingBasicConsumer(channel);

            consumer.Received +=
                (model, ea) =>
                {
                    var body = ea.Body.ToArray();

                    var json =
                        Encoding.UTF8.GetString(
                            body);

                    var message =
                        JsonSerializer.Deserialize<
                            UserCreatedMessage>(json);

                    _logger.LogInformation(
                        "Received User Created Message");

                    _logger.LogInformation(
                        "Id: {Id}",
                        message!.UserId);

                    _logger.LogInformation(
                        "Name: {Name}",
                        message.Name);

                    _logger.LogInformation(
                        "Email: {Email}",
                        message.Email);

                    _logger.LogInformation(
                        "Phone: {Phone}",
                        message.Phone);

                    _logger.LogInformation(
                        "Date of Birth: {DateOfBirth}",
                        message.DateOfBirth);

                    channel.BasicAck(
                        ea.DeliveryTag,
                        false);
                };

            channel.BasicConsume(
                queue: "user-created",
                autoAck: false,
                consumer: consumer);

            return Task.CompletedTask;
        }
    }
}
