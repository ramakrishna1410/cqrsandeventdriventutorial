//using Microsoft.AspNetCore.Authorization;
//using Microsoft.AspNetCore.Http;
//using Microsoft.AspNetCore.Mvc;
//using Users.API.Data;
//using Users.API.Models;
//using Users.API.Services;

//namespace Users.API.Controllers
//{
//    [Authorize]
//    [Route("api/[controller]")]
//    [ApiController]
//    public class UsersController : ControllerBase
//    {
//        private readonly IUserService _userService;
//        public UsersController(IUserService userService)
//        {
//            _userService = userService;
//        }

//        [HttpGet]
//        public async Task<IActionResult> GetUsers()
//        {
//            var users = await _userService.GetUsers();
//            return Ok(users);
//        }

//[HttpGet("{id}")]
//public async Task<IActionResult> GetUserById(int id)
//{
//    var user = await _userService.GetUserById(id);
//    if (user == null)
//    {
//        return NotFound();
//    }
//    return Ok(user);
//}

//        [HttpPost]
//        public async Task<IActionResult> CreateUser(User user)
//        {
//            var createdUser = await _userService.CreateUser(user);
//            return CreatedAtAction(nameof(GetUserById), new { id = createdUser.Id }, createdUser);
//        }

//        [HttpPut("{id}")]
//        public async Task<IActionResult> UpdateUser(int id, User user)
//        {
//            try
//            {
//                var updatedUser = await _userService.UpdateUser(id, user);
//                return Ok(updatedUser);
//            }
//            catch (ArgumentException)
//            {
//                return NotFound();
//            }
//        }

//        [HttpDelete("{id}")]
//        public async Task<IActionResult> DeleteUser(int id)
//        {
//            var result = await _userService.DeleteUser(id);
//            if (!result)
//            {
//                return NotFound();
//            }
//            return NoContent();
//        }
//    }
//}