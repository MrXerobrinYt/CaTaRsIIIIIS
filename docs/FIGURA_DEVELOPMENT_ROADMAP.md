# Figura Backend — development roadmap

This roadmap applies to the existing Figura Unchained-compatible backend. The public API and WebSocket wire format must remain compatible unless a deliberate protocol change is documented and tested.

## Current implementation

- aiohttp HTTP server and WebSocket endpoints: `/ws`, `/api/ws`, and legacy `/api//ws`.
- Registration and login: `POST /api/auth/register`, `POST /api/auth/login`.
- JWT-based account authentication and account bans.
- User profile and avatar endpoints, including legacy avatar routes.
- Temporary badges, reports, asset serving, and health/version/limits endpoints.
- SQLite persistence in `data/users.db`; avatar files are stored separately.
- Addon version enforcement is intentionally disabled in `addon_version_status`; missing and older version headers are accepted. Authentication, bans, rate limits, and payload validation remain separate controls.

## Development rules

1. Keep all work on `chore/figura-backend-modernization`; do not push changes to `main`.
2. Preserve existing route names, response shapes, toast payloads, and WebSocket packet format.
3. Never change the live database schema without a migration and a backup/restore test.
4. Never log passwords, password hashes, JWTs, Discord tokens, or avatar contents.
5. Add regression tests before changing authentication, profile, avatar, or WebSocket behavior.
6. Verify both direct backend routes and the Altare gateway proxy, including WebSocket upgrades.
7. Do not deploy a breaking change to the live Altare app until CI passes and the persistent `/app/data` directory is backed up.

## Proposed milestones

### 0 — Compatibility and reliability (first)
- Lock in the intentionally disabled addon-version gate with tests.
- Test missing, old, and malformed addon-version headers on HTTP and WebSocket paths.
- Add gateway integration tests for ordinary HTTP requests, query strings, and WebSocket upgrade/close behavior.
- Verify graceful shutdown and child-process restart behavior.
- Check proxy real-IP handling against the actual Altare network path.

### 1 — Accounts and security
- Review password hashing parameters and token validation/expiry.
- Add tests for duplicate registration, invalid UUID/name pairs, banned users, expired tokens, and login throttling.
- Add safe account-management and recovery behavior only after the client protocol is known.

### 2 — Profiles and avatars
- Validate upload size, compressed and uncompressed limits, file type, and UUID ownership.
- Test atomic avatar writes and cleanup of stale files/hashes.
- Add profile metadata only in a backward-compatible response extension.

### 3 — WebSocket stability
- Test reconnects, heartbeats, disconnect cleanup, per-IP limits, and subscription limits.
- Add bounded metrics for active sessions and rejected connections.
- Preserve the existing Figura packet format.

### 4 — Assets, badges, and moderation
- Make asset sync observable and resilient to GitHub API failures.
- Add admin-only moderation operations with audit logs.
- Keep all moderation actions permission-checked and rate-limited.

### 5 — CATARSIS administration
- Add authenticated, read-only diagnostics for online users, backend version, asset sync state, and database health.
- Keep panel credentials separate from Figura account credentials.
- Do not expose private account data or tokens in the panel.

## Acceptance checks for each milestone

- Python 3.11 compile check passes.
- Unit and HTTP integration tests pass.
- WebSocket compatibility tests pass.
- Existing Figura Unchained client can connect, authenticate, fetch a profile, and fetch an avatar.
- Existing SQLite data remains readable after update and rollback.
- Altare gateway health and Figura health both return success.
