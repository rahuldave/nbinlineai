# Releasing nbinlineai to PyPI

The first public release is `0.1.0`. The PyPI package is named `nbinlineai`, and its public repository is [rahuldave/nbinlineai](https://github.com/rahuldave/nbinlineai). The package README is written for students installing from JupyterLab or into their own `uv` project; developer and release details remain here.

The [0.1.21 release record](release_0_1_21_review.md) tracks the current release candidate with runtime model choices, capability prompts and notebook folder tools. Publication and public verification are pending at this documentation checkpoint. The [published 0.1.20 release record](release_0_1_20_review.md) documents the last verified public version, including automatic tools and native handoffs.

## Before building

1. Confirm the version matches in `pyproject.toml`, `package.json`, and `nbinlineai/__init__.py`.
2. Run Python and frontend tests, then the isolated JupyterLab browser suite. The browser suite must not use port 8888 or user notebooks.
3. Build the final TypeScript bundle and source-linked extension:

```bash
uv run --no-sync pytest
uv run --no-sync jlpm test:unit
uv run --no-sync jlpm build:prod
uv run --no-sync jupyter-builder develop . --overwrite
uv run --no-sync jlpm test:e2e
uv run --no-sync smalldocs api check --dir docs
uv run --no-sync python scripts/build_docs_site.py
uv run --no-sync python scripts/check_docs_site.py docs/_site
```

The optional live provider smoke makes billable API calls and is not required for every release build. It has already verified the initial OpenAI and Anthropic paths.

## Build and inspect

```bash
uv build --out-dir dist/release-VERSION
uvx twine check --strict dist/release-VERSION/*
uv run --no-sync python scripts/check_release_artifacts.py dist/release-VERSION
```

If a check fails, inspect the wheel and source archive. The source archive must contain the GPL license, Python and TypeScript source, build metadata, lockfiles, examples, and prebuilt labextension. It must exclude `.env`, credential files, virtual environments, dependencies, build caches, test artifacts, and `internal_docs`. The wheel must include the frontend bundle, server extension configuration, and license. `uv build` may invoke the frontend build hook, so do not run it concurrently with browser tests.

For a fresh-install check, install the built wheel in a disposable Python environment with JupyterLab 4, then confirm `jupyter labextension list` and `jupyter server extension list` show `nbinlineai` enabled. Open the quickstart notebook in a separate JupyterLab server and verify **Configure AI** and **AI Prompt** appear.

## Publish

Publishing is done by a maintainer with PyPI credentials configured outside the repository. Do not put credentials in shell history, source files, notebook metadata, or release logs. Before each upload, check that the version does not already exist on PyPI; PyPI will not allow replacing an uploaded version.

```bash
uv publish dist/release-VERSION/*
```

After upload, verify the PyPI project page, README rendering, package files, and a fresh `pip install nbinlineai` in an isolated environment. Confirm JupyterLab discovers both extension entry points. For later changes, increment the version before building; PyPI releases are immutable.

## Version 0.1.0 verification

Version `0.1.0` was published from source commit `89e63b3` and tagged `v0.1.0`. The published wheel SHA256 is `622a131bc8fbcfee4c7cbb9e2393c712123c9ae9120c932392b42d558042cfa7`; the source archive SHA256 is `375a95c36b528be3c17f8e4470bf7cc4befdfb0244514f4dcd04d7385a1de595`. Both hashes matched the public PyPI JSON metadata and the locally checked artifacts.

A clean JupyterLab 4.6.4 environment discovered `nbinlineai` through its PyPI Extension Manager search. Clicking **Install** in that panel installed version `0.1.0` into the clean environment. After restarting only that isolated JupyterLab server, the `nbinlineai` server extension loaded, `/nbinlineai/status` and `/nbinlineai/settings/keys` returned HTTP 200, and a new notebook displayed **AI Prompt** and **Configure AI** in its toolbar. No provider key was entered and no paid provider request was made for this install check. The temporary server was stopped after verification.

## Version 0.1.1 verification

The 0.1.0 Extension Manager panel showed only frontend reload guidance after installation. Its `package.json` lacked `jupyterlab.discovery.server`, which JupyterLab uses to recognize that the pip package also provides a server extension. Version 0.1.1 declares that companion server package, and `scripts/check_release_artifacts.py` checks the metadata in both source and wheel manifests. The user's intermittent key-save 404 has not been traced to one definitive cause; the UI now handles settings and prompt 404 responses with recovery guidance and keeps successful key saves visible even if a later status request fails.

Before the 0.1.1 build, 38 backend tests, 11 frontend unit tests, and 10 isolated browser tests passed. The browser suite included real Python kernels and fake provider responses, tested both model lists and custom IDs, sole-provider availability, recovery from settings 404, and confirmed HTML 404 pages do not enter notebooks. Direct live provider checks of the new `gpt-6-sol` and `claude-sonnet-5` defaults completed one function-tool round each.

Version `0.1.1` was published from source commit `fd067f2` and tagged `v0.1.1`. The published wheel SHA256 is `be3bf824a5e7e293ee7e0b23497550c52bd8e32a3a60327dd64a940bd2b2f0a2`; the source archive SHA256 is `a355d22480bd5f3b067134d27d58de637248a51f8ac5755b7d8be5619f394b43`. Both matched the checked local artifacts and public PyPI metadata.

In a separate JupyterLab 4.6.4 environment, the Extension Manager offered **Update to 0.1.1** for its existing 0.1.0 install. The first actual update response was HTTP 201 with `needs_restart` containing both `frontend` and `server`; JupyterLab displayed a restart dialog and the installed card showed 0.1.1. After stopping and restarting only that disposable server, `/nbinlineai/status` returned HTTP 200 with version 0.1.1 and the new model lists.

A fresh notebook showed **AI Prompt**, **Configure AI**, the model dropdown, and no-key guidance with Run disabled. The key endpoint returned HTTP 200 with both providers unconfigured. No real key or paid API request was used. The disposable server was stopped after verification.

## Version 0.1.2 verification

Version `0.1.2` adds ordinary Markdown above an AI prompt to the bounded notebook source context. The backend suite passed 41 tests, including context ordering and AI history boundaries. The production frontend build passed, and two focused browser tests passed on isolated port 8897. The browser checks covered the existing prompt/answer save and rerun flow. A fake-provider response proved that earlier Markdown and later code reached the assembled model message in order while Markdown below the prompt did not.

No paid provider call was made. The version is synchronized in Python, JavaScript, and `uv.lock`.

Version `0.1.2` was published from source commit `db1e098` and tagged `v0.1.2`. The published wheel SHA256 is `0b2a3ba4778472096ffeef9baea9eaee0587b945b4975e6513d464813e163ec0`; the source archive SHA256 is `bea87f8f3e0ccbbb6a2677bce991c1cb6baf77ff4c44ff06bea0c03b01b150bf`. Both matched the checked local artifacts and public PyPI metadata.

Strict Twine metadata validation, archive content checks, and credential content scans passed. Both archives include `USER_GUIDE.md`; the wheel installs it under `share/doc/nbinlineai/USER_GUIDE.md`. The existing server discovery metadata is preserved. The isolated browser server was stopped, and the user's port 8888 server was left untouched.

## Version 0.1.3 verification

Version `0.1.3` is synchronized in Python, JavaScript, and `uv.lock`. It adds Compact, Full, and Learning response styles saved through JupyterLab settings and sent on every AI run or rerun. Rendered fenced code answers gain Copy code without changing saved notebook Markdown. An unconfirmed style save keeps the last confirmed mode until Retry reconciles the setting.

Before packaging, 50 backend tests and Ruff passed. Fourteen frontend unit tests and the production build passed. The isolated browser run passed 13 of 14 tests; the remaining test needed to enter edit mode after JupyterLab rendered a Markdown cell on reload, and its focused rerun passed. All 14 distinct browser checks therefore passed, and a focused copy-code rerun also passed. No paid provider calls were made. The port 8897 test server was stopped; the user's port 8888 server was not used.

Version `0.1.3` was published from source commit `855d4e9` and tagged `v0.1.3`. The published wheel SHA256 is `9c93ff7476b2976b128da688871fa2258bf322916f45b6049c0291328fc9bc45`; the source archive SHA256 is `c966f01b41a2b01adb6a6d73da3e2ab15723cb2e8c935cfb0c51340aa66542bb`. Both matched the checked local artifacts and public PyPI metadata. Strict Twine metadata validation, archive content checks, and credential content scans passed. The updated user guide is included in both archives. Root reviewed screenshots of Configure AI and the copy control; code remained readable beneath the control.

## Version 0.1.4 verification

Version `0.1.4` is synchronized in Python, JavaScript, and `uv.lock`. Notebook-wide defaults are saved in notebook metadata; a prompt cell inherits them unless its Override controls specify provider, model, style, or effort. The first AI insert snapshots effective defaults while an ordinary notebook open leaves AI metadata untouched. Keep answer defaults on and blocks completed-answer reruns until unchecked. Configure AI permits editing and resetting bundled style instructions, and a failed settings confirmation keeps the previous confirmed instructions until Retry. The model catalog exposes supported reasoning effort choices; an explicit cell Model default omits the request effort even when the notebook specifies High.

Before packaging, 60 backend tests and Ruff passed, 21 frontend unit tests passed, and the production frontend build passed. The full isolated browser run passed 18 of 21 tests. Three checks still used old UI labels or expected the Override panel to remain open after reload; their corrected focused reruns all passed, so 21 distinct browser checks are green.

A focused geometry assertion also passed after fixing the clipped notebook defaults header. Nine illustrative documentation screenshots were captured under `docs/images/` against the isolated server and deterministic fake provider; no real key or paid provider call was used. The port 8897 server was stopped, and the user's port 8888 server was not touched. Strict Twine validation, archive content checks, screenshot packaging checks, and credential-content scans passed before publication.


Version `0.1.4` was published from source commit `33b124b` and tagged `v0.1.4`. The wheel SHA256 is `e07d928e6c5fab184a552ea12f8ac7927c77f7d5d0693ead7c6c152757fe039a`; the source archive SHA256 is `e32d88d62683f44d1036445acf12637457793d24d70e883cbd7af2a1aa83edbd`. Both match the public PyPI project JSON's `releases["0.1.4"]` entries and the local artifacts. The simple index lists 0.1.4. Immediately after upload the version-specific JSON route still returned a cached 404 while project metadata already showed the release; verification therefore used the public project release map.

The guide moved to `docs/user-guide.md`. Both archives include the documentation pages and all nine guide screenshots; the wheel installs them under `share/doc/nbinlineai/docs/`. The README contains two HTTPS image links, both verified publicly. Root visually reviewed the final images, including the corrected defaults header, normal kernel label, and key-dialog framing.

GitHub Pages is configured to build `main:/docs` using native Jekyll and Cayman. The first deployment (run `35812355263`) passed. The live site is https://rahuldave.com/nbinlineai/ because the account's existing domain is inherited; https://rahuldave.github.io/nbinlineai/ redirects there.

HTTPS is enforced for this project. Home, User guide, Architecture, and Development returned HTTP 200, all nine screenshot URLs returned HTTP 200, internal anchors and relative-link rewriting passed, and the landing page was visually checked in the browser. The repository homepage points to the live site. Future pushes to main trigger GitHub's Pages build automatically.

## Version 0.1.5 verification

Version `0.1.5` is synchronized in Python, JavaScript, `uv.lock`, and `yarn.lock`. The minimum JupyterLab version is 4.2 because the native `INotebookCellExecutor` service used for Run All was introduced there. The notebook Keep AI answers default, per-cell overrides and reset, native mixed Run All sequencing, error/cancel stop behavior, and edited-answer history were tested in a separate JupyterLab 4.6.4 server with a real Python kernel and deterministic fake provider. No real provider key or paid request was used.

The Python release gate passed 60 tests. The final frontend unit suite passed 26 tests and the production bundle built. In the first full browser run, 27 of 28 checks passed; one style test had shared-settings contamination from another test, so it now resets its own instructions. Its focused rerun passed.

Additional focused checks passed for three-way Keep precedence, Python error before AI, and overlapping Run All cancellation; the final focused run passed 11 checks. All 31 distinct browser checks passed. The capture helper refreshed the relevant `docs/images/` screenshots. Port 8897 was stopped after each run; the user's port 8888 was untouched. Strict Twine metadata validation, archive content checks (including the FAQ and nine guide images), and credential-content scans passed before publication.


Version `0.1.5` was published from source commit `e61621e` and tagged `v0.1.5`. The wheel SHA256 is `6ede0df522ad9d25933d6999850b4f14453621d2900f8b21f2d6c7c6c1afc1f9`; the source archive SHA256 is `ee86447428a8524875a4ce6c45df0baab3460090334934d4db1d5641b5cc2a81`. Both match the public version-specific PyPI JSON metadata and the locally checked artifacts.

GitHub Pages deployment `35814287217` passed for the release source. The live Home, User guide, FAQ, Architecture, and Development pages returned HTTP 200, their internal anchors/rewritten Markdown links passed, and all nine screenshot URLs returned HTTP 200. Root visually checked the new Keep controls and the published FAQ. Architecture now documents frontend cell ordering/IDs versus live kernel state. Future whole-notebook, ±10-cell, and per-cell context controls are documented in `internal_docs/cell_kernel_model_and_context_selection.md` only; none were implemented in this release.


## Version 0.1.6 verification

Version `0.1.6` adds the authenticated frontend action/reply interface, ten opt-in bundled tools, editable Markdown note insertion, public documentation reads/notes, Python inspection, and six teaching notebooks plus one data fixture. Tools are registered only by references in the current AI prompt. Special functions are recognized by callable identity, including aliases; ordinary custom functions continue working in separate kernel environments without the package installed there. The implementation contract is in `internal_docs/bundled_tools.md`.

The final Python suite passed 97 tests, including every example's ordinary code cells in real kernels, special-tool alias/shadowing behavior, reply authentication/binding, expiry/cancellation, and bounded web conversion. The frontend suite passed 31 tests and the production build passed. The isolated full browser run passed 37 of 38 tests. The remaining native Run All cancellation/retry test had matched `Cancelling…` as if cancellation had completed; it now waits for final `Cancelled` and a disabled Cancel button before beginning a later batch, and its focused rerun passed. All 38 distinct browser checks passed, including unsaved live reads, insertion/persistence, duplicate delivery, notebook focus changes, cancellation, and existing Keep/settings/Run All behavior. Production cancellation behavior was preserved; the FAQ describes waiting for completion before retrying.

Three tools-page screenshots were captured against deterministic provider responses and actual kernel/frontend operations, then visually reviewed. The web-note screenshot uses sample page content. A separate real HTTP fetch of the public Python statistics documentation succeeded, returned a bounded 8,000-character excerpt, and retained its source URL. No paid provider calls were needed. The user's server on port 8888 was not used.

Strict Twine metadata validation, wheel/source content checks (including every example and all tools-page images), and credential-content scans passed. A fresh uv environment inside the project installed the final wheel, imported all ten tools, found all seven notebook files and the illustrated documentation, and discovered both the prebuilt JupyterLab extension and server extension enabled at 0.1.6 under JupyterLab 4.6.4. The isolated browser server was stopped.

Version `0.1.6` was published from source commit `752bf3887e0bd930194fff654aea02856632c08e` and tagged `v0.1.6`. The wheel SHA256 is `d42ee925797e66b8cb7758edbb747d088070126a34f0f20d24338ab05cafe2cc`; the source archive SHA256 is `a462f7fddaa886f39e0ce37e6ce1df4ae99e11453b4b413bb107bacc9f4a8304`. Both match the public PyPI release metadata and the checked local artifacts; PyPI reports 0.1.6 as the latest version.

GitHub Pages deployment `35818084770` passed for the release source. Home, User guide, Tools and examples, FAQ, Architecture, and Development returned HTTP 200 with the new Tools navigation link. The new tools, FAQ, and architecture pages show version 0.1.6, and all three new screenshot URLs returned HTTP 200. All examples, docs, tests, and source are committed on the public repository.


## Version 0.1.7 verification

Version `0.1.7` adds cumulative tool declarations from preceding ordinary Markdown and AI questions, a shared 64,000-character request estimate with nearest-first context selection, visible context-trimming reports, and `insert_tools()` for direct creation of a Markdown declaration note from Python. AI answers, code/raw cells, and later cells do not declare tools; live `$` values still resolve only in the current question. Tool schemas are accounted for before optional context, and every provider round re-budgets the original snapshot while preserving executed tool messages. The implementation and remaining token-counting limitations are documented in the public architecture and internal context notes.

The integrated Python suite passed 114 tests and Ruff. All 36 frontend unit tests and the production build passed. The full isolated JupyterLab browser run passed 43 of 45 checks; the two new fixture checks were corrected for a shifting last-cell locator and missing AI-answer metadata/diagnostic separators, and their focused reruns passed. All 45 distinct checks are green, including state-changing inherited tools, early declarations beyond 200 cells, nearest-first truncation, current-only variable lookup, direct helper insertion, focus changes, save/reload without replay, and native Run All insertion ordering. Real Python kernels and deterministic provider responses were used; no paid API request was needed.

The examples now demonstrate declarations shared by multiple lower questions and validate every offered function against a real kernel namespace. Only the explicitly tagged optional UI helper cell is skipped during headless example execution. The tools guide has a new natural-language screenshot showing a declared custom function changing Python state, with its simulated-provider origin identified in the caption. The README, guide, FAQ, tools page, architecture, and internal design notes were checked for stale current-question-only registration instructions.

Runtime requirements now explicitly include `comm>=0.2,<1` and `ipykernel>=6.18`, because the direct helper needs ipykernel's integration with the extracted comm package. The helper binds its request to the actual code execution and returns an asynchronous receipt; it never starts a nested event loop or makes a provider request.

Version `0.1.7` was published from source commit `e8cdacf32539109ff5f019b2e6cacd71c8025068` and tagged `v0.1.7`. The wheel SHA256 is `f31e3d614894616dc934e848aeaa721672c57b91cea363c8e1d66e1abe0fa58f`; the source archive SHA256 is `f26907043287851fb70ec2b6122d65b3c1acc00b6aa62e0fc7c402371a4d149f`. Both match the checked local artifacts and public PyPI metadata, which reports 0.1.7 as the latest release.

Strict Twine validation, archive content checks, and credential-content scans passed. A fresh uv environment inside the project installed the checked wheel, imported all ten bundled tools and the separate `insert_tools()` helper, and found all seven example notebooks and the updated screenshot. It discovered both the JupyterLab and server extensions enabled at 0.1.7 under JupyterLab 4.6.4. The final documentation screenshots were visually reviewed. All isolated test servers were stopped; the user's port 8888 server was untouched.

GitHub Pages deployment `35823341101` succeeded for the release source. The public home page reports 0.1.7, the tools page documents direct declaration-note insertion, and the FAQ describes the 64,000-character budget. The source, tests, examples, and documentation are committed on the public repository.

## Version 0.1.8 verification

Version `0.1.8` packages the context-selection feature from commit `5387ead`. The feature provides seven notebook Context modes, persistent per-cell text choices, independent declaration-cell Tools toggles, authenticated first-round context preview, and explicit included/omitted/partial reporting. The current-question-only mode keeps enabled tools while omitting optional notebook text. The version is synchronized in Python, JavaScript and `uv.lock`; the illustrated public documentation now identifies this behavior as 0.1.8.

The implementation task completed **140 Python tests, 44 frontend unit tests and an uninterrupted 57/57 isolated browser run**, plus Ruff, production build, package checks and a clean installation. Those functional results apply to feature commit `5387ead`; the release preparation changes only version metadata and documentation. The source task used a real Python kernel and deterministic provider without paid API calls, and stopped its owned servers. Publication preparation does not repeat the full browser suite for these metadata-only changes. Root reviewed the new context-selection and expanded-details screenshots, and local documentation link targets resolve. Port 8888 remains untouched.

The final 0.1.8 production build, strict Twine metadata validation, archive-content checks (126 source files; 62 wheel files), manifest-version checks, and scans for credential patterns and actual development key values passed. A fresh uv environment under this project installed the final wheel and verified version 0.1.8, all seven context modes, ten bundled tools, the insertion helper, eight example notebooks and the illustrated docs. JupyterLab 4.6.4 discovered both the prebuilt frontend and server extension enabled/OK at 0.1.8. No JupyterLab server was started during this packaging check.

Version `0.1.8` was published from source commit `9f1aa11b813bf7a343cf5b9c2214e8dab0950c2b` and tagged `v0.1.8`. The wheel SHA256 is `26dcd6bdeeaef8c11e0f596519918fd1d3b1966b58c85f252ca305a8250aff3b`; the source archive SHA256 is `19183839147d9c77749fb50a0804bb411a17810df156890618ab4f92c893ac68`. Both match public version-specific PyPI metadata and the checked local files. The project-wide JSON initially returned cached older release data immediately after upload, so the version-specific endpoint was used for initial hash verification.

GitHub Pages deployment `35866244300` succeeded for the release source. The public source now includes the previously local feature commit together with the versioned release, documentation and examples. The public home, user guide and FAQ report 0.1.8; PyPI's project metadata also reports 0.1.8 as latest.

## Version 0.1.9 verification

Version `0.1.9` simplifies the Context row to mode plus one-arrow Details. Target, optional Check context, help and reporting live inside Details; a check visibly reports pending, successful counts/time, or failure. Repeated select-question instructions are removed. Every cell's Context/Tools controls now appear above its content and align with its editor/text; AI action controls also sit above the question. The current question shows a plain always-included label. Selection, saved context metadata, provider requests and kernel execution semantics are preserved.

The frontend changes were committed as `167c909` and `94c5fdd`. TypeScript, **44 frontend unit tests** and production builds passed. The full Chromium browser run passed **58/59**; its remaining Learning test clicked the relocated header when it intended to edit question text. A corrected double-click on the rendered text passed its focused rerun. An additional first-click checkbox regression passed, giving **60 distinct passing Chromium checks**, not an uninterrupted 60/60 full-suite run.

Focused WebKit testing found a real lost first click on Override after editing earlier Markdown. JupyterLab rendered that earlier cell during mousedown and moved the button before mouseup. The scoped primary-mousedown guard on AI action buttons preserves the click without changing keyboard activation or select/text input handling. On the rebuilt assets, geometry/reload and first-click tests passed **2/2 in Chromium and 2/2 in WebKit**, including exactly one provider request for one Run click, one-click Override, and lower Context/Tools/Keep checkboxes. Checkbox testing did not reproduce a product failure, so no additional checkbox event guard was added. Earlier focused tests also verified one disclosure marker in both engines, pending/success/error feedback, same-count check completion, and stale reply rejection.

The unchanged backend retains the 0.1.8 evidence of **140 Python tests**; it was not rerun for this frontend/documentation patch. Tests use isolated JupyterLab on 8897 with real Python kernels and deterministic provider replies. All owned servers were stopped; the user's port 8888 was untouched and no paid provider request was made.

All **15 documentation screenshots** are current. The capture helper regenerated eleven illustrations and tool browser tests refreshed four. Root and the documentation worker visually reviewed the new layout, checked Default state, expanded Details, question/answer controls, and tool examples. README retains two images. The guide, FAQ, architecture and internal handoff cover placement, editing text below the controls, Default checked/mixed/disabled states, stale estimates, checkbox changes entering Custom, rechecking staying in Custom, returning to presets, and preserved choices. Local Markdown/image links and `git diff --check` pass.

The final production artifacts in `dist/release-019` passed strict Twine metadata validation, archive-content checks (126 source files; 62 wheel files), manifest versions, compiled top-control asset checks, credential-content scanning and byte-for-byte comparison of all 15 packaged screenshots against the reviewed files. A newly created uv environment installed the final wheel and verified version 0.1.9, all seven modes, ten tools, the insertion helper, eight examples and the illustrated documentation. JupyterLab 4.6.4 discovered both frontend and server extensions enabled/OK. No server was started for this installation check.

Version `0.1.9` was published from source commit `c080d07b933b39799e67ef5721252967f38f5250` and tagged `v0.1.9`; source and tag are pushed. The wheel SHA256 is `04f3969d06f0b8e010db5048d525824751951f4aca6701f418d44d319396b3a6`, and source archive SHA256 is `02694d23bf99109eeabcffdbb6a1c7106cd75fc543c9a8f1bde95073de45e3d6`. Both match the checked local artifacts and the public version-specific PyPI metadata; neither file is yanked.

GitHub Pages deployment `35875670314` succeeded for the release source. Home, user guide, FAQ, architecture and tools pages were verified live; all 15 public screenshot files match the reviewed local images byte for byte. The public PyPI install index lists both 0.1.9 artifacts. The ordinary project JSON briefly served cached 0.1.8 metadata after publication; a fresh query returned 0.1.9 as latest, while the version-specific hashes and install index already confirmed availability. If JupyterLab retains an old installed-extension card, refresh its Installed list or upgrade through the environment's package manager, then restart the whole Jupyter server.

## Version 0.1.10 verification

Version `0.1.10` adds distinct Light/Dark AI question and answer backgrounds, four editable starters in empty questions, shared focus instructions with budget-aware cell landmarks, and the `insert_code` tool. Code drafts retain their question and answer, start unexecuted, and remain outside the already-running Run All batch. Tool discovery and context selection retain their existing boundaries. New example notebooks demonstrate Jupyter AI alongside nbinlineai, including a Codex ACP teaching exercise. The user guide, FAQ, tools page, architecture and internal handoff describe these changes.

The final Python suite passed **155 tests**, including headless checks for all **ten example notebooks** (nine lessons plus the data fixture); the intentionally buggy Codex lesson is checked for its expected initial diagnostics. Ruff, production builds and **45 frontend unit tests** passed. The full isolated Chromium run passed **61/63**.

Its two remaining checks needed maintenance. The bundled-tools example now has four questions instead of three, and a Contents API read raced native autosave. The corrected fixture-derived count and bounded read retry passed both focused reruns, so **all 63 distinct Chromium scenarios passed**, not an uninterrupted 63/63 run. Focused **WebKit checks passed 2/2**, covering Light/Dark rendering, native editors, first-click starter insertion, keyboard/undo and persistence. The new code-insertion Run All/save/reload scenario passed. All deterministic extension tests used real kernels and a fake provider; none needed paid API requests.

All **18 documentation screenshots** are current. They comprise thirteen helper captures, four tool illustrations, and a Dark-theme view. The new starter and unexecuted-code illustrations were visually reviewed. README retains two screenshots. Local Markdown file/image links and `git diff --check` passed.

The [Jupyter AI compatibility report](jupyter_ai_compatibility.md) pins official source versions and records a real isolated co-install. Native Run All ordering, Keep, single-cell command differences and metadata preservation passed with a fake provider. Current 0.1.10 frontend assets were separately checked alongside Jupyter AI 3.2.0 in Light/Dark, including explicit display of its normally hidden cell footer. The empty footer appears above our controls without overlapping them. Extra footer items, other themes, RTC and simultaneous agent mutations remain outside that check.

The [Codex ACP run record](codex_acp_example_run.md) documents a separate **successful authenticated ChatGPT-login agent trial**, using published nbinlineai 0.1.9 and Jupyter AI 3.2.0. Codex read the exercise, edited only its draft Python function, and ran the three explicitly named code cells; all checks passed. Inline questions remained untouched and unrun. The committed template retains the starting bug for students. This verifies the separate Jupyter AI chat route, not an inline subscription backend. The separate task's two files were integrated from commit `bc76f5f` as `a56358f`.

Owned servers on 8897, 8898/3001 and 8899/3002 were stopped; port 8888 was not touched.

Final artifacts in `dist/release-0110` passed strict Twine metadata validation, archive-content checks (**137 source files; 68 wheel files**), manifest-version checks, credential-pattern scanning, and byte-for-byte comparisons of all ten packaged notebooks and eighteen screenshots. A fresh project-local uv environment installed the checked wheel, imported the 0.1.10 package and focus module from its own site-packages, found eleven tools, ten notebook files and eighteen images, and discovered both JupyterLab and server extensions enabled/OK under JupyterLab 4.6.4. No server was started for that clean-install check.

Version `0.1.10` was published from source commit `03967c8233d3aff269c4272a014d05ab2001a711` and tagged `v0.1.10`; both source and tag are pushed. Wheel SHA256: `4e621425f5d98cd3e97239a54ed0a913ce70f3189f1621c5e72c2fee5223b2de`. Source archive SHA256: `f209b1a7723efcf332c1ed5616bdac281e5560f1b00b7c9af89c2892f7949fb8`. Both match public version-specific and project release metadata and are not yanked. PyPI reports 0.1.10 as latest, and its public simple install index lists both artifacts; initially cached 404/older metadata cleared on a fresh verification query.

GitHub Pages deployment `35905085246` succeeded for the release source. Public home, user guide, FAQ, tools and architecture pages show the new release/examples; all eighteen public screenshot files match the reviewed local images byte for byte.

## Version 0.1.11 verification

Version `0.1.11` expands the registry to **55 opt-in tools** in eight selectable groups. The groups are starter, files, code, inspect, notebook, saved_notebooks, web and execution. It adds fastcore/docments documentation rendering, static source documentation, bounded ripgrep and AST searches, guarded text-file replacements, source and document outlines, value/API/skill inspection, function tracing, separate Python/shell processes, local tmux reads, web section extraction and ordinary live-cell editing.

Fifteen tools use the existing browser action transport. Tool references and variables retain the combined twenty-name guard and separate 64,000-character estimate. Search paths default to the selected kernel's cwd; they are not filesystem sandboxes. Model-driven execution of live notebook cells and Solveit-specific facilities remain deferred.

Public Tools reference and Examples are now separate pages. Two new disposable-file/project notebooks bring the total to **twelve notebook files**, including the data fixture. All 18 existing screenshots remain byte-identical to 0.1.10. README retains two illustrations. Runtime dependencies explicitly include fastcore, rgapi, remold, exhash, pyskills and Beautiful Soup; the package does not depend on dialoghelper or Solveit.

The final Python suite passed **207 tests**, including actual-kernel schemas for all 55 tools and headless execution of all twelve example templates. Ruff and the lockfile check passed. The frontend suite passed **49 tests**, TypeScript checked, and production assets were rebuilt/relinked before browser tests. The full isolated Chromium run passed **63/67**.

One existing context-selection test needed its rendered-Markdown editing interaction corrected; the three new edit scenarios initially waited for Done although Keep had correctly changed the status to Answer kept. The rebuilt focused run passed 10/12 and exposed a real move acknowledgement bug. Jupyter replaces the moved cell's wrapper, so reading its ID afterward produced undefined.

Capturing the ID before the move fixed the message. The final rebuilt live-edit run passed **3/3**, including unsaved/stale source, output clearing, protected AI cells, split/merge/copy/move/delete, Keep/no repeated effects, line edits and saving. The line rendering assertion was also corrected to inspect CodeMirror line elements rather than flattened textContent. **All 67 distinct scenarios passed across the full run and focused reruns**; this was not an uninterrupted 67/67 run.

The deterministic tests used isolated JupyterLab on 8897 with real Python kernels and no paid provider requests. Their owned server stopped after each run. Port 8888 was untouched.

A fresh Python 3.11 installation exposed an inherited upstream compatibility defect. Aidialog 0.0.35 declares Python >=3.11 but its `msg_parts.py` uses a backslash within an f-string expression (line 141), which requires Python 3.12. The import fails before nbinlineai starts. Version 0.1.11 therefore corrects `Requires-Python` and current setup documentation to **Python >=3.12**, removes the inaccurate 3.11 classifier, and verifies the final wheel in a fresh Python 3.12 environment. No third-party source was patched.

Final artifacts in `dist/release-0111` passed strict Twine validation, archive checks (**155 source files; 77 wheel files**), version checks, credential-content scanning, and byte-for-byte comparisons with all twelve notebooks, eighteen screenshots and public Markdown pages. The initial broad credential pattern matched a public FAQ anchor containing `ask-`; the token-boundary-aware pattern and exact development-secret scan passed. The final wheel SHA256 is `aba471de94853c60d34758acb11d5915f84f7f7a80caf935805e7b237675d0eb`; the source archive SHA256 is `8d9efe14fa5a2031673ccc865bef85c3cf136275c42dff1d1c3d6df889936098`.

A newly created Python 3.12.10 uv environment installed the final wheel and imported it from its own site-packages. It verified all 55 tools, 15 browser-dispatched functions, eight groups, source/AST/document/file/subprocess/documentation smoke checks, twelve notebooks and eighteen images. JupyterLab 4.6.4 found both extensions enabled/OK at 0.1.11. Its separate temporary JupyterLab on 8897 opened the packaged quickstart, displayed AI Prompt and Configure AI, and returned HTTP 200/version 0.1.11 from the status route. The screenshot was reviewed. No key was supplied or provider called, and the owned server was stopped.

Version `0.1.11` was published from source commit `f52aaed193d4c35587be30b23320334dda7b1f1d` and tagged `v0.1.11`; source and tag are pushed. Both files downloaded from public PyPI match the checked local hashes above, neither is yanked, and release metadata requires Python >=3.12. The project reports 0.1.11 as latest and the public install index lists both files. Initial cached project/index responses briefly lagged the version-specific metadata. Reinstalling exactly 0.1.11 from PyPI in the clean environment passed the complete installed-tool smoke checks.

GitHub Pages deployment `35917740174` succeeded for the release source. Public home, Tools reference, Examples, User guide and Development pages returned HTTP 200 with the expected release content, separate navigation, and corrected Python minimum. The public tools page documents the kernel-cwd scope and the locally imposed twenty-reference guard. All test and installation-check servers were stopped.


## Version 0.1.12 verification

Version `0.1.12` retains **51 opt-in tools in eight groups**, including fifteen browser-dispatched tools and the nineteen-tool starter group. It removes `ast_search`, `ast_rewrite`, `file_ast_replace`, and `python_symbols` and their mandatory `remold` dependency. `search_files` and `search_notebooks` now run bounded Python matching in a separate process with a hard 1.5-second deadline, nested ignore rules through the pure Python `pathspec` backend, and explicit partial-result notices.

Notebook search reads only saved source and validates displayed cell IDs. `document_outline` and `read_document_section` now support Markdown and Python using `markdown-it-py` and standard-library AST; opaque section addresses are bound to the complete source SHA-256. Other language outlines are deferred. Mandatory `rgapi` and `exhash` dependencies, and unused AST transitive dependencies, are removed. The new parsers never import inspected source.

The final Python suite passed **221 tests**, including all twelve notebook templates, actual-kernel schemas for every tool, and calls to all four replacements. It also covered ignored/special-file boundaries, stale sections, large/deep source parsing, a real pathological-regex timeout retaining earlier matches, and malformed notebook ID handling. Ruff, lockfile validation and public Markdown links passed. All **49 frontend unit tests** passed.

Production assets were rebuilt and relinked before an uninterrupted **67/67 Chromium browser run** passed. The deterministic tests used real kernels and isolated JupyterLab on 8897; no paid provider calls were made and the user's server on 8888 was untouched. The layout did not change; the eighteen existing documentation screenshots remain unchanged. Public reference signatures cover all 51 tools and the project example uses the replacement APIs.

Separate clean Python **3.12.10** and **3.14.0** environments installed the complete new dependency graph using **wheels only**; the 3.14 environment also includes Jupyter AI **3.2.0** and JupyterLab **4.6.4**. Dependency consistency checks passed. Neither environment required the removed search/AST packages. The original 0.1.11 Ctrl-C report remains unconfirmed; this release removes the reproduced native build requirement rather than claiming a diagnosed JupyterLab deadlock fix.

Final artifacts in `dist/release-0112` passed strict Twine metadata validation, archive checks (**160 source files; 80 wheel files**), version/dependency checks, credential-pattern scanning, and byte-for-byte comparisons of all twelve notebooks, eighteen screenshots, public Markdown pages, and Python modules. The wheel SHA-256 is `d75d87e0d9f44726e3bc14397c6c40b8a745d97a6f11fdb0743b165a77074bed`; the source archive SHA-256 is `4b436e2bbbbae49c5f33e42f0099c5899743b3e544d5a8d4d78598b8d1425e68`.

Both clean environments installed the final wheel, imported it from their own site-packages, and verified all 51 tools/eight groups/fifteen browser functions. They exercised the replacement search and outline APIs plus static/live docs and subprocess execution, and found both JupyterLab/server extensions enabled/OK at 0.1.12. The Python 3.14 Jupyter AI co-install passed native Run All ordering, Keep, Jupyter AI's distinct single-cell code versus tagged-Markdown behavior, and preservation of nbinlineai metadata during source edits. Its first harness attempt clicked Run All before the new kernel connected; the corrected readiness wait passed all checks. The browser check was a deterministic provider run on 8897 with no paid calls; its owned server was stopped.

Version `0.1.12` was published from source commit `68ef13a364565c82ae7d324ecd952478d372f23a` and tagged `v0.1.12`; source and tag are pushed. Both files downloaded from public PyPI match the checked hashes above, neither is yanked, and package metadata requires Python >=3.12. PyPI project metadata reports 0.1.12 as latest. The version-specific JSON endpoint initially served a cached 404; the project release map and actual public downloads verified publication. Reinstalling exactly 0.1.12 from PyPI in the clean Python 3.14 environment passed the complete installed-tool smoke checks with all five removed search/AST packages absent.

GitHub Pages deployment `35942182166` succeeded for the release source. Public Home, Tools reference, Examples, FAQ and User guide pages show 0.1.12; the Tools reference lists all 51 tools. The user's course environment and running JupyterLab were not changed.

The actual PyPI Extension Manager updated a separate, matching Python **3.14.0**, JupyterLab **4.6.4**, Jupyter AI **3.2.0** environment from **0.1.10 to 0.1.12 in 3,803 ms**. The response was HTTP 201 with `status: ok` and both frontend/server restart requirements; a refreshed Installed card showed 0.1.12. The environment then passed all installed-tool smoke checks and dependency consistency checks with rgapi/exhash/remold/ast-grep-py/LibCST absent. Its PATH did not include a Rust compiler.

The catalogue continued displaying "Updating extensions list…" for 45 seconds while `/nbinlineai/status` returned HTTP 200. The server shutdown issue was independent of the completed package upgrade. The first owned-server restart attempt did not exit within ten seconds; a repeat with a notebook/browser open captured a thread trace after shutdown.

Python's main thread was in `threading._shutdown`, waiting for an idle AnyIO worker at `queue.get()`. No pip, XML-RPC, or other executor worker remained in that post-shutdown trace. The creator of the surviving AnyIO worker is not established. A separate catalogue-only PTY probe accepted two Ctrl-C signals and exited in **0.818 seconds**; the original user's exact Ctrl-C failure is still not conclusively attributed.

Starting the upgraded environment with `--LabApp.extension_manager=readonly` displayed version 0.1.12, AI Prompt, Configure AI, and the read-only manager; after closing its browser, the owned server shut down within five seconds. A subsequent matched 45-second browser-open test with the readonly manager reproduced the same idle AnyIO worker and main-thread shutdown wait, even though catalogue loading was absent. Readonly is therefore not a demonstrated shutdown fix. The post-publication FAQ documents that the package upgrade, catalogue fetching and shutdown wait are distinct. All owned servers were stopped; the user's running server, course environment and configuration were untouched.


The same Python/JupyterLab/Jupyter Server/AnyIO versions in a clean core-only environment, with no nbinlineai/Jupyter AI/MCP packages, opened an ordinary notebook for 45 seconds and exited normally. The temporary setting is a diagnostic control, not a change to the user's environment.


The final matched control retained Jupyter AI and nbinlineai while disabling only the MCP server and using readonly discovery. It reproduced the same idle AnyIO worker shutdown wait. MCP and PyPI discovery are therefore not necessary causes. The responsible installed-extension/dependency interaction remains unidentified and is recorded separately from the successful 0.1.12 package release.

<a id="version-0113--published-and-verified"></a>

## Version 0.1.13: published and verified

Version **0.1.13** was uploaded to PyPI. Public project metadata reports it as latest, both public artifact downloads match the checked local SHA-256 digests, and a fresh Python 3.14 install from the public index passed. Packaged source checkpoint `9be3b05` and the unpackaged clean-wheel helper fix `e389376` are pushed to `main`.

The pushed annotated `v0.1.13` tag peels to checked source commit `e3893761988e5f023e279338bcee3a05202d21c9`. GitHub Pages deployment `36033920623` succeeded at that commit. Seven public pages (home, user guide, FAQ, architecture, development, tools, examples) returned HTTP 200; main links and anchors including context algorithms and device-code guidance were checked. The public Configure AI image SHA-256 `ce30b8788469e15629f547b886f700fbc79f7507fd95c88b773b77250c6af19d` matched the local asset.

This release adds a ChatGPT subscription route through pinned `openai-codex==0.156.1`, with account/model discovery, sign-in and usage controls, explicit model selection, and no API-key fallback. The host retains notebook state, context selection, and dispatch of notebook tools; native Codex file, shell, browser, and other direct tools are disabled. The runtime uses private working and configuration directories so notebook project configuration cannot be loaded as executable runtime settings. Logical notebook folder information is budgeted as inert context; the UI describes direct file access as "Notebook tools only," and Python tool permissions remain those of the bound kernel. On Windows, a private Proactor-loop worker runs the SDK while Jupyter Server may use a Selector event loop. The dependency graph also constrains the macOS Intel `argon2-cffi-bindings` wheel to its available compatible version.

The user-approved budget boundary is **64,000 estimated characters per host-assembled submission** to the runtime, including serialized protocol material and retained executed notebook-tool groups. Internal SDK inference or recovery requests after submission are allowed outside that host accounting. `maxToolSteps` counts validated notebook-tool plan groups executed by the host; effects are not replayed during re-budgeting. Subscription notebooks use the same authenticated server, originating session/kernel binding, live unsaved cell model, queue, Keep, and cancellation rules as the API route. The historical stricter one-model-request gate is superseded by this decision; see [the runtime gate record](chatgpt_subscription_gate.md).

The latest full Python suite passed **260 tests in 56.74 seconds**, with Ruff clean. The frontend passed **57 unit tests** and TypeScript checking, followed by production build/relink. Final main/tag code CI run `36033921756` passed **14/14 jobs** at checked source commit `e389376`; packaged-source run `36033084869` also passed 14/14 at `9be3b05`, including the Windows worker lifecycle tests. The default isolated browser run passed 66 scenarios, with three obsolete dialog-expectation failures and two opt-in skips.

Focused corrected default checks passed 4/4, and the opt-in real-Jupyter/server/kernel workflow with a deterministic subscription runtime passed 2/2. **All 71 distinct browser scenarios passed across runs**, not in one uninterrupted suite. A subsequent static file-access DOM correction passed its source unit check, final build/relink, focused setup browser check **1/1**, and screenshot capture **1/1**; the image was visually reviewed. An isolated Python 3.14 wheels-only dependency installation installed 112 packages in 12.67 seconds on the tested Mac connection; the installed runtime dependency occupied 305,729,551 bytes. Those install measurements are environment-specific. The final wheel was separately verified in a clean environment.

The separate live ChatGPT acceptance harness **passed** after device-code authentication in Safari using an isolated private managed store. Three bounded subscription requests exercised a live model-planned harmless kernel tool with exactly one effect, a read of unsaved live-cell source, Keep without replay, and cancellation. The server-side paid API transport was forced to fail, environment API keys were stripped, and the browser route rejected any API backend, so this run had no API fallback. It consumed ChatGPT subscription allowance. The temporary store and notebook are separate from any user's regular JupyterLab installation; the result does not mean their daily installation is signed in. The run establishes this bounded synthetic workflow, not exhaustive account/model or notebook isolation coverage.

The final sdist (`1,853,884` bytes, SHA-256 `53630526d9cabf6ecde5251d0f1c441b2297a49a75e56fe869a254568448976a`) and wheel (`1,592,461` bytes, SHA-256 `d44af775a8dbdbe95c95ae1c4f69d6fb07d1f996aea9e85d930da7d3de1be5e2`) passed strict Twine and `scripts/check_release_artifacts.py`; public PyPI downloads matched both digests. All 174 checkout-backed sdist files, and the wheel's 28 Python files, 28 public documents and 13 examples, matched checkout bytes. Wheel RECORD hashes/sizes were valid for all 84 entries. Its generated frontend entrypoint differed slightly from the sdist build, with the corresponding package load pointer internally consistent. The GPL license, supported-platform dependency markers and macOS Intel Argon constraint were present. A bounded credential-like archive scan found no sensitive file names or key/token patterns.

The checked local wheel installed into a disposable Python 3.14 environment and passed `site-packages` imports, pinned SDK metadata, both extension discovery entries and packaged quickstart UI (`AI Prompt`, `Configure AI`); the browser driver blocked model requests. A separate fresh install of published 0.1.13 from PyPI's public index installed 113 compatible packages in 14.99 seconds on the tested Mac connection, passed dependency consistency and both extension discovery entries, and ran the packaged Codex runtime no-auth/model probe. Its temporary HOME/Jupyter/IPython state and PATH excluded global Node/Codex. These install timings are environment-specific. The public PyPI page rendered the README with ChatGPT setup and model guidance. The source commit, annotated tag, public artifacts, fresh installation, and live documentation site have all been verified.

<a id="version-0114--published-and-verified"></a>

## Version 0.1.14: published and verified

Version **0.1.14** fixes the three connection and answer-display issues. Configure AI now exposes the saved user preference as **Default connection for new notebooks**. Its top Connection picker remains a setup view; the notebook **AI defaults** row or ChatGPT's **Use for this notebook** button sets an existing notebook's provider. A cell provider control now shows **Notebook default** with the inherited provider, and choosing only a cell model no longer saves the current provider as an override. An explicitly saved Anthropic cell remains Anthropic when the notebook switches to ChatGPT until that cell is reset. Empty AI answer cells suppress JupyterLab's Markdown instruction while the first response text is pending.

All **260 Python tests**, **58 frontend unit tests**, Ruff, TypeScript compilation, lockfile validation and diff whitespace checks passed. The production extension was rebuilt and relinked. The full isolated browser run passed 72 default scenarios, skipped two opt-in captures, and found one stale test expectation for the now-empty inherited provider value.

Its corrected focused rerun passed. **All 73 default browser scenarios passed across the two runs**. The screenshot helper captured thirteen illustrative views, and the separate opt-in simulated ChatGPT setup capture passed. Real kernels and deterministic providers ran on an owned JupyterLab server on port 8897; no paid provider was called and the user's server on port 8888 was untouched. Compatibility CI run `36078027659` passed **14/14 jobs** at source commit `b781ac0`, including packaged runtimes across macOS, Linux, Windows and musl.

All README and public documentation pages were audited for the new controls. All eighteen earlier screenshots were visually reviewed; the obsolete unreferenced bundled-tools image with a JupyterLab popup was removed. The final site has eighteen PNGs, including a new inherited-provider view, and README retains two images. Local references in all 38 README/public/internal Markdown files resolved. The live site serves all **15 public pages** with HTTP 200 and all **18 images** with SHA-256 bytes matching the checkout; its home page and FAQ show 0.1.14 and the default-connection guidance. Source Pages deployment `36078027326` succeeded.

The final source archive (`1,807,613` bytes, SHA-256 `32deb0513883c87c7ca2741ec309c78a7f55e01da60916ef9f13d4947f599463`) and wheel (`1,549,968` bytes, SHA-256 `3051343ac7a44b08fcc56c284e4e03c78f36d044998b0b4100c171bbabb661b9`) passed strict Twine validation, archive checks, all 182 checkout-backed source file comparisons and all 36 wheel public-document comparisons. The source archive contains 183 files; the wheel has 92 entries. A bounded credential-pattern scan found no high-confidence matches. The checked wheel installed with 113 compatible packages in a disposable Python 3.14 environment; both JupyterLab/server extension discoveries, version/status route and packaged quickstart UI passed.

Both checked files were uploaded to PyPI. The public version-specific metadata and downloaded files match the local SHA-256 digests; neither is yanked. A second clean Python 3.14 environment installed `nbinlineai==0.1.14` from the public index without a cache, passed dependency consistency and imported the package from its own `site-packages`; both extensions were discovered enabled/OK. Source commit `b781ac0` and the release record are pushed to `main`; the annotated `v0.1.14` tag points to release-record commit `faba1fa`. A later documentation correction on `main` fixed the count of screenshots reviewed without changing the package.

<a id="version-0115--published-and-verified"></a>

## Version 0.1.15: published and verified

The 0.1.15 release promotes the reviewed Configure AI two-tab change merged on
main as `a5066dfd` by PR #12. **Connections & models** groups the connection
picker, ChatGPT setup, and OpenAI/Anthropic keys. **Defaults** holds the
new-notebook connection preference, response style, and style-instruction
editors. Switching a setup connection or tab does not change notebook defaults.

The README, site home, manual, FAQ, and screenshots describe the released tabs;
the 0.1.14 single-dialog caveats were removed. Python, npm and the uv lockfile
agree on 0.1.15. The clean-wheel checker now reads the expected version from
the project, waits for extension status after JupyterLab starts, and checks both
tabs in the installed quickstart UI.

Local checks passed 272 Python tests, 58 frontend unit tests, Ruff, TypeScript,
lockfile validation, internal/public Markdown links, and diff whitespace.
The full isolated browser run passed 71 default scenarios, failed three older
context/tool scenarios, and skipped two opt-in captures. All three failures
passed on a focused rerun, so all 74 default scenarios passed across the two
runs.

The final 0.1.15 source archive and wheel passed strict Twine and archive
checks (188 source files, 93 wheel entries). All 187 checkout-backed source
files matched byte for byte, all 92 wheel RECORD entries validated, and a
bounded credential-pattern scan found no matches. The source archive is
1,833,219 bytes (SHA-256
`8b95d50f0f0376a2e9b8a4e31d161486bfdf91e3fcd57108be5ef5a0eafd7897`);
the wheel is 1,570,187 bytes (SHA-256
`425a8d291d549a535e08f135ad618d55f98e696f62f7516b20e59ae61be86452`).
A clean Python 3.14 install resolved 113 compatible packages and passed
dependency consistency, both extension discoveries, status version, and the
packaged quickstart UI with both tabs. The isolated server on port 8897 stopped
after each run; port 8888 was untouched.

Independent adversarial review of release PR #13's exact base `a5066dfd` and
head `0345041` found no actionable issues. Its runtime compatibility matrix
run `36191095591` passed on macOS, Linux, Windows, arm, Intel, and musl.
Source validation run `36191095691` passed 272 Python tests and all source,
frontend, type, package, and fresh-wheel installation checks. The first CI
browser run passed 73 of 74 default scenarios; JupyterLab briefly showed the
second notebook's kernel as Unknown after REST reported it idle, and that older
test timed out. The unchanged candidate's second CI attempt passed **74/74** default
browser checks, with two opt-in captures skipped. PR #13 merged to `main` as
`9a435c5437f9f52308ea0c5328be26c5853a2ad8`; its tree matches the reviewed
release head.

Both checked artifacts were uploaded to PyPI. Version-specific public metadata
and direct public downloads match the SHA-256 digests above, neither file is
yanked, and the PyPI page renders the 0.1.15 README with the new tab guidance.
A separate clean Python 3.14 environment installed `nbinlineai==0.1.15` from
the public index with no cache (113 wheel packages), passed dependency
consistency, imported from its own `site-packages`, and discovered both the
JupyterLab and server extensions enabled/OK at 0.1.15 under isolated config.

The pushed annotated `v0.1.15` tag (`4f841bf`) peels to source merge
`9a435c5`. GitHub Pages deployment `36193258731` succeeded for that commit.
The live home, user guide, setup, models, FAQ, architecture, tools, examples,
and development pages returned HTTP 200; release guidance was checked on the
configuration pages. Both published Configure AI screenshots matched their
local SHA-256 digests (`822cf562b27d14a3955dc456243811849394da2200481f9ebb5aa9712be2c90a`
and `9ec2030e78b88074a1e8189611ccba5a4b0eff1ee6bcd349ae4b5b18718e786a`).
The user's JupyterLab server on port 8888 was untouched.

<a id="version-0116--published-and-verified"></a>

## Version 0.1.16: published and verified

Version **0.1.16** was published on October 13, 2026 after independent adversarial
review and all required PR checks passed. PR #44 merged as
`62d227c5c6142cf87c8b12b39062412fdc280fe3`; its tree equals reviewed candidate
`73fddaaf3368d3b2f683f1e1a2b9950486e2d82c`. The pushed annotated `v0.1.16`
tag (`966660b7`) points to that merge. The experimental branch is excluded.

The release includes 96 public tools, all 30 notebooks and the five application
tutorials. It fixes saved MP4/WebM audio MIME, server-root mappings in six older
media notebooks, missing companion archive assertions and generated-cache
packaging. smalldocs 0.1.5 replaces the Quarto executable in documentation CI;
the legacy required status name is preserved. Every notebook has its own page.
New device recordings and paid-provider acceptance are not claimed.

The published source archive is 2,517,827 bytes, SHA-256
`80d8a7a0436f979f8706c131f8c4ec862e0fe4f863608b8ab3705043c26933e9`;
the wheel is 2,070,368 bytes, SHA-256
`85f036327a82e8cc74e75e883ff71853c0192240114740c01b3093a62563d206`.
Both public metadata and direct downloads match the audited local files, and
neither is yanked. Strict metadata/archive checks, exact-source comparisons and
all 136 wheel RECORD entries passed. Both contain all notebooks and the WebM
companion, with no generated caches or internal docs. A fresh no-cache public-index
Python 3.14 install resolved 113 compatible packages; dependency consistency,
both extensions, status version and the downloaded published-wheel quickstart UI
passed on an owned port-8897 server that was stopped afterward.

PR CI passed 662 Python, 99 frontend and 104 browser tests, with two opt-in
fake-subscription skips, plus all 14 platform/musl checks. smalldocs Pages
deployment `38431612159` passed at the merge. All 86 public site resources,
including 54 HTML pages and all 30 notebook pages, returned successfully;
all 54 HTML files matched the local render and the complete public site checker
passed, with deployment-only `.nojekyll` verified in CI. See the
[full release and review record](release_0_1_16_review.md) for exact run IDs,
finding dispositions, provenance and verification boundaries.


<a id="version-0117--published-and-verified"></a>

## Version 0.1.17: published and verified

Version **0.1.17** was published on October 28, 2026 from PR #48 merge
`dfdf86cfc5d2f94ccefddf76f24659c25674a2e1`, whose tree matches independently
reviewed `bd4b9d6c7e3591c35f28be85a8db8a3c56237b77`. The pushed annotated
`v0.1.17` tag points to that merge. It adds editable common instructions before
Compact, Full and Learning, defaulting to dollar-delimited inline/display math.
Existing style customizations remain separate. It also packages the intervening
worked-example refresh and documentation theme; notebook-agent experiments
remain outside this release.

The final required PR checks passed 685 Python tests, 100 frontend tests,
20 background-example checks, 107 default browser scenarios and all 14 runtime
platform/musl checks. Both optional deterministic ChatGPT scenarios passed
separately. Independent feature and archive reviews have no outstanding
findings. The checked wheel passed a clean Python 3.14 installation and
JupyterLab quickstart UI check including the new common editor.

The public wheel is 2,560,354 bytes, SHA-256
`63fcf21e3bf09844f26e984a8ec21d7584c92c82087c46c33a521564bc81117f`;
the source archive is 3,010,780 bytes, SHA-256
`4508f7ae9877005a36efb06d6bbe0677644df3924f3270d9109d84a1cf6036e4`.
Both public downloads match the independently audited files and are not yanked.


A fresh Python 3.14 environment installed nbinlineai from the public index with a package refresh and cached dependency wheels. All 113 packages were compatible, package provenance and both extension discoveries passed, and the publicly downloaded wheel passed the isolated quickstart UI check.
Pages deployment `40711719046` succeeded at the release merge; all 94 public
resources were verified, including 54 HTML pages, 30 notebook pages and the
new editor screenshot. Bytes match except expected sitemap checkout timestamps.
The [full release record](release_0_1_17_review.md) contains review dispositions,
local-test limitations, installation provenance and exact source/CI evidence.


<a id="version-0118--published-and-verified"></a>

## Version 0.1.18: published and verified

Version **0.1.18** was published on November 10, 2026 from PR #51 merge `bbedb3430a03c8b688147195bfd716dd261f6b86`, whose tree matches independently reviewed `68bca85b189069ff909f44956f9005242a264824`. The pushed annotated `v0.1.18` tag points to that merge. Selected code now includes displayed text output, and `insert_tool_catalog()` inserts a named catalog group's Markdown declarations below its calling code cell. Notebook-agent experiments remain outside the release.

All required PR checks passed. The passing checks covered 718 Python tests, 102 frontend tests, 21 background checks, 109 default browser scenarios, and all 14 runtime variants. Both optional offline ChatGPT cases passed separately. Independent source/artifact review, strict archive checks, clean installed-wheel UI, public artifact hashes and the complete live-site check passed. The [full release record](release_0_1_18_review.md) contains hashes, finding dispositions, installation provenance and exact CI/deployment references.


<a id="version-0119--published-and-verified"></a>

## Version 0.1.19: published and verified

Version **0.1.19** was published on November 12, 2026 from PR #56 merge
`567a558f191321d1d76b4643cf9e26c80132bcb4`, whose tree matches independently
reviewed `fad61417f24568b1ca39e9ed7c3680397de980f7`. The pushed annotated
`v0.1.19` tag points to that merge. Models receive parameter descriptions from
Docments comments when source is available. The release includes complete
tool source documentation, the generated API reference and the worked starter
tutorial. Notebook-agent experiments remain outside the release.

All required release PR checks passed. They covered 733 Python tests,
102 frontend tests, 110 browser scenarios and all 14 runtime variants. Both
optional deterministic offline ChatGPT scenarios passed separately. Independent source and artifact
review, strict archive checks, installed-wheel UI, public download hashes,
a fresh public-index installation and the complete live-site check passed.
The [full release record](release_0_1_19_review.md) contains the hashes,
review dispositions, installation provenance and CI/deployment references.


<a id="version-0120--published-and-verified"></a>

## Version 0.1.20: published and verified

Version **0.1.20** was published on December 30, 2026 from PR #59 merge
`ba8a771d5c95ff7c6e8b17c6f2b045be145ac5b0`, matching reviewed candidate
`424b3bed0d92821b55375a35d001a11455c5a0c3`. The pushed annotated `v0.1.20`
tag identifies that source. It includes automatic Core/Agent/None profiles,
optional Media recordings, scoped server files and three explicit native
notebook handoffs, plus the explained worked lessons. Later capture composites,
notebook delegation and the separate experimental branch remain outside scope.

Required release PR checks passed 794 Python, 129 frontend and 129 default
browser tests, plus all 14 runtime variants. Three optional deterministic
subscription scenarios passed separately. Independent source and distribution
reviews, strict metadata and archive checks, installed-wheel UI, public hashes,
a fresh public-index installation and the complete live-site check passed.
The [full release record](release_0_1_20_review.md) contains exact hashes,
run IDs, finding dispositions, preserved example evidence and verification limits.
