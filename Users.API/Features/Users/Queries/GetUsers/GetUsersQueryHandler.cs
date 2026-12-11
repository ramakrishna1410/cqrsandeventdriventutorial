using MediatR;
using Microsoft.EntityFrameworkCore;
using Users.API.Data;
using Users.API.Models;

namespace Users.API.Features.Users.Queries.GetUsers
{
    public class GetUsersQueryHandler : IRequestHandler<GetUsersQuery, List<User>>
    {
        private readonly AppDBContext _context;
        public GetUsersQueryHandler(AppDBContext context)
        {
            _context = context;
        }
        public async Task<List<User>> Handle(GetUsersQuery query, CancellationToken cancellationToken)
        {
            return await _context.Users.ToListAsync(cancellationToken);
        }    
    }
}
