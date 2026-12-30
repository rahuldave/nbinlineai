# Automatic tools and notebook handoffs: main-based source checkpoint

**Status:** Integrated into `main` by PR #58 at `5a4b63c08de44aa68c61a3595fb1b6a5db1fe071` and included in the 0.1.20 release candidate. This page preserves the implementation checks. The [0.1.20 release record](release_0_1_20_review.md) tracks packaging and publication; PyPI remains at 0.1.19 until that record confirms upload.

**Provenance:** The implementation starts from `main` commit `cb86992bd3c38c51e4b8801a1a5d011795f0515f`. The [pre-work agent tools spec](agent_tools_spec.md) is recorded at `b8653a82`. Experimental commit `ffd3ec6` supplied a reference for the three native handoffs; it is not a mainline implementation revision. The selected PR target for this work is `main`. The PR review packet records the exact reviewed implementation head, independent findings, and CI state.

This page describes the current source checkpoint. For what users can install from PyPI, read the [0.1.19 release record](release_0_1_19_review.md). Read [bundled tools](bundled_tools.md) for the earlier released contracts and the two existing browser transports.

Phase 1a adds automatic tool selection and bounded server files. The same main-based topic adds three explicit native notebook handoffs.

## What the source adds

The notebook Tools setting chooses an automatic profile. The user default is Core; a notebook can save Core, Agent, or None as an override. An inherited choice does not write notebook metadata when a notebook opens or a preview runs. Media is a separate checkbox and starts off.

| Profile | Automatic tool names | Grant |
| --- | --- | --- |
| Core | `list_cells`, `read_cell`, `server_list_files`, `server_search_files`, `server_read_file` | Read the live notebook and bounded server files. |
| Agent | Core plus `insert_markdown`, `insert_code`, `replace_cell`, `cell_str_replace`, `cell_insert_line`, `cell_replace_lines`, `delete_cell`, `move_cell`, `copy_cell`, `split_cell`, `merge_cells`, `server_create_file`, `server_replace_file`, `run_python`, `run_shell` | Edit ordinary live cells and scoped server files; run subprocesses on the kernel machine. |
| None | None | Use only explicit `&` declarations. |
| Media add-on | `record_camera`, `record_microphone` | Add existing browser recording tools to Core or Agent. |

None also disables automatic Media. The first increment does not offer `take_photo`, `take_screenshot`, or a new capture composite. Agent does not automatically offer the three native execution handoffs.

The frontend sends `auto_tools`, `auto_media`, and `server_scope` with prompts and previews. The named server scope is `notebook` by default or `project` when the user widens it. An old request that omits these fields remains explicit-only on the server. The frontend sends Core for a new notebook whose user default has not changed.

`prepare_context` combines the automatic descriptors with explicit `&` declarations from the current question and eligible earlier Markdown or AI questions. It finds those declarations before optional context trimming. A cell's Tools checkbox stays independent of its Context choice. Only `$` references in the current question read live kernel values.

An explicit function with the same exported name replaces its automatic descriptor. An alias of a browser action is recognized from the callable inspected in the kernel; a different function with that spelling remains a kernel call. Ordinary kernel calls also check the inspected object identity when dispatched. The final schemas and descriptor kinds drive both model submission and dispatch.

The host accepts at most 128 distinct offered schemas after deduplication and explicit replacement. It separately accepts at most 20 distinct current-question live variables. The existing 64,000-character host estimate applies to each assembled model request, including schemas, expanded values, fixed instructions, and retained tool history. ChatGPT keeps its exact serializer and submission-envelope check. A lower provider limit can still apply.

Preview uses the same selection and budget assembly as execution. It returns final tool names and `unavailable_tools` entries with reasons. It does not call the provider or run a tool. Automatic server tools do not start a kernel for preview. Agent checks the bound kernel for its packaged subprocess tools and omits them if that package is missing; a busy or timed-out check asks for a retry instead of claiming the package is absent.

The existing model loop runs one validated tool-plan group at a time. It checks every call name and static argument before the first effect in the group. It then runs calls serially and adds bounded results to the next model request. `maxToolSteps` counts these validated groups, not individual calls or internal subscription-runtime requests. A terminal notebook handoff must be the group's sole call.

## Server files and permissions

The server file tools use the authenticated Jupyter Server's native local ContentsManager. They take relative paths beneath the originating notebook's folder, or beneath the authorized server root when the named project scope is selected. The server gets the notebook path from the SessionManager record and freezes its session, path, kernel, root, and folder identities for the run. It rechecks them before file dispatch.

The initial backend supports the native synchronous and asynchronous local FileContentsManager and LargeFileManager classes on POSIX. Custom or remote contents backends, custom authorizers, and platforms without descriptor-safe local operations report these tools as unavailable. Explicit kernel and browser tools remain usable. The server checks contents read or write authorization at each dispatch; replacement checks both.

Configured or registered ContentsManager save hooks disable only `server_create_file` and `server_replace_file`. The descriptor-based atomic write path cannot preserve a hook that vetoes or transforms a save. Selection reports that reason, and the write path checks again before publication. Read tools remain available.

Paths must be normalized and stay within the chosen scope. Every directory component opens beneath a verified root descriptor with `O_NOFOLLOW`. Listing, search, and direct reads apply Jupyter's hidden-file rules and `hide_globs`, plus credential-path exclusions. A changed root, folder, session path, or kernel invalidates the frozen scope. This scope does not inspect every possible secret in a visible file.

| Operation | Bound and result |
| --- | --- |
| `server_list_files(path="")` | At most 100 visible entries after at most 500 scanned entries or two seconds; reports truncation. |
| `server_search_files(query, path="")` | Recursive literal text search beneath one relative folder; at most 100 matches, 500 entries, 2 MB scanned, or two seconds. |
| `server_read_file(path)` | UTF-8 text only, from a file of at most 1 MB; returns up to 16 KB of text, full-file SHA-256, and truncation. A file changed during the read fails. |
| `server_create_file(path, content)` | At most 16 KB of UTF-8 text; staged write and atomic no-clobber publication. |
| `server_replace_file(path, content, expected_sha256)` | At most 16 KB of UTF-8 text; verifies the current full-file hash and atomically replaces a regular file. |

The file tools can inspect a saved `.ipynb` as a saved artifact. They cannot create or replace one. Live notebook edits use the browser's shared model and stable cell IDs; they do not save or execute cells. Kernel file tools retain the kernel's own path and permission rules. A server file and a kernel file with the same relative path can be different files.

If a mutating worker times out, the result is `status: uncertain` with `do_not_retry: true`. Cancellation signals a staged worker before publication and tracks any worker that has already published. An acknowledgement failure cannot undo an existing edit. Inspect the target before a new request; do not infer that a cancelled or timed-out edit was rolled back.

## Native notebook handoffs

The three handoffs are explicitly declared tools in the `handoffs` catalog group. They use the existing authenticated server action/reply path for model calls and an execution-bound Jupyter comm for direct Python calls. The direct call returns a mutable `ExecutionHandoffReceipt` when scheduling is requested. Its immediate printed value is a snapshot, not the later code output.

| Tool | Scheduled native sequence |
| --- | --- |
| `add_code_cell_and_execute` | Insert new code or select one existing code cell, then execute that identified cell in the bound notebook. |
| `prompt_and_run` | Add a successor AI question that must choose one code cell through a handoff. |
| `run_and_prompt` | Execute identified code, then add and run a successor AI question only after successful execution. |

New code and an existing `cell_id` are exclusive. `after_cell_id` only places a new cell; it does not move existing code. A chain has at most eight steps. The successor runs through the notebook's native queue after the caller finishes, so the calling kernel execution never waits on itself. The browser checks the original panel, model, session, kernel, cell ID, and source before execution.

The code result records the actual execute-request message ID, source SHA-256, status, bounded text, and whether rich output was omitted. The successor receives that attributed result rather than guessed notebook output. A failed, changed, or unattributed execution stops the successor. Keep answer does not replay a completed handoff. Native Run All keeps its existing queue and stop behavior.

## Source map and checks

| Boundary | Files |
| --- | --- |
| Profile choice, inherited defaults, preview display | `schema/plugin.json`, `src/automaticTools.ts`, `src/contextControls.ts`, `src/contextStatus.ts` |
| Descriptor selection, budget, provider loop | `nbinlineai/automatic_tools.py`, `nbinlineai/prompt.py`, `nbinlineai/kernel.py` |
| Server files and authenticated route context | `nbinlineai/server_file_tools.py`, `nbinlineai/handlers.py` |
| Native handoff protocol and queue | `nbinlineai/kernel_execution_handoff.py`, `nbinlineai/frontend_bridge.py`, `src/executionHandoff.ts`, `src/executionQueue.ts`, `src/insertTools.ts` |
| Attributed execution output | `src/executionOutput.ts`, `src/kernelExecution.ts` |

Run checks from the implementation checkout with its repository environment. Rebuild and relink the frontend before browser tests, and do not build assets while an isolated browser server runs.

