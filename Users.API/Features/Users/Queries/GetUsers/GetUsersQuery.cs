using MediatR;
using Users.API.Caching;
using Users.API.Models;

namespace Users.API.Features.Users.Queries.GetUsers
{
    public class GetUsersQuery : IRequest<List<User>>, ICacheable
    {
        public string CacheKey => "users_all";

        public int ExpirationMinutes => 5;

    }
}
