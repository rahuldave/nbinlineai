# Version 0.1.21 release and review record

Status: **published and verified on December 31, 2026**.

The user authorized merging the implementation and publishing a new release.
[PR #61](https://github.com/rahuldave/nbinlineai/pull/61) merged as
`416c0eb6d0e96e7929ac437d1c89c6496a38372e`. Its tree matches independently
reviewed implementation head `a84764a4aa0bea8625e3bc5aaf657cefe7e2f2c9`.
That main revision is the release baseline.

Root prepared the release in `/Users/rahul/Projects/nbinlineai-release-0.1.21` on
`codex/lvvxulxu-release-0-1-21`, targeting main. The primary checkout stays
on main. Gest task `lvvxulxu` tracks the release and publication checks.
Release documentation was prepared in a separate owned worker worktree.
The publication record uses the release worktree on
`codex/lvvxulxu-publication-0-1-21`, based on the release merge and targeting main.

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
Final committed-head review and all required CI gates passed before publication.
The release PR and Gest record the evidence.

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

[Release PR #62](https://github.com/rahuldave/nbinlineai/pull/62) merged as
`24e1484aecee747347d62b0f2f8ebdac1ff2e9f9`, with a tree matching independently reviewed
`ad09ef911353320d3384438639c4aa448c9ba9f2`. The pushed annotated
[`v0.1.21` tag](https://github.com/rahuldave/nbinlineai/tree/v0.1.21) points to
that merge. Its tag object is `08586d35fa0b31b07841074acd68db7d12ef9ab7`.
This later publication record changes internal documents, which are excluded
from the audited archives; the release tag remains at the audited source merge.

The release PR passed [full source validation](https://github.com/rahuldave/nbinlineai/actions/runs/52930633352),
[all fourteen runtime variants](https://github.com/rahuldave/nbinlineai/actions/runs/52930633392)
and [documentation validation](https://github.com/rahuldave/nbinlineai/actions/runs/52930633361).
The independent final source review covered base `416c0eb6d0e96e7929ac437d1c89c6496a38372e`
through `ad09ef911353320d3384438639c4aa448c9ba9f2` with no blocking findings.
Two optional notes about pending-check wording are resolved by this publication
record. Source, artifact and prose reviews are retained in Gest and the release reports.

[PyPI 0.1.21](https://pypi.org/project/nbinlineai/0.1.21/) accepted both audited
files on December 31, 2026. The wheel upload time was
`2026-12-31T08:49:43.717348Z`; the source archive upload time was
`2026-12-31T08:49:47.077391Z`. Both public metadata entries and direct
downloads match the sizes and SHA-256 hashes above. Neither file is yanked.
The public install index agrees, PyPI reports 0.1.21 as latest, and its project
page renders the versioned README with model, tool and folder guidance.

Direct HTTP and local Chromium received PyPI's client challenge; a live web
retrieval confirmed the rendered README and both file listings. The HTML
install index initially lagged the JSON metadata. Fresh public-index resolution
subsequently succeeded without changing the release files or credentials.

A separate fresh Python 3.14 environment installed exactly 0.1.21 from the
public PyPI index with caching disabled. Its 109 installed packages were
compatible. Imports came from its site-packages and the folder walkthrough was
present. The downloaded public wheel then passed both extension discoveries,
server version and installed quickstart UI verification on owned port 8897.
No real keys or model requests were used; the owned server was stopped afterward.

[Documentation deployment 52934336693](https://github.com/rahuldave/nbinlineai/actions/runs/52934336693)
published the release merge. A live crawl fetched 115 public resources.
All 75 HTML pages and 20 PNG images match the reviewed local render.
The site checker verified notebook outputs and AI panels, 99 tool rows, links
and anchors.

Three non-HTML differences cover sitemap modification dates and the renderer's
CSS and JavaScript. The renderer assets have different font-size and color-mode
implementations; all linked resources
are present. These rendered assets are excluded from package archives.

Sanitized source, artifact, download, installation and website reports are
retained under `/Users/rahul/.codex/artifacts/nbinlineai/0.1.21`.
The implementation and documentation worker worktrees were retired after
checking their clean state, merged changes and dependents. The release-record
worktree and Rex session are retired after this record integrates.
The primary checkout stays on main; unrelated sessions,
worktrees and the experimental branch remain. The user's port 8888 is untouched.
