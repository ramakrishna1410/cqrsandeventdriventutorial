using MediatR;
using Users.API.Models;

namespace Users.API.Features.Users.Commands.CreateUser
{
    public class CreateUserCommand : IRequest<User>
    {
        public string Name { get; set; }

        public string Email { get; set; }

        public string Phone { get; set; }

        public string DateOfBirth { get; set; }
    }
}
