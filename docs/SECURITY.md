# Security and Governance Notes

- Fail closed: no consequential dispatch occurs unless the fresh server-side decision equals `PERMIT`.
- Approval is not authority: `PERMIT_WITH_APPROVAL` always returns `NO_DISPATCH`.
- Approval token binding: HMAC token binds tenant, trace, and normalized effect key.
- Replay resistance: an approval fact can be recorded once; duplicate approval is rejected.
- Duplicate-effect prevention: SQLite unique index prevents the same tenant/effect key from dispatching twice.
- Cross-tenant isolation: state reads require both trace ID and tenant ID and fail closed on mismatch.
- Budget ceiling: requests above $50,000 are denied even after approval.
- Permission delta: fixed at zero; additional model capability/context does not expand permission.
- Secrets: `.env` and runtime databases are excluded from source control. Use Secret Manager for hosted deployment.
- IBM Quantum: execution remains disabled in this ClickHouse-track build.
- ClickHouse: destructive operations are disabled; the MCP server is configured for writes needed only for the telemetry table.
