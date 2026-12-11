//using Microsoft.AspNetCore.Authorization;
//using Microsoft.AspNetCore.Mvc;
//using Users.API.Features.Users.Commands.CreateUser;
//using Users.API.Models;

//namespace Users.API.Controllers
//{
//    [Authorize]
//    [Route("api/[controller]")]
//    [ApiController]
//    public class UsersController : ControllerBase
//    {
//        private readonly CreateUserCommandHandler _createUserCommandHandler;
//        public UsersController(CreateUserCommandHandler createUserCommandHandler)
//        {
//            _createUserCommandHandler = createUserCommandHandler;
//        }

//        [HttpPost]
//        public async Task<IActionResult> CreateUser(CreateUserCommand command)
//        {
//            var createdUser = await _createUserCommandHandler.Handle(command);
//            return CreatedAtAction(null,new { id = createdUser.Id },createdUser);
//        }

//    }
//}