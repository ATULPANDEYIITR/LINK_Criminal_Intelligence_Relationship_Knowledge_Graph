# Security and responsible-use guidance

## Existing controls

- Production mode requires a non-placeholder API key of at least 32 characters.
- Protected routes use a bearer token checked with constant-time comparison.
- Request bodies are limited to 1 MiB when a content-length header is present.
- Strict schemas reject unknown fields and validate enums, URLs, lengths, and confidence ranges.
- SQL uses bound parameters for untrusted values.
- Foreign keys enforce source and node referential integrity.
- Audit records are append-only through database triggers.
- Audit metadata omits record labels, summaries, and raw field values.
- Browser responses include security headers; API responses disable caching.
- CORS is off by default and can be explicitly allowlisted.
- Container runtime uses a non-root user, dropped capabilities, no-new-privileges, a read-only root filesystem, and a persistent data volume.
- Ignore rules exclude environment, key, database, cache, and build files.

## Deployment checklist

- Generate and protect a unique random API key of 32+ characters.
- Use `LINK_APP_ENV=production` and `LINK_SEED_DEMO=false`.
- Keep the service on loopback behind a TLS reverse proxy unless a reviewed network design requires otherwise.
- Restrict proxy access to approved users and networks.
- Store SQLite on durable, access-restricted storage.
- Back up the database regularly and test restore procedures.
- Monitor host, proxy, and application logs. The SQLite audit table is not a tamper-proof external log.
- Patch the host, base image, Python runtime, and dependencies after review.
- Define lawful basis, data retention, correction, deletion, and legal-hold procedures before adding operational data.

## Data handling

Process only information the operator is authorized to use. Minimize personal information, especially sensitive or special-category data. Preserve source origin and limitations. Use neutral labels and distinguish reported, corroborated, and disputed statements. A source reliability or confidence value must not be treated as a person's risk score.

The included sample dataset is synthetic. Do not merge it into production data.

## Security limitations

LINK is a local-first starter application, not a certified case-management system. It does not currently include individual accounts, role-based permissions, MFA, field-level authorization, multi-tenant isolation, API-key rotation, database-file encryption, or tamper-resistant remote audit storage. A shared bearer key is not a user identity system.

The request-size guard checks the declared content length. A production reverse proxy must also enforce request-size, connection, and timeout limits. The browser token is held in page memory, but compromised devices, browser extensions, and untrusted workstations are outside this app's security boundary.

## Incident response

If a credential may have been exposed, revoke or rotate it at the deployment boundary. Review application, host, and proxy logs. Assess access to the SQLite database and backups, and preserve relevant incident evidence. Never post replacement credentials in source files, commits, or issue discussions.
