using MediatR;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Caching.Memory;
using Users.API.Caching;
using System.Text.Json;

namespace Users.API.Behaviors
{
    public class CachingBehavior<TRequest, TResponse>
        : IPipelineBehavior<TRequest, TResponse>
        where TRequest : notnull
    {
        //private readonly IMemoryCache _cache;
        private readonly IDistributedCache _cache;

        private readonly ILogger<
            CachingBehavior<TRequest, TResponse>>
            _logger;

        public CachingBehavior(
            IDistributedCache cache,
            ILogger<
                CachingBehavior<TRequest, TResponse>> logger)
        {
            _cache = cache;
            _logger = logger;
        }

        //public async Task<TResponse> Handle(
        //    TRequest request,
        //    RequestHandlerDelegate<TResponse> next,
        //    CancellationToken cancellationToken)
        //{
        //    if (request is not ICacheable cacheable)
        //    {
        //        return await next();
        //    }

        //    if (_cache.TryGetValue(
        //        cacheable.CacheKey,
        //        out TResponse? cachedResponse))
        //    {
        //        _logger.LogInformation(
        //            "Cache Hit: {CacheKey}",
        //            cacheable.CacheKey);

        //        return cachedResponse!;
        //    }

        //    _logger.LogInformation(
        //        "Cache Miss: {CacheKey}",
        //        cacheable.CacheKey);

        //    var response = await next();

        //    _cache.Set(
        //        cacheable.CacheKey,
        //        response,
        //        TimeSpan.FromMinutes(
        //            cacheable.ExpirationMinutes));

        //    return response;
        //}

        public async Task<TResponse> Handle(
            TRequest request,
            RequestHandlerDelegate<TResponse> next,
            CancellationToken cancellationToken)
        {
            if (request is not ICacheable cacheable)
            {
                return await next();
            }

            var cachedData = await _cache.GetStringAsync(
        cacheable.CacheKey,
        cancellationToken);

            if (!string.IsNullOrEmpty(cachedData))
            {
                _logger.LogInformation(
                    "Cache Hit: {CacheKey}",
                    cacheable.CacheKey);

                return JsonSerializer
                    .Deserialize<TResponse>(cachedData)!;
            }

            _logger.LogInformation(
                "Cache Miss: {CacheKey}",
                cacheable.CacheKey);

            var response = await next();

            var serializedResponse =
                JsonSerializer.Serialize(response);

            await _cache.SetStringAsync(
                cacheable.CacheKey,
                serializedResponse,
                new DistributedCacheEntryOptions
                {
                    AbsoluteExpirationRelativeToNow =
                        TimeSpan.FromMinutes(
                            cacheable.ExpirationMinutes)
                },
                cancellationToken);

            return response;
        }
    }
}