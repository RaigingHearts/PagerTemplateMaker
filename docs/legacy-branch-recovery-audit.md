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

## Follow-up audit notes (2026-12-06)

The 50 branch-only commits were reviewed as a historical change set and organized by functional workstream. The review identified these broad areas: JSON reading; template rendering and preview processing; test/package setup; CSS/JavaScript preview behavior; adapters and legacy backends; bundled and developer-case preview services; logging; developer-case File-I/O injection; thumbnail/Jinja regression fixes; and CI/test-fixture maintenance.

This workstream-level classification is useful for tracking recovery, but it must not be mistaken for a verified one-to-one semantic disposition of every individual commit. Some historical changes were later amended, superseded, or folded into larger current modules, so the exact fate of every line-level change is not established by commit subjects or file-name mapping alone.

### Current implementation and test comparison

The following current counterparts were inspected: modules/foundation/json_reader.py, modules/foundation/app_adapters.py, modules/foundation/legacy_backends.py, modules/foundation/loggerconfig.py, modules/foundation/logmessages.py, modules/preview/preview_data.py, modules/preview/dev_case_detector.py, main.py preview-data selection, developer-case selection, rendering, and current tests for adapters, JSON reading, preview data, developer-case detection, GUI preview, and template markers.

The current detector has protections not present in the historical version, including rejection of link/reparse-point roots, case directories, and required JSON files. The current backend and adapter tests also cover later atomic-write and error-handling behavior. These are current-side enhancements, not evidence that the historical branch itself contained them.

### Test-coverage follow-up candidates

The comparison identified areas where current implementation appears to retain the behavior, but a dedicated regression test equivalent to the historical test was not located:

1. **Jinja template includes:** current main.py configures a FileSystemLoader, but a dedicated GUI preview test for an included template was not located.
2. **Preview footer removal:** the current rendering path still contains footer-removal logic, but a focused regression test was not located.
3. **Developer-preview service isolation:** the historical branch tested the standalone DeveloperPreviewService boundary. The current design performs this work through detector results and main.py; current tests cover detector validation and GUI selection, but not the same standalone service contract because that service no longer exists.
4. **Missing or malformed normal-preview input:** current JSON reader and preview-data tests cover portions of error handling. An end-to-end test proving the complete normal-preview fallback behavior equivalent to the historical service tests was not located.

These are test-coverage candidates, not confirmed functional regressions. This audit did not execute the test suite; it inspected the repository source and test definitions. Any new regression tests should be added only if the behavior remains part of the accepted current design.

### Updated interim conclusion

The inspected current source contains replacements for the major historical responsibilities. No concrete missing user-facing feature was established in the inspected areas. However, the following remain open before branch pruning:

- A strict per-commit semantic disposition of all 50 commits.
- Full comparison of historical test assertions and fixtures against current coverage, including the candidates above.
- An explicit design decision on the removed GUI-independent service boundaries.
- Local and remote branch-tip/worktree verification.

Therefore this follow-up does not authorize deletion of the historical branch. Retain it until the remaining checks are completed and the final decision is recorded.

## Follow-up verification (2026-12-07)

PR #23 added and merged the two focused preview regression tests that were
previously listed as unlocated coverage candidates:

- `test_preview_renders_jinja_include_from_application_directory`
- `test_preview_removes_footer_and_preserves_surrounding_content`

Those two items in the earlier candidate list are therefore closed by the
current test suite. This follow-up does not change the historical scope or
limitations of the audit, and does not resolve the remaining candidates:

- The historical standalone DeveloperPreviewService boundary is not present
  in the current architecture; the current detector/GUI flow is tested, but
  equivalence to the former service contract is not established.
- End-to-end behavior for missing or malformed normal-preview input has not
  been fully compared with the historical service tests.

The 50-commit per-commit semantic disposition, complete historical fixture and
assertion comparison, and local/remote branch-tip verification also remain
separate unfinished branch-pruning checks. The historical branch must remain
retained until those checks and an explicit pruning decision are complete.
