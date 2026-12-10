# Target Code Organization

- Status: Accepted direction; incremental migration
- Accepted: 2026-07-12
- Tracking: SUSHI-013 through SUSHI-018

## Purpose

Sushi will use domain-oriented packages so that notes, vault operations, PDF,
search, RAG, canvas, and agents can evolve independently. This is a migration
target, not permission for a big-bang directory move.

## Dependency direction

```text
Frontend component → typed IPC client → Python IPC command
                                           ↓
                                  application coordinator
                                           ↓
                                      domain service
                                           ↓
                                      infrastructure
```

Dependencies must not point back upward. Cross-domain workflows belong in an
application coordinator or use explicit application events. Domain services do
not import IPC commands and infrastructure does not import domain services.

## Python target

```text
sushi/
├── __init__.py                 # Temporary compatibility/bootstrap facade
├── __main__.py                 # Process entry point only
├── application/
│   ├── bootstrap.py            # Composition root and lifecycle
│   ├── container.py            # Singleton service registration
│   ├── coordinators/           # Explicit cross-domain workflows
│   └── events/                 # Typed domain-event publication
├── ipc/
│   ├── registry.py             # One shared PyTauri Commands instance
│   ├── errors.py               # Boundary error translation
│   └── commands/               # Thin handlers grouped by domain
├── domains/
│   ├── notes/
│   ├── vault/
│   ├── pdf/
│   ├── search/
│   ├── rag/
│   ├── canvas/
│   └── agents/
├── infrastructure/
│   ├── filesystem/
│   ├── database/
│   ├── configuration/
│   └── logging/
└── shared/                     # Small dependency-free primitives only
```

Each domain may contain its own models, service, repository contract,
migrations, and tests. A domain should not be split among global `models/`,
`services/`, and `repositories/` directories.

## Frontend target

```text
src/lib/
├── app/                        # Bootstrap and application shell
├── features/
│   ├── notes/
│   ├── file-tree/
│   ├── editor/
│   ├── search/
│   ├── pdf/
│   ├── canvas/
│   ├── chat/
│   └── settings/
├── ipc/
│   ├── invoke.ts
│   ├── generatedTypes.d.ts
│   └── clients/                # Typed clients grouped by domain
└── shared/                     # Reusable UI and dependency-free utilities
```

Feature-local components, UI stores, controllers, and types stay together.
Raw command strings remain confined to `ipc/clients`. Routes remain thin.

## Rust targets

The Tauri Rust crate remains a thin shell. It may extract `python.rs` and
`tauri_builder.rs` when bootstrap responsibilities grow, but business logic
does not move into the shell.

The canvas engine already has focused Rust modules. It should be grouped into
`model`, `tools`, `geometry`, `history`, `viewport`, and `persistence` only when
module growth or coupling makes those groups useful.

## Migration constraints

1. Preserve every Python module import through a compatibility facade while
   consumers migrate.
2. Preserve every IPC command name and payload shape.
3. Move one domain at a time and run architecture and behavior tests after
   every move.
4. Do not combine structural moves with behavior changes.
5. Delete compatibility imports only after repository-wide reference checks.

## Phases

1. Guardrails and target architecture.
2. Split the Python IPC command registry by domain.
3. Extract self-contained Python domains: PDF, then RAG and agents.
4. Extract notes and vault after data-integrity tests exist.
5. Reorganize frontend vertical slices from lowest to highest risk.
6. Clean the Rust shell and evaluate canvas module grouping.
