using RabbitMQ.Client;
using System.Text;
using System.Text.Json;

namespace Users.API.Messaging
{
    public class RabbitMqPublisher
    {
        public void PublishUserCreated(
        UserCreatedMessage message)
        {
            var factory = new ConnectionFactory
            {
                HostName = "localhost"
            };

            using var connection =
                factory.CreateConnection();

            using var channel =
                connection.CreateModel();

            channel.QueueDeclare(
                queue: "user-created",
                durable: false,
                exclusive: false,
                autoDelete: false,
                arguments: null);

            var body = Encoding.UTF8.GetBytes(
                JsonSerializer.Serialize(message));

            channel.BasicPublish(
                exchange: "",
                routingKey: "user-created",
                basicProperties: null,
                body: body);
        }
    }
}
