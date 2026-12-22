<!--
Sync Impact Report
- Version change: initial → 1.0.0
- Modified principles: none (initial constitution)
- Added principles: I. Spec-Driven Development; II. Incremental Development; III. Modular Architecture; IV. AI Engineering; V. Quality and Testing; VI. Security and Reliability; VII. Observability; VIII. Verifiable Learning
- Added sections: Project Mission; Delivery and Compliance
- Removed sections: none
- Follow-up TODOs: confirm the original ratification date
-->
# WhatsApp AI Platform Constitution

## Core Principles

The project MUST advance both goals with equal importance: build a modular intelligent
assistance platform for microentrepreneurs, and serve as a practical laboratory for
software and AI engineering. Product decisions and increments MUST state how they serve
at least one goal and MUST NOT systematically neglect either goal.

### I. Spec-Driven Development
Every feature MUST have an approved specification before implementation. Requirements
MUST include verifiable acceptance criteria. Changes to behavior MUST update the
corresponding specifications. Implementation MUST remain within approved scope; newly
discovered work requires an approved specification change before it is built.

### II. Incremental Development
Each increment MUST address a real problem and leave the application functional and
testable. The project MUST avoid speculative complexity and introduce a technology only
when a concrete need is documented. Each increment MUST be small enough to validate its
behavior and explain its engineering decisions.

### III. Modular Architecture
Business rules, infrastructure, AI capabilities, and communication channels MUST have
clear boundaries. The application core MUST NOT depend directly on WhatsApp. External
providers MUST be replaceable through defined interfaces. Specialized workflows MUST
maintain independent state when their lifecycle or consistency requirements differ.

### IV. AI Engineering
Outputs from language models MUST be treated as potentially incorrect. Business rules
MUST be checked deterministically where possible. Programmatic consumers MUST receive
structured outputs when practical, with schema and domain validation. Models MUST NOT
execute operations directly: every proposed operation MUST pass validation and
authorization, and sensitive operations MUST require human confirmation when applicable.

### V. Quality and Testing
Behavior MUST be covered by unit, integration, and end-to-end tests as appropriate to
the change. Test plans MUST include positive, negative, and failure scenarios, and
regression tests MUST protect corrected behavior. AI features MUST define task-specific
evaluation criteria. Automated checks MUST be reproducible and MUST avoid paid services
when a suitable local or deterministic substitute exists.

### VI. Security and Reliability
Credentials and user information MUST be protected, and access MUST enforce tenant or
user data isolation. Designs MUST account for authorization, idempotency, concurrency,
and integration failures where relevant. Sensitive operations MUST require explicit
human confirmation when the impact or uncertainty warrants it. Logs and stored data
MUST be limited to what the operation needs.

### VII. Observability
Operations MUST be traceable across relevant application boundaries. The system MUST
record failures and material decisions in a way that supports diagnosis without
exposing sensitive information. As the project evolves, it MUST introduce metrics for
quality, cost, and latency when those measures can guide decisions or reveal regressions.

### VIII. Verifiable Learning
Each increment MUST document the problem solved, engineering concepts studied,
technologies used, reasons for technical decisions, alternatives considered, known
limitations, and steps to reproduce and validate the results. Learning claims MUST be
supported by reproducible procedures or observed outcomes.

## Project Mission

The platform exists to provide modular intelligent assistance to microentrepreneurs and
to make engineering practice visible and verifiable. Specifications and increment
reviews MUST consider both product value and learning value. The project MUST favor
useful, working increments that connect these goals without requiring every individual
feature to serve both directly.

## Delivery and Compliance

Before implementation, an increment MUST have an approved specification and acceptance
criteria. During implementation, changes MUST preserve modular boundaries and remain
within the approved scope. Before an increment is considered complete, its acceptance
criteria MUST be checked, relevant automated tests MUST pass, and its learning record
MUST include the material listed in Verifiable Learning. Any unmet criterion or known
limitation MUST be recorded with its impact.

## Governance

This constitution governs project specifications, implementation, reviews, and
engineering records. When another project document conflicts with it, the conflict MUST
be resolved by amending the document or this constitution before the affected work is
accepted.

Amendments MUST be proposed as documented changes that explain the motivation, affected
principles, compatibility impact, and any required follow-up. The project owner MUST
review and approve an amendment before it takes effect. The amendment MUST update the
version and last-amended date, and any changed requirements MUST be reflected in
dependent specifications before implementation proceeds.

Constitution versions use semantic versioning: MAJOR for incompatible governance
changes or removals, MINOR for new principles or materially expanded obligations, and
PATCH for clarifications that do not change obligations. Every feature specification
and implementation review MUST check compliance with this constitution. Reviewers MUST
record and resolve violations or document an approved amendment before accepting the
work.

**Version**: 1.0.0 | **Ratified**: TODO(RATIFICATION_DATE): confirm original adoption date | **Last Amended**: 2026-12-22
