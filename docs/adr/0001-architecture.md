# ADR 0001: Layered architecture with a Qt-free core

Status: accepted (2026-12-15)

## Context

Netrix takes topology data from three sources (native designer, Packet Tracer files, images)
and must analyse it and generate Cisco IOS configuration. The analysis must be testable without
a GUI, and the GUI must never contain networking logic.

## Decision

- Four layers, dependencies pointing down only: `gui | importers` → `app` → `core`.
- `netrix.core` and `netrix.app` never import Qt. Both rules are enforced by import-linter.
- Every project change is a command applied by the application layer (undo/redo for free;
  importers use the same path after the user reviews a candidate topology).
- Configuration is generated in two steps: model → intended configuration (data) → IOS 15
  text via Jinja2 templates. Validation runs on data, not on CLI text.
- Projects are versioned JSON (`.netrix`); no SQLite in the first release.
- UI strings are English in source and translated with Qt Linguist; Turkish is the default.
- Two presentation modes (Education, Professional) change only presentation.

## Consequences

Core logic is fully unit-testable; adding a new input source does not touch the core.
The GUI needs a small bridge (`netrix.gui.bridge`) to turn model events into Qt signals.
