using MediatR;
using Users.API.Events;

namespace Users.API.EventHandlers
{
    public class UserAuditHandler
     : INotificationHandler<UserCreatedEvent>
    {
        private readonly ILogger<UserCreatedEvent> _logger;

        public UserAuditHandler(ILogger<UserCreatedEvent> logger)
        {
            _logger = logger;
        }
        public Task Handle(UserCreatedEvent notification, CancellationToken cancellationToken)
        {
            _logger.LogInformation("User audit trail created for the user {userid}", notification.UserId);
            return Task.CompletedTask;
        }
    }
}
