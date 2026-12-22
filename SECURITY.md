# Security Policy

## Project Status

EnquiryOS is currently in pre-release development (v0.x / Module build phase). No production pilot or hosted multi-tenant deployment is active yet.

---

## Reporting a Vulnerability

If you discover a security vulnerability—especially involving tenant isolation, authentication/RBAC bypass, prompt injection leading to unauthorized tool execution, credential leakage, or unsafe file parsing—please report it privately rather than opening a public GitHub issue.

- **Contact:** Open a private GitHub Security Advisory on the repository (or contact the maintainer directly via the repository profile).
- **What to include:**
  - Affected component, route, or module
  - Reproduction steps or proof of concept (using synthetic data only)
  - Potential impact (cross-tenant access, privilege escalation, unauthorized outbound send, financial miscalculation, etc.)

We aim to acknowledge reports within **72 hours** and keep reporters updated on triage and remediation.

---

## Security Boundaries in EnquiryOS

By design, EnquiryOS enforces:

1. **Tenant isolation:** Strict `organisation_id` scoping across database records, file storage, vector/keyword indices, caches, and background jobs.
2. **Untrusted input isolation:** Buyer messages, emails, images, audio transcripts, and uploaded PDFs cannot alter permissions, bypass approval gates, or inject arbitrary SQL/tool parameters.
3. **Human-in-the-loop authorization:** External sends and approved quotations require explicit revision-bound authorization by permitted staff roles.
4. **Secret hygiene:** Provider keys, channel tokens, and raw customer payloads must never appear in frontend bundles, routine logs, or public repositories.

For internal security implementation specs, see [docs/engineering/SECURITY.md](docs/engineering/SECURITY.md).