```bash
uv run --no-sync python -m pytest -q tests/test_automatic_tools.py tests/test_server_file_tools.py tests/test_tool_references.py tests/test_execution_handoff.py tests/test_kernel_preview.py
uv run --no-sync jlpm test:unit
uv run --no-sync ruff check nbinlineai tests
uv run --no-sync jlpm build:prod
uv run --no-sync jupyter-builder develop . --overwrite
uv run --no-sync jlpm exec playwright test tests/e2e/automatic-tools.spec.ts tests/e2e/execution-handoff.spec.ts
```

The browser tests own an isolated JupyterLab on port 8897, with temporary notebooks and a deterministic provider. They refuse the user's JupyterLab on port 8888. The optional subscription fixture checks the same host tool path without a paid model call when `NBINLINEAI_E2E_SUBSCRIPTION=1` is set. Record final check counts, independent review, and PR evidence after the gates finish.

In the current runner, background commands could not resolve external hosts, and installed Chrome stopped before the tests began. The pinned Playwright browser was not present, and its download could not resolve the host. An owned Rex terminal started system Chrome with a temporary Playwright configuration that selected `channel: 'chrome'`. The workaround applies only to this isolated test environment. The product and default test configuration do not depend on it.

## Local verification, 2026-12-30

| Check | Result |
| --- | --- |
| Full Python suite | 794 passed. Two existing Fastcore deprecation warnings. |
| Frontend unit suite | 129 passed. |
| TypeScript, Ruff, lockfile, internal links and diff hygiene | Passed. |
| Preview distributions | Wheel and source archive built and passed the artifact checker; nothing published. |
| Public API documentation | 158 of 158 typed and documented entries. |
| Rendered documentation | 73 pages, 34 saved notebooks, 99 tool rows; local links and anchors passed. |
| Saved answers and executed-tool evidence | 47 focused checks passed; all 17 new answers have observed effects. |
| Browser regression coverage | 132 distinct tests passed across the broad run and focused reruns, including the fake subscription transport. |
| Three worked lessons | One opt-in capture passed with real server, kernel, files and subprocess effects. |

The broad browser run exposed a fixture that parsed Jupyter's commented settings as plain JSON. The fixture now uses the server's parsed settings, preserving other fields. A video-frame color assertion also needed a small tolerance for lossy VP9 output. The affected cases passed on rerun.

Run subscription-only and unavailable-subscription checks in their documented separate configurations. The connected fake manager changes the expected status and does not belong in an unavailable-connection check. No external model or hardware acceptance result is claimed by these local fixtures.

Independent reviewers checked session binding, execution attribution, queue behavior, filesystem boundaries, cancellation, configured save hooks, profile grants, test isolation, and documentation. Findings were corrected and re-reviewed. The PR carries the exact commits and dispositions; local agent review does not supply a GitHub approval from another account.

## Fresh-install dependency compatibility

The first PR CI run passed its locked Python and frontend tests, then failed while importing the newly installed wheel. The public-index resolver selected `aidialog==0.0.61`, which lacks `fence_call_re` required by `python-fastllm==0.0.63`. The package now explicitly requires `aidialog==0.0.35`, the version already in the tested lockfile. The lock update changes no resolved package versions. The existing fresh-wheel CI import check remains the regression gate.

The rebuilt wheel installed from the public index in a new environment with 109 compatible packages, and isolated API and handler imports passed. The focused artifact, backend and runtime suite passed 118 tests.

The two cancelled macOS ARM runtime jobs had no runner and no executed steps. GitHub reported hosted-runner capacity constraints. Retry those variants on the new head; do not remove their required checks or infer a runtime failure from a job that never started.

## Example explanations follow-up

The website now explains the three lessons in the same tools-and-applications format as the earlier gallery. Each lesson includes learning goals, direct Python or manual JupyterLab steps, AI questions, expected results, and adaptation ideas. The automatic-tools lesson ships `lesson_note.txt` and demonstrates all five scoped file tools, including literal search. Its search can also match the saved notebook containing the query.

A refreshed isolated run captured 17 completed answers and readable observed-call tables beside their linked answers. Evidence notes have tool declarations disabled, so quoted result text cannot change a later question's menu. Existing receipt proofs and native source hashes remain checked. The saved answers still identify the deterministic provider; they do not claim an external model planning trial.

## Remaining work

The original source checkpoint did not publish a release. The 0.1.20 candidate now follows the separate [release record](release_0_1_20_review.md) and [release checklist](releasing.md). The phase 1b capture composites and phase 2 notebook delegation remain deferred. A later kernel-execution proposal is separate from these native cell handoffs and Agent's fresh subprocess tools.
