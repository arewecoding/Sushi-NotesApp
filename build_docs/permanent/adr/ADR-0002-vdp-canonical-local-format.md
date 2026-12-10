# ADR-0002: `.vdp` Is the Canonical Local Working Format

Status: Accepted
Date: 2026-08-07
Deciders: Arew3y (direct consequence of ADR-0001)

## Context

`open-questions.md` (Q2) flagged uncertainty: SUSHI-6/SUSHI-238 assume `.vdp`, but SUSHI-12 separately asks whether Sushi needs "a portable single-file note package," raising doubt about whether `.vdp`-as-directory is really the settled canonical format or whether a single-file format might replace it.

Checking SUSHI-12 directly resolved most of this: it's filed under the **"Cloud Infra & System Design"** Linear project, not "Vadapav V2 — Base App" where SUSHI-5/6/8/9/238 all live. Its own scope explicitly excludes "implementing the full packaging system before the format decision is made" and frames the question as being about a *bundling/export* container ("note JSON plus resources"), not the working format the running app manipulates.

## Decision

`.vdp` — a plain, uncompressed pseudo-directory, per the foundation plan's Part 2.5 — is the canonical local **working** format. This isn't a new decision so much as confirmation: ADR-0001 already commits to the kernel/plugin/`.vdp` target, and `.vdp` is that target's persistence model by definition.

SUSHI-12's "portable single-file note package" is a **separate, non-blocking question** about export/sharing/backup packaging — plausibly a zip-or-similar wrapper built *from* `.vdp` directories, matching the foundation plan's already-deferred export-step design. It does not need to be resolved before foundation or Calendar work proceeds.

## Alternatives Considered

- **Treat SUSHI-12 as casting doubt on `.vdp` itself and block on resolving it first.** Rejected — project placement and scope language both point to export/portability, not canonical storage. Blocking on it would stall foundation work over a question that doesn't actually touch the working format.

## Consequences

- No change to Part 2.5 of the foundation plan.
- SUSHI-12 remains open and unblocking; revisit it whenever export/sharing work is actually prioritized, independent of foundation-phase sequencing.
- If SUSHI-12's research later concludes the single-file package *should* be the canonical working format after all (contradicting the read above), that reopens this ADR — flag it explicitly rather than letting the two formats quietly drift apart.
