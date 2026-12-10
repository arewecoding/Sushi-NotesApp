# Sushi Build Memory

`build_docs` is the internal engineering memory for Sushi. It records how the
project was investigated, designed, built, operated, and changed. User-facing
and canonical product documentation belongs in [`../documentation`](../documentation/README.md).

## Structure

```text
build_docs/
├── README.md
├── PROJECT_BOARD.md
├── permanent/
│   ├── architecture/  # System boundaries, data flows, and architecture records
│   ├── build/         # Preserved implementation reports and build knowledge
│   ├── ideas/         # Proposals that have not necessarily been approved
│   ├── operational/   # Known issues, diagnostics, release and support knowledge
│   ├── plans/         # Durable implementation plans generated via /ce-plan
│   ├── project/       # Project briefs, roadmaps, and durable planning context
│   ├── research/      # Investigations, comparisons, audits, and recommendations
│   └── solutions/     # Compound engineering learnings captured via /ce-compound
└── sessions/
    └── YYYY-MM-DD-topic/
        ├── README.md  # Session goal, result, decisions, and follow-ups
        ├── logs/      # Relevant excerpts, never credentials or full noisy logs
        ├── reports/   # Temporary analysis produced during the session
        └── patches/   # Optional patch/diff artifacts needed for review
```

Directories under `sessions/` are working records. They may be deleted after
their useful conclusions have been promoted into `permanent/`. Permanent files
should be edited deliberately and remain useful without the original session.

## Working rules

1. Open or update an issue in the Linear **Sushi** team before substantial
   work. `PROJECT_BOARD.md` contains links and migration history only.
2. Create a dated session directory when work needs logs, experiments, or
   intermediate reports. Small documentation-only changes do not need one.
3. Do not place secrets, API keys, personal vault content, generated binaries,
   dependency trees, or complete debug logs here.
4. At the end of a session, summarize the result and link the relevant Linear
   issue.
5. Promote reusable conclusions to the appropriate `permanent/` section.
6. Move stable user/developer guidance to `documentation/`; link to it rather
   than maintaining two canonical copies.

## Artifact states

- **Session:** provisional evidence or intermediate output.
- **Permanent:** reviewed engineering memory worth retaining.
- **Official:** current, canonical guidance in `documentation/`.
- **Superseded:** retained only when historically useful and clearly marked at
  the top with a link to its replacement.
