namespace Users.API.Messaging
{
    public class UserCreatedMessage
    {
        public int UserId { get; set; }

        public string Name { get; set; }

        public string Email { get; set; }

        public string Phone { get; set; }
        public string DateOfBirth { get; set; }
    }
}
