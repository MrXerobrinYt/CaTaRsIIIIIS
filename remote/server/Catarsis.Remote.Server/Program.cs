var builder = WebApplication.CreateBuilder(args);

builder.Services.AddProblemDetails();
builder.Services.AddHealthChecks();

var app = builder.Build();

app.UseExceptionHandler();
app.MapHealthChecks("/health");

app.MapGet("/", () => Results.Ok(new
{
    service = "CATARSIS Remote Control Plane",
    status = "starting",
    stage = "foundation",
    note = "Remote sessions are not enabled in this scaffold."
}));

app.Run();

public partial class Program;
