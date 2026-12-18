# CATARSIS Remote — Architecture

## Goals

Build a Windows 10 remote desktop product with full interactive control over the public internet. The host may accept unattended sessions, but only from previously enrolled and authorized viewer devices.

## Components

### 1. Host Agent (Windows 10)

A signed, normally installed Windows Service. It starts with Windows, reconnects to the control plane, and exposes only the capabilities enabled by local policy.

Responsibilities:
- Device enrollment and certificate/key storage using Windows DPAPI.
- Outbound authenticated connection to the signaling service.
- Screen capture through supported Windows capture APIs.
- Video encoding through Media Foundation where available.
- Input injection through documented Windows APIs, subject to the active interactive session.
- File transfer only after an explicit transfer action.
- Local audit log and visible connected-session indicator.

The service is not designed to hide itself. Installation, removal, and policy changes require local administrator rights.

### 2. Viewer (Windows desktop)

A WPF desktop application.

Responsibilities:
- Sign in to the CATARSIS account.
- List devices belonging to the account.
- Establish an authenticated session.
- Display the remote screen and send user-generated mouse/keyboard events.
- Start and stop explicit file transfers.
- Show connection quality and session security state.

### 3. Control Plane

An ASP.NET Core service hosted separately from the Windows host.

Responsibilities:
- Account authentication and device registry.
- One-time device enrollment.
- Short-lived session tickets.
- WebSocket signaling for WebRTC negotiation.
- Revocation of devices and sessions.
- Rate limits, audit events, and health endpoints.

The control plane does not need to receive desktop video when a direct peer-to-peer connection is possible.

### 4. Connectivity

Preferred path:
1. Viewer and host authenticate to the control plane over HTTPS/WSS.
2. The control plane exchanges WebRTC offer/answer and ICE candidates.
3. Peers establish DTLS-SRTP media transport.
4. If direct connectivity fails, traffic uses an authenticated TURN relay.

TURN credentials are short-lived and issued by the control plane. Do not expose permanent TURN credentials in the client.

## Technology choices

| Area | Initial choice |
|---|---|
| Host service | C# / .NET 10 |
| Viewer | WPF / .NET 10 |
| Control plane | ASP.NET Core |
| Signaling | WebSocket |
| Media transport | WebRTC |
| Screen capture | Windows Graphics Capture, with a documented fallback |
| Video encoding | Media Foundation H.264 where supported |
| Local secret storage | Windows DPAPI |
| Server persistence | PostgreSQL in production |
| Tests | xUnit plus protocol/integration tests |

.NET 10 is the initial target for new development. Windows 10 support must be validated against the exact Windows 10 build and runtime installed on the target machine before release.

## Repository layout

```text
remote/
  host/
    Catarsis.Remote.Host.sln
    Service/
    Capture/
    Input/
    Security/
  client/
    Catarsis.Remote.Client.sln
    Desktop/
    Connection/
    UI/
  server/
    Catarsis.Remote.Server.sln
    Api/
    Signaling/
    Auth/
  shared/
    Protocol/
    Contracts/
  tests/
    Host.Tests/
    Server.Tests/
    Protocol.Tests/
```

## Delivery milestones

1. **Foundation:** solution structure, configuration, logging, health checks, CI build.
2. **Enrollment:** account authentication, one-time pairing, device revocation, DPAPI-backed host identity.
3. **Signaling:** authenticated WebSocket signaling, short-lived session tickets, reconnect behavior.
4. **Media:** WebRTC screen stream, adaptive bitrate, TURN fallback.
5. **Interaction:** mouse/keyboard control with host-side policy and visible session indicator.
6. **Transfers:** explicit file send/receive with size limits and audit events.
7. **Hardening:** threat model, abuse/rate-limit tests, installer signing, upgrade/uninstall, Windows 10 compatibility tests.

## Deployment boundary

The existing CATARSIS web application, Discord bot, Figura backend, and Altare deployment are separate systems. CATARSIS Remote must not change their ports, environment variables, Docker configuration, data volumes, or deployment branches.
