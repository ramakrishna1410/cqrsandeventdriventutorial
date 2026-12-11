using Microsoft.AspNetCore.Mvc;
using Users.API.Models;

namespace Users.API.Services
{
    public interface IUserService
    {
        public Task<List<User>> GetUsers();
        public Task<User?> GetUserById(int id);
        public Task<User> CreateUser(User user);
        public Task<User> UpdateUser(int id, User user);
        public Task<bool> DeleteUser(int id);

    }
}
