//using Users.API.Data;
//using Users.API.Models;

//namespace Users.API.Features.Users.Commands.CreateUser
//{
//    public class CreateUserCommandHandler
//    {
//        private readonly AppDBContext _context;

//        public CreateUserCommandHandler(
//            AppDBContext context)
//        {
//            _context = context;
//        }

//        public async Task<User> Handle(
//            CreateUserCommand command)
//        {
//            var user = new User
//            {
//                Name = command.Name,
//                Email = command.Email,
//                Phone = command.Phone,
//                DateOfBirth = command.DateOfBirth
//            };

//            _context.Users.Add(user);

//            await _context.SaveChangesAsync();

//            return user;
//        }
//    }
//}