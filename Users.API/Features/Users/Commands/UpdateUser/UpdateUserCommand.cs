using MediatR;
using Users.API.Models;

namespace Users.API.Features.Users.Commands.UpdateUser
{
    public class UpdateUserCommand : IRequest<User>
    {
        public int Id { get; set; }
        public string Name { get; set; }

        public string Email { get; set; }

        public string Phone { get; set; }

        public string DateOfBirth { get; set; }
    }
}
