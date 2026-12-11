using MediatR;

namespace Users.API.Behaviors
{
    public class ExceptionBehavior<TRequest, TResponse>
        : IPipelineBehavior<TRequest, TResponse>
        where TRequest : notnull
    {
        private readonly ILogger<ExceptionBehavior<TRequest, TResponse>>
            _logger;

        public ExceptionBehavior(
            ILogger<ExceptionBehavior<TRequest, TResponse>> logger)
        {
            _logger = logger;
        }

        public async Task<TResponse> Handle(
            TRequest request,
            RequestHandlerDelegate<TResponse> next,
            CancellationToken cancellationToken)
        {
            try
            {
                return await next();
            }
            catch (Exception ex)
            {
                _logger.LogError(
                    ex,
                    "Exception occurred while handling {RequestName}",
                    typeof(TRequest).Name);

                throw;
            }
        }
    }
}