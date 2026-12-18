# CATARSIS Remote

CATARSIS Remote is a Windows remote-support system for computers owned or administered by the operator.

## Initial scope

- Windows 10 host agent installed as a normal Windows Service.
- Desktop viewer for Windows.
- Internet connectivity through an authenticated signaling service and TURN relay when direct peer-to-peer connectivity is unavailable.
- Unattended access only after explicit one-time enrollment and authorization of the viewer.
- Visible service status and an on-screen/tray session indicator.
- Screen viewing, remote mouse/keyboard input, and explicit file-transfer actions.

## Security rules

- No hidden installation, stealth, persistence tricks, or bypass of Windows security prompts.
- No default/shared password or hard-coded secret.
- Pairing requires a one-time enrollment code and approval by an administrator during setup.
- Every session is authenticated, encrypted, and audit-logged.
- Remote input and file transfer can be disabled independently.
- The host displays a persistent session indicator while remote control is active.

## Project layout

- `host/` — Windows Service and host-side capture/input components.
- `client/` — Windows desktop viewer.
- `server/` — signaling and device-authentication service.
- `shared/` — protocol contracts and shared models.
- `tests/` — unit and integration tests.

The first milestone is a secure pairing and connectivity prototype. Screen streaming and input control are added only after the authentication and session lifecycle are tested.
