# CATARSIS Remote — Security model

## Unattended access

Unattended access means that an already enrolled viewer can reconnect without a person at the host approving every session. It does not mean anonymous or passwordless access.

Required safeguards:
- Initial enrollment requires a one-time code displayed by the host installer/setup UI.
- The host administrator explicitly enables unattended access during setup.
- Each viewer has an individual cryptographic identity.
- Device revocation takes effect on the next control-plane check and invalidates outstanding session tickets.
- Session tickets are short-lived, scoped to one host and one viewer, and cannot be reused.
- Remote-control sessions are visible on the host.
- The host can disable remote input or all remote access locally.

## Authentication and transport

- HTTPS/WSS for control-plane traffic.
- DTLS-SRTP for WebRTC media.
- Short-lived TURN credentials.
- No credentials or private keys in source control, logs, crash reports, or client configuration files.
- Host private keys protected with Windows DPAPI.
- Server secrets supplied through deployment environment/secret storage.

## Permission separation

The product must distinguish:
- View screen.
- Control mouse and keyboard.
- Transfer files to host.
- Receive files from host.
- Manage host settings.

Permissions are granted per viewer device and can be revoked independently.

## Audit events

Record at minimum:
- Device enrolled or revoked.
- Authentication success/failure.
- Session started/ended.
- Viewer identity and host identity.
- Permission changes.
- File-transfer metadata (direction, filename, size, result), not file contents.

Do not log passwords, tokens, private keys, or screen contents.

## Explicit non-goals

- Hidden or disguised remote-control processes.
- Credential theft, keylogging, or collection of unrelated user data.
- Bypassing Windows UAC or security controls.
- Installing without administrator knowledge.
- Concealing active remote-control sessions.
