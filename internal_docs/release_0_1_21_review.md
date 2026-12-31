# Version 0.1.21 release and review record

Status: **release candidate; publication pending**.

The user authorized merging the implementation and publishing a new release.
[PR #61](https://github.com/rahuldave/nbinlineai/pull/61) merged as
`416c0eb6d0e96e7929ac437d1c89c6496a38372e`. Its tree matches independently
reviewed implementation head `a84764a4aa0bea8625e3bc5aaf657cefe7e2f2c9`.
That main revision is the release baseline.

Root owns `/Users/rahul/Projects/nbinlineai-release-0.1.21` on
`codex/lvvxulxu-release-0-1-21`, targeting main. The primary checkout stays
on main. Gest task `lvvxulxu` tracks the release and publication checks.
Release documentation was prepared in a separate owned worker worktree.

## Changes packaged

- ChatGPT model choices use the signed-in runtime catalog and compatible
  bundled metadata, without a fixed application model-name allowlist.
  The recommended model and supported efforts guide new selections.
  Explicit notebook choices remain visible when unavailable, and normal
  refresh preserves a model or default effort selected in the open dialog.
- Fixed prompt instructions explain the effective tool grants for each
  question. Automatic profiles, Media, explicit functions, unavailable tools,
  server scope and separate kernel permissions all affect that explanation.
  Preview and both transports share the budgeted composition.
- Core gains read-only notebook folder information. Agent can create scoped
  directories explicitly. Notebooks in the same directory share `assets/`
  and `data/`. New automatic media saves use `assets/`, and receipts include
  a notebook-relative link path. Existing `media/` files stay in place.
- The new folder walkthrough has five saved deterministic-provider answers
  and observed tool traces from actual isolated server API runs.
  A separate browser run verified the same file operations in JupyterLab.
  Authored explanations and historical answers keep distinct provenance.

The native runtime catalog can be cached. It does not establish entitlement
to every model or reproduce the ChatGPT website menu. Authentication remains
the existing official Codex flow; the newer account-specific OAuth flow is
not adopted. No automatic paid API fallback is added.

## Source review and validation

Independent implementation review covered base
`14687df700c8d1bf433600c6c87d742999d87765` through reviewed head `a84764a`.
The final implementation CI passed 818 Python, 134 frontend, 22 Node support
and 130 browser tests. Four optional browser scenarios were skipped in the
default configuration; both offline ChatGPT scenarios passed separately.
All fourteen runtime variants and the documentation gate passed.

The two macOS ARM jobs initially failed to acquire hosted runners. Their
retry passed without code or coverage changes. The local background command
runner also lacked normal macOS services; normal Rex execution completed
network, account and browser checks without changing permissions or credentials.

The versioned release updates metadata and documentation. Its runtime source
matches the merged implementation. Local release checks passed 818 Python and
134 frontend tests, Ruff, TypeScript and the lockfile check. Documentation
validation and rendering passed for 158 documented API entries, 75 pages,
35 saved notebooks and 99 tool rows.

Independent source and prose review of the release delta found no issues.
Final committed-head review and required CI results are recorded in the release
PR and Gest before publication.

## Distribution and installation audit

Strict Twine metadata validation and the repository archive checker passed
for 379 source-archive files and 157 wheel files. Independent artifact review
by `/root/release_021_source_review` found no blocking issues. Every checkout-backed
source file matches the release checkout. All 157 wheel RECORD entries match
their hashes and sizes. Versions and all 17 dependency declarations align.
Both archives contain all 35 example notebooks and the saved folder evidence,
and exclude internal documents, credentials and caches.

The build hooks generated separate frontend bundles for the source archive
and wheel. Their manifests each name complete, present assets; generated
JavaScript hashes differ between those builds. The audit establishes matching
source and coherent bundles. The installed UI check below verifies the wheel.

| Checked file | Bytes | SHA-256 |
| --- | ---: | --- |
| `nbinlineai-0.1.21-py3-none-any.whl` | 2,651,698 | `953998279bd452414649202fabd6b46758ae9eb22e443a80c079e73210164a74` |
| `nbinlineai-0.1.21.tar.gz` | 3,146,920 | `fb413e0246a4f89beb53cd694821a98efb756fcfffc8c7f20659f34df60ca51d` |

A disposable Python 3.14 environment installed the candidate wheel with
109 compatible packages. Package provenance, both Jupyter extension discoveries,
the server's 0.1.21 version and installed quickstart controls passed.
The check used its own server on port 8897 and made no model request.
Builds and browser checks run sequentially when they share generated assets.
The user's server on port 8888 is untouched.

## Publication and retirement

Publication is pending the release PR, checks and distribution audit.
Completion requires the PyPI upload, public metadata and download hash matches,
a pushed annotated `v0.1.21` source tag, a fresh public-index installation,
installed UI verification and the live documentation check.

Sanitized release reports and distributions are retained under
`/Users/rahul/.codex/artifacts/nbinlineai/0.1.21`.
Owned Rex sessions and completed worktrees are retired after verification;
unrelated sessions, the primary checkout and the experimental branch remain.
