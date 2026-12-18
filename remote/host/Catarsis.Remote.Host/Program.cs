using Catarsis.Remote.Host;

var builder = Host.CreateApplicationBuilder(args);

builder.Services.AddWindowsService(options =>
{
    options.ServiceName = "CATARSIS Remote Host";
});

builder.Services.AddHostedService<HostWorker>();

await builder.Build().RunAsync();
