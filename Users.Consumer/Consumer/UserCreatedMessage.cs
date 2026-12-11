using System;
using System.Collections.Generic;
using System.Text;

namespace Users.Consumer.Consumer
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
