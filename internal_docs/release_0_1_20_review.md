# Version 0.1.20 release and review record

Status: **published and verified on December 30, 2026**.

Version 0.1.20 packages the automatic tool profiles and native notebook
handoffs integrated by [PR #58](https://github.com/rahuldave/nbinlineai/pull/58).
The approved main baseline is `5a4b63c08de44aa68c61a3595fb1b6a5db1fe071`.
Its tree matches reviewed implementation head
`e13af8597e5f40321557647dcc082330e99dc2e7`.

The release was prepared in
`/Users/rahul/Projects/nbinlineai-release-0.1.20` on
`codex/swutlzvv-release-0-1-20`, targeting main. The primary checkout remains
on main. Gest task `swutlzvv` tracks release preparation, review, publication,
verification and retirement of the task's extra Rex terminals.

[Release PR #59](https://github.com/rahuldave/nbinlineai/pull/59) merged as
`ba8a771d5c95ff7c6e8b17c6f2b045be145ac5b0`. Its tree matches independently reviewed
`424b3bed0d92821b55375a35d001a11455c5a0c3`. The pushed annotated
[`v0.1.20` tag](https://github.com/rahuldave/nbinlineai/tree/v0.1.20) points to
that merge; its tag object is `331e4ae4780b4d675b1f5f05be93ea232e179e98`.
This later publication record changes internal Markdown only, outside the
package archives. The release tag remains at the audited source merge.

## Changes delivered

- Core starts with live-cell reads and bounded, scoped server-file reads.
  Agent adds ordinary-cell edits, checked server-file writes and bounded
  Python or shell subprocesses. None retains explicit declarations only.
  Media separately offers the existing camera and microphone recordings.
- Three explicitly offered native handoffs schedule a successor that runs after
  the current AI question or Python caller finishes, in the same notebook and kernel.
  Their receipts report scheduling; visible code output confirms execution.
  The dedicated `handoffs` group preserves the older groups' grants.
- Explicit imports, aliases, custom functions and groups remain supported.
  The limits are 128 tool schemas and 20 live variable references within the
  existing 64,000-character estimate for each host submission.
- The website and three new worked lessons explain setup, manual or Python
  routes, AI questions, observed results, receipts and adaptations. All 33
  gallery notebooks and the supporting data notebook are retained. The three
  new lessons have 17 saved answers
  from a deterministic provider and real tool, file, subprocess and kernel
  effects. Earlier source wording in saved results is preserved as evidence.
- FastLLM 0.0.63 retains the directly pinned aidialog 0.0.35 dependency needed
  by its imported API. The release version change does not upgrade dependencies.

Phase 1b capture composites and phase 2 delegation remain proposals. The
experimental branch is preserved separately; its handoff reference code was
adapted to main rather than promoted wholesale.

## Review and verification

The implementation had independent source and example reviews before PR #58.
Its passing PR checks covered 794 Python tests, 129 default browser scenarios,
the frontend suite, package installation, documentation and all 14 runtime
variants. Those results describe the implementation, not this versioned release.

Local candidate checks passed 794 Python tests, 129 frontend tests, Ruff,
TypeScript, lockfile validation and internal documentation links. The API check
covered 158 entries; the site build checked 73 pages, 34 saved notebooks and
99 tool rows with valid links and anchors. Nineteen focused browser scenarios
passed for automatic profiles and native handoffs; the optional ChatGPT case
was skipped in that default configuration.

A separate fake-subscription run passed the automatic Agent case and
cancellation isolation. Its ChatGPT-only case first encountered fake API keys
left by the Agent fixture, which violated its setup precondition. Rerunning that file alone in a fresh server passed both ChatGPT-only cases.
Together with the Agent case, all three optional subscription scenarios passed.
No paid model or physical-device acceptance is claimed.

Independent source review by `/root/automatic_tools_frontend` confirmed aligned
versions, unchanged dependency versions and preserved notebook results. Its
only finding clarified the gallery count versus the supporting data notebook;
the wording was corrected. All required release PR checks passed at the exact reviewed head.

The [source validation run](https://github.com/rahuldave/nbinlineai/actions/runs/52800938433)
passed 794 Python, 129 frontend and 129 default browser tests; four opt-in
capture/subscription cases were skipped in that configuration. The three
optional subscription scenarios passed separately as described above.

The [runtime matrix](https://github.com/rahuldave/nbinlineai/actions/runs/52800938435)
passed all 14 platform and musl variants. Its first two macOS ARM jobs were
cancelled with no assigned runner or executed steps; GitHub reported hosted
capacity constraints. Their retry passed without source or coverage changes.

The [documentation run](https://github.com/rahuldave/nbinlineai/actions/runs/52800938436)
also passed. The release head had 20 successful checks and three expected
unused documentation/publication routes skipped.

The preceding main-push runtime aggregate failed because two macOS ARM jobs
never acquired runners and executed no steps. Its source and documentation
checks passed. The release matrix subsequently passed without removing those variants.

## Distribution audit and installation

Strict Twine metadata checks and the repository archive checker passed.
Independent artifact review by `/root/automatic_tools_backend` verified 375
source-archive files against the checkout except generated package metadata,
and all 154 wheel RECORD entries with their hashes and sizes. Both archives
include the license, discovery files, complete examples and companion media,
and exclude internal documents, caches and credentials.

The source and wheel build hooks generate separate frontend bundles. Each
archive has version 0.1.20, its own complete manifest and chunk references,
and the automatic-profile and native-handoff code. Different generated module
IDs and hashes are expected between those two build passes.

| Checked file | Bytes | SHA-256 |
| --- | ---: | --- |
| `nbinlineai-0.1.20-py3-none-any.whl` | 2,638,686 | `17c0f5cf1f0cb2c3e4012cca4e55f35d0857c51062f2e35a8710d85c3bd722d6` |
| `nbinlineai-0.1.20.tar.gz` | 3,131,114 | `e5679e4fe3af8569a56cda9adbb7989322d0637b0f5397b72da53c70af27da26` |

The final wheel installed in a disposable Python 3.14 environment with 109
compatible packages. Both extension discoveries, the server status version and
the installed quickstart UI passed. The first local build lacked the build
hook after environment synchronization; installing the declared build dependency
corrected that environment issue without a product change.

## Publication

[PyPI 0.1.20](https://pypi.org/project/nbinlineai/0.1.20/) accepted the wheel
at 17:47:52 UTC and the source archive at 17:47:57 UTC on December 30.
Both public metadata entries and direct public downloads match the sizes and
SHA-256 hashes above; neither file is yanked. PyPI reported 0.1.20 as the
latest release. Its project page rendered the new README with Core/Agent,
examples and installation guidance.

A separate fresh Python 3.14 environment installed exactly 0.1.20 from the
public PyPI index without cached packages. All 109 packages were compatible.
Imports came from that environment's site-packages; the registry contained
99 tools and the dedicated handoff group. The fixture was present, and the
published downloaded wheel passed both extension discoveries, server status
and the isolated quickstart UI check. No real keys or paid model calls were
used. The owned server was stopped afterward.

Sanitized source, artifact, public-download, installation and website reports
are retained at `/Users/rahul/.codex/artifacts/nbinlineai/0.1.20`.

Builds and browser tests run sequentially when they share generated assets.
Owned test servers use port 8897 and temporary notebooks and configuration.
Port 8888 and the user's notebooks remain outside this release verification.

## Documentation and terminal cleanup

The release updates public installation guidance, notebook teaching cells and
the implementation handoff. Historical saved answers and observed-call evidence
remain unchanged.

[Pages run 52805411839](https://github.com/rahuldave/nbinlineai/actions/runs/52805411839)
published the source merge successfully. A live crawl fetched all 113 public
resources and checked all 73 HTML pages, notebook outputs, catalog rows,
links and anchors. All HTML matched the local render and showed the new
version where expected.

The sitemap and two renderer theme assets differed
from the local build; those asset differences were recorded, not overwritten.
The deployment build validated the `.nojekyll` marker separately from the
HTTP-resource count. The experimental branch is unchanged.

The task closed 52 completed Rex terminals after checking their ownership and
process state. One owned shell handled release commands and will close after
this publication record is integrated. Unrelated terminals are preserved.
