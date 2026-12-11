using MediatR;
using Users.API.Events;

namespace Users.API.EventHandlers
{
    public class UserCreatedEventHandler : INotificationHandler<UserCreatedEvent>
    {
        private readonly ILogger<UserCreatedEvent> _logger;

        public UserCreatedEventHandler(ILogger<UserCreatedEvent> logger)
        {
            _logger = logger;
        }
        public Task Handle(UserCreatedEvent notification, CancellationToken cancellationToken)
        {
            _logger.LogInformation("User created and welcome email sent to {Email}", notification.Email);
            return Task.CompletedTask;
        }
    }
}
