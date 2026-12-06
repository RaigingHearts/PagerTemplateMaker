# Legacy Branch Recovery Audit: Issue #6

## Purpose

Record the recovery review of the historical branch
`feature/issue-6-json-reader-adapter` before any branch-pruning decision.

This is a source-level recovery audit, not a claim that the old branch's
commit history was merged or preserved as ancestors in the current branch.

## Compared revisions

- Historical branch: `feature/issue-6-json-reader-adapter`
- Historical branch tip: `0c74f488c697945512a5323dda83da160fedeaa3`
- Current integration branch: `feature/issue-10-dev-case-detector`
- Current integration tip: `63f14cab6d8db1128ba34645c2bb42d74c97590b`
- Common ancestor reported by the comparison: `702d16f`
- Historical branch-only commits reported by the comparison: 50

The branches have diverged. The historical branch-only commits are not
ancestors of the current integration tip. Their code must therefore be
assessed by functional and source comparison, not by ancestry alone.

## Functional mapping observed

| Historical component / responsibility | Current location or replacement | Assessment |
|---|---|---|
| `app_adapters.py` | `modules/foundation/app_adapters.py` | Adapter implementation exists in the current tree |
| `json_reader.py` | `modules/foundation/json_reader.py` | Generic JSON reader compatibility API exists |
| `legacy_backends.py` | `modules/foundation/legacy_backends.py` | Backend implementation exists and has subsequent hardening |
| `preview_data.py` | `modules/preview/preview_data.py` | Preview data transformation exists with current tests |
| `dev_case_detector.py` | `modules/preview/dev_case_detector.py` | Detector exists; current version adds link/reparse-point checks |
| `app_logging.py` | `modules/foundation/loggerconfig.py`, `modules/foundation/logmessages.py` | Logging responsibilities are represented in the current foundation modules |
| `bundled_preview_service.py` | Current GUI preview flow, including `main.py` preview-data loading | Responsibility is integrated into the GUI flow |
| `dev_preview_service.py` | Current developer-case preview flow in `main.py` | Responsibility is integrated into the GUI flow |
| `template_processor.py` | Current template rendering in `main.py` and marker utilities under `modules/templates/` | Rendering responsibility exists, but the old service boundary is not retained unchanged |

## Test evidence located in the current tree

The current tree contains focused tests covering, among other things:

- JSON reader delegation and error handling:
  `tests/test_main_json_reader.py`
- Preview data transformation:
  `tests/test_preview_data.py`
- Developer-case detection and GUI selection:
  `tests/test_dev_case_preview_ui.py`
- File-I/O adapter use by the GUI:
  `tests/test_main_io_adapters.py`
- Template bundle persistence and static hierarchy:
  `tests/test_template_bundle.py`
- Preview rendering, CSS, JavaScript, and relative assets:
  `tests/test_gui.py`

These tests support the existence of corresponding current behavior. They do
not, by themselves, prove one-to-one equivalence with every historical test.

## Architectural differences and caveats

The historical branch separated several preview responsibilities into
GUI-independent service modules. In the current implementation, some of
those responsibilities are integrated into `main.py`. The current code
therefore does not preserve every historical service boundary.

This is an architectural change, not evidence by itself of a missing user
feature. Whether to restore further GUI-independent service boundaries is a
separate maintainability/design decision and is not part of this recovery
record.

The template processor also changed shape: rendering is performed in the
current GUI preview flow, while marker-related functionality is represented
under `modules/templates/`. This is not a byte-for-byte or API-compatible
carry-forward of the historical module.

## Audit conclusion

At the level of the functional areas inspected, corresponding current
implementations or replacements were found. No specific user-facing feature
loss was established by this comparison.

However, this review did **not** perform a complete commit-by-commit semantic
audit of all 50 historical branch-only commits, nor a one-to-one comparison
of every historical test, fixture, and behavior. Consequently, it does not
certify that every historical change has been recovered.

## Branch-pruning decision

Do not delete `feature/issue-6-json-reader-adapter` solely on the basis of
this document.

Before deletion, complete the remaining checks:

1. Review the full list of 50 historical branch-only commits and classify
   each as implemented, superseded, intentionally dropped, or unresolved.
2. Compare historical tests and fixtures with current tests and identify any
   behavior without current coverage.
3. Confirm that any intentionally removed GUI-independent service boundary
   is an accepted design decision.
4. Verify the local and remote branch tips and confirm no uncommitted work
   or unique assets remain.

Until those checks are complete, retain both the historical branch and its
remote counterpart.
