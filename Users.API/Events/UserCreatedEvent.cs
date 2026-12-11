using MediatR;

namespace Users.API.Events
{
    public class UserCreatedEvent : INotification
    {
        public int UserId { get; }

        public string Name { get; }

        public string Email { get; }

        public string Phone { get; }
        public string DateOfBirth { get; }

        public UserCreatedEvent(
            int userId,
            string name,
            string email,
            string phone,
            string dateOfBirth  )
        {
            UserId = userId;
            Name = name;
            Email = email;
            Phone = phone;
            DateOfBirth = dateOfBirth;
        }
    }
}
