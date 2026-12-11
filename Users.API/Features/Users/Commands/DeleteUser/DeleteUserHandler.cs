using MediatR;
using Microsoft.Extensions.Caching.Distributed;
using Users.API.Data;

namespace Users.API.Features.Users.Commands.DeleteUser
{
    public class DeleteUserHandler : IRequestHandler<DeleteUserCommand, bool>
    {
        private readonly AppDBContext _context;
        //private readonly IMemoryCache _cache;
        private readonly IDistributedCache _cache;
        public DeleteUserHandler(AppDBContext context,IDistributedCache distributedCache)
        {
            _context = context;
            _cache = distributedCache;
        }
        public async Task<bool> Handle(DeleteUserCommand request, CancellationToken cancellationToken)
        {
            var user = await _context.Users.FindAsync(request.Id);
            if (user == null)
            {
                return false;
            }
            _context.Users.Remove(user);
            await _context.SaveChangesAsync(cancellationToken);
            //_cache.Remove("users_all");
            await _cache.RemoveAsync(
    "users_all",
    cancellationToken);
            return true;
        }
    }
}
