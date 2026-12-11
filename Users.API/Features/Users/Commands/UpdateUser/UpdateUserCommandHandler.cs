using MediatR;
using Microsoft.Extensions.Caching.Distributed;
using Users.API.Data;
using Users.API.Models;

namespace Users.API.Features.Users.Commands.UpdateUser
{
    public class UpdateUserCommandHandler : IRequestHandler<UpdateUserCommand, User>
    {
        private readonly AppDBContext _context;
        //private readonly IMemoryCache _cache;
        private readonly IDistributedCache _cache;
        public UpdateUserCommandHandler(AppDBContext context,IDistributedCache distributedCache)
        {
            _context = context;
            _cache = distributedCache;
        }
        public async Task<User> Handle(UpdateUserCommand request, CancellationToken cancellationToken)
        {
            var user = await _context.Users.FindAsync(request.Id);
            if (user == null)
            {
                throw new Exception($"User with ID {request.Id} not found.");
            }
            user.Name = request.Name;
            user.Email = request.Email;
            user.Phone = request.Phone;
            user.DateOfBirth = request.DateOfBirth;
            await _context.SaveChangesAsync();
            //_cache.Remove("users_all");
            await _cache.RemoveAsync(
    "users_all",
    cancellationToken);
            return user;
        }
    }
}
