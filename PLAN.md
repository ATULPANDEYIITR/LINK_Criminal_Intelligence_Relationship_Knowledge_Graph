# Delivery plan

## Project scope

Build LINK as a provenance-first, analyst-operated criminal-intelligence relationship graph for lawful case research. The initial implementation will be a self-contained Python API, SQLite-backed graph store, and responsive browser interface. It will support documenting entities and explicitly sourced relationships, exploring graph connections, and reviewing an audit trail.

The application will not make guilt, criminality, threat, or recidivism predictions; rank people; infer relationships from personal attributes; or recommend enforcement actions. Every recorded assertion must retain source provenance and an uncertainty/verification label. The bundled dataset will be fictional and clearly marked as synthetic.

## Definition of done

- [ ] A documented local setup starts the application from a clean checkout.
- [ ] Typed entities, source records, and relationships persist transactionally in SQLite.
- [ ] Each entity and relationship is linked to a source record.
- [ ] Search, graph overview, graph traversal/path exploration, and dashboard metrics work.
- [ ] Input validation, bounded pagination, safe error responses, and audit events cover write operations.
- [ ] Production mode refuses to start without an API credential; development mode is explicit.
- [ ] The browser interface is responsive, keyboard accessible, and usable on desktop and mobile.
- [ ] Only fictional sample data is shipped; no real-person data is embedded.
- [ ] Unit and API tests cover validation, persistence, provenance, audit behavior, authorization, and graph paths.
- [ ] CI installs the project, runs lint/type or syntax checks as configured, and executes the test suite.
- [ ] Container deployment configuration uses a non-root runtime and persistent storage.
- [ ] README, CHANGELOG, .env.example, .gitignore, architecture, security, and operator documentation are complete.
- [ ] A clean-checkout verification is performed where network and runtime access permit.
- [ ] A release tag is created only if the connected GitHub tooling exposes a safe tag-writing operation.

## Prioritized milestones

1. **Foundation and safeguards** — configuration, database schema, typed domain models, authentication boundary, audit trail, and synthetic data.
2. **Core graph service** — entity/source/relationship APIs, query/search, dashboard metrics, and bounded shortest-path traversal.
3. **Analyst interface** — responsive dashboard, graph visualization, search, and source/relationship inspection.
4. **Quality and delivery** — tests, CI, packaging, container configuration, and operational/security documentation.
5. **Verification** — run the suite, perform API/UI smoke checks, inspect the final diff and repository status, and record any environment or access blockers.

## Engineering decisions

- Use FastAPI for a typed HTTP API and SQLite for a zero-service local deployment. Keep the graph representation explicit and portable rather than requiring a paid graph database.
- Use UUID identifiers, foreign-key constraints, JSON validation, confidence/verification labels, and append-only audit records.
- Require provenance records for assertions. Preserve disputed/unverified states rather than silently treating them as facts.
- Keep the interface dependency-light with semantic HTML, CSS, and browser-native JavaScript.
- Make the default sample dataset synthetic and idempotent. Do not import, scrape, or enrich real-person records.
- Do not add a license, paid dependency, external data feed, or cloud resource.
