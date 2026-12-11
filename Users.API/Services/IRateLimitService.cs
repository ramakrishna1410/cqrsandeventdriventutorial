namespace Users.API.Services
{
    public interface IRateLimitService
    {
        Task<bool> IsRequestAllowedAsync(
        string clientId,
        int maxRequests,
        int windowSeconds);
    }
}
