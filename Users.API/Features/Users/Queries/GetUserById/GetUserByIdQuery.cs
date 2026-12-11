using MediatR;
using Users.API.Models;

namespace Users.API.Features.Users.Queries.GetUserById
{
    public class GetUserByIdQuery : IRequest<User?>
    {
        public int Id { get; set; }
    }
}
