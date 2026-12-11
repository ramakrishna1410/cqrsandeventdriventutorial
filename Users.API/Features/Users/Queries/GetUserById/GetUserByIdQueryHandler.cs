using MediatR;
using Users.API.Data;
using Users.API.Models;
using Microsoft.EntityFrameworkCore;

namespace Users.API.Features.Users.Queries.GetUserById
{
    public class GetUserByIdQueryHandler : IRequestHandler<GetUserByIdQuery, User?>
    {
        private readonly AppDBContext _context;
        public GetUserByIdQueryHandler(AppDBContext context)
        {
            _context = context;
        }
        public async Task<User?> Handle(GetUserByIdQuery query, CancellationToken cancellationToken)
        {
            return await _context.Users.FirstOrDefaultAsync(x => x.Id == query.Id, cancellationToken);
        }    
    }
}
