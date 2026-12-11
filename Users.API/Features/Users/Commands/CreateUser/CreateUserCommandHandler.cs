using MediatR;
using Microsoft.Extensions.Caching.Distributed;
using Users.API.Data;
using Users.API.Events;
using Users.API.Messaging;
using Users.API.Models;

namespace Users.API.Features.Users.Commands.CreateUser
{
    public class CreateUserCommandHandler : IRequestHandler<CreateUserCommand,User>
    {
        private readonly AppDBContext _context;
        //private readonly IMemoryCache _cache;
        private readonly IDistributedCache _cache;
        private readonly RabbitMqPublisher _publisher;

        //private readonly IMediator _mediator;

        public CreateUserCommandHandler(
            AppDBContext context, IDistributedCache distributedCache, IMediator mediator, RabbitMqPublisher publisher)
        {
            _context = context;
            _cache = distributedCache;
            //_mediator = mediator;
            _publisher = publisher;
        }

        public async Task<User> Handle(
            CreateUserCommand command, CancellationToken cancellationToken)
        {
            var user = new User
            {
                Name = command.Name,
                Email = command.Email,
                Phone = command.Phone,
                DateOfBirth = command.DateOfBirth
            };

            _context.Users.Add(user);

            await _context.SaveChangesAsync(cancellationToken);

            //await _mediator.Publish(new UserCreatedEvent(
            //    user.Id,
            //    user.Name,
            //    user.Email,
            //    user.Phone,
            //    user.DateOfBirth),
            //    cancellationToken);

            _publisher.PublishUserCreated(
    new UserCreatedMessage
    {
        UserId = user.Id,
        Name = user.Name,
        Email = user.Email,
        Phone = user.Phone,
        DateOfBirth = user.DateOfBirth
    });

            //_cache.Remove("users_all");
            await _cache.RemoveAsync(
    "users_all",
    cancellationToken);
            return user;
        }
    }
}