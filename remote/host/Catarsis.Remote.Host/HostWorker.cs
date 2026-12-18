namespace Catarsis.Remote.Host;

public sealed class HostWorker(ILogger<HostWorker> logger) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        logger.LogInformation(
            "CATARSIS Remote Host service started. Remote access remains disabled until enrollment is implemented.");

        try
        {
            await Task.Delay(Timeout.InfiniteTimeSpan, stoppingToken);
        }
        catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
        {
            // Normal Windows Service shutdown.
        }

        logger.LogInformation("CATARSIS Remote Host service stopped.");
    }
}
