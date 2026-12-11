namespace Users.API.Caching
{
    public interface ICacheable
    {
        string CacheKey { get; }
        int ExpirationMinutes { get; }
    }
}
