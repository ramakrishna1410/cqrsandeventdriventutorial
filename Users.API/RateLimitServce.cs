using Microsoft.Extensions.Caching.Distributed;
using Users.API.Services;

namespace Users.API
{
    public class RateLimitServce : IRateLimitService
    {
        private readonly IDistributedCache _cache;

        public RateLimitServce(IDistributedCache cache)
        {
            _cache = cache;
        }       

        public async Task<bool> IsRequestAllowedAsync(
            string clientId,
            int maxRequests,
            int windowSeconds)
        {
            var key = $"rate_limit:{clientId}";

            var currentCount =
                await _cache.GetStringAsync(key);

            int count = 0;

            if (!string.IsNullOrEmpty(currentCount))
            {
                count = int.Parse(currentCount);
            }

            count++;

            if (count > maxRequests)
            {
                return false;
            }

            await _cache.SetStringAsync(
                key,
                count.ToString(),
                new DistributedCacheEntryOptions
                {
                    AbsoluteExpirationRelativeToNow =
                        TimeSpan.FromSeconds(
                            windowSeconds)
                });

            return true;
        }
    }
}
