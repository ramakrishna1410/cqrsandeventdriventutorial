using Microsoft.EntityFrameworkCore;
using Users.API.Models;

namespace Users.API.Data
{
    public class AppDBContext : DbContext
    {
        public AppDBContext(DbContextOptions<AppDBContext> options) : base(options)
        {
            
        }

        public DbSet<User> Users { get; set; }
    }
}
