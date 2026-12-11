using MediatR;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System.Runtime.CompilerServices;
using Users.API.Features.Users.Commands.CreateUser;
using Users.API.Features.Users.Commands.DeleteUser;
using Users.API.Features.Users.Commands.UpdateUser;
using Users.API.Features.Users.Queries.GetUserById;
using Users.API.Features.Users.Queries.GetUsers;
using Users.API.Models;
using Users.API.Services;

namespace Users.API.Controllers
{
    //[Authorize]
    [Route("api/[controller]")]
    [ApiController]
    public class UsersController : ControllerBase
    {
        private readonly IMediator _mediator;
        private readonly IRateLimitService _rateLimitService;
        //private readonly IUserService _userService;
        public UsersController(IMediator mediator, IRateLimitService rateLimitService)//, //IUserService userService)
        {
            _mediator = mediator;
            _rateLimitService = rateLimitService;
            //_userService = userService;

        }

        [HttpPost]
        public async Task<IActionResult> CreateUser(CreateUserCommand command)
        {
            var createdUser = await _mediator.Send(command);
            return CreatedAtAction(
                nameof(GetUserById),
                new { id = createdUser.Id },
                createdUser);
        }

        [HttpGet("{id}")]
        public async Task<IActionResult> GetUserById(int id)
        {
            var user = await _mediator.Send(
                new GetUserByIdQuery
                { Id = id });
            if (user == null)
            {
                return NotFound();
            }
            return Ok(user);
        }
        [HttpGet]
        public async Task<IActionResult> GetUsers()
        {
            var allowed = await _rateLimitService.
                IsRequestAllowedAsync("LocalUser",10,60);

            if (!allowed)
            {
                return StatusCode(
                    429,
                    "Too Many Requests");
            }

            var users = await _mediator.Send(new GetUsersQuery());
            return Ok(users);
        }

        [HttpDelete("{id}")]
        public async Task<IActionResult> DeleteUser(int id)
        {
            var result = await _mediator.Send(new DeleteUserCommand { Id = id });
            if (!result)
            {
                return NotFound();
            }
            return NoContent();
        }

        [HttpPut("{id}")]
        public async Task<IActionResult> UpdateUser(int id, UpdateUserCommand command)
        {
            command.Id = id;
            var updatedUser = await _mediator.Send(command);
            if (updatedUser == null)
            {
                return NotFound();
            }
            return Ok(updatedUser);
        }
    }
}