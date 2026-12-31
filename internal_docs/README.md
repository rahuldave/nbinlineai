# Internal documentation index

## Version 0.1.21 published and verified

PR #61 merged the [account and workspace implementation](account_workspace_implementation.md) into `main` at `416c0eb6d0e96e7929ac437d1c89c6496a38372e`. The source adds runtime model choices, effective tool instructions, folder commands and assets/data conventions. The [0.1.21 release record](release_0_1_21_review.md) tracks review, artifacts and publication. Release PR #62 merged as `24e1484aecee747347d62b0f2f8ebdac1ff2e9f9`. The annotated `v0.1.21` tag is pushed, both public PyPI files match audited hashes, and a fresh public-index installation, installed UI and live website checks passed.

## Version 0.1.20 published and verified

The [0.1.20 release record](release_0_1_20_review.md) documents the automatic tool profiles and native notebook handoffs release. Release PR #59 merged as `ba8a771`; the annotated `v0.1.20` tag points there. Both PyPI downloads match audited hashes, and a fresh public-index installation, installed UI and live website checks passed.

The [agent tools spec](agent_tools_spec.md) at `b8653a82` preserves the pre-work proposal. The [implementation record](agent_tools_implementation.md) covers Core, Agent, None, optional Media recordings, scoped server files, and three explicit handoffs integrated by PR #58. Experimental `ffd3ec6` supplied reference code; this release did not promote that branch wholesale. Read the [developer handoff](developer_handoff.md) for current delivery status.

The [published 0.1.19 release](release_0_1_19_review.md) includes Docments parameter descriptions, complete tool source documentation and the worked starter tutorial. Its record gives independent reviews, release CI, audited public hashes, fresh installation and live-site verification.

The [tool Docments handoff](tool_docments_handoff.md) records the main-based
source documentation, generated API reference and model parameter descriptions.
Its delivery status is recorded with the implementation branch.

The [starter tools tutorial handoff](starter_tools_tutorial_handoff.md) records the main-based lesson and factual repairs to current example instructions. It follows the November 11 prose review and keeps earlier execution records intact.

The [November 11 prose review](prose_cleanup_2026_11_11.md) records the nossaifd
and Declaude pass, preserved examples, checker exceptions and separate content
questions.

The [published 0.1.18 release](release_0_1_18_review.md) includes displayed code outputs in selected context and a discoverable catalog-group insertion helper. Its record contains independent reviews, complete CI, audited public hashes, clean installation and live-site verification.

[Project workflow](workflow.md) describes stable and experimental PR targets,
the primary checkout on `main`, owned topic worktrees, installed skills, CI and
safe cleanup.

**Documentation by branch:** approved pre-work specs, research and task prompts
are read from a recorded `main` revision, normally through
`/Users/rahul/Projects/nbinlineai/internal_docs/`. Implementation handoffs
are read from the branch containing that code. See [revision selection and
documentation PRs](workflow.md#documentation-by-branch), including dirty or
stale primary checkouts. Public docs and examples also follow their code.

Historical release-baseline review: **2026-09-24**, after the **0.1.14** release. Public PyPI archives and download hashes, a fresh PyPI-index install, compatibility CI, source and live documentation were verified; see [the release record](releasing.md). Context selection shipped in 0.1.8; clearer controls in 0.1.9; AI-cell backgrounds, editable starters, prompt focus and code insertion in 0.1.10. Version 0.1.12 retained 51 curated tools with pure Python search/document parsing and deferred the four remold syntax tools; 0.1.11 introduced the expanded catalog and disposable project example. The Jupyter AI/Codex examples include an authenticated agent trial. These files are public repository content, although excluded from PyPI archives and the documentation site.

The [current handoff](developer_handoff.md) describes released behavior through 0.1.21. The [0.1.17 release record](release_0_1_17_review.md) describes the common-instructions release, independent reviews, public artifact hashes, clean installation and site verification. The [0.1.16 release record](release_0_1_16_review.md) preserves the earlier full-delta review and media-tool release evidence. Verify applicability to your code branch.

The [worked notebook acceptance record](worked_notebooks_acceptance.md)
preserves PR #35's source checkpoint, real saved examples, paired tool evidence,
documentation checks and the live-interaction gates that remained at that time.
The later background refresh below records 29 additional saved gallery answers.
The dated checkpoint is separate from the release history.

The [2026-10-21 background worked-example refresh](worked_examples_background_run.md) records 29 new real AI answers, preservation of all 158 earlier answers, synthetic-media boundaries and source-only delivery.

## Browser and media source implementation

The approved [API spec](browser_media_tool_spec.md) was recorded at main
`61fa3fe517999d8f88ff328a99fc86a34dfb470b`; the selected
[task prompt](browser_media_tool_task_prompt.md) is commit
`e3fcf33b20ec10cd511129cd1672b98d307e4a5c` (merged by PR #26).
The [foundation](browser_media_foundation_handoff.md),
[capture](browser_media_capture_handoff.md),
[live outputs](browser_media_outputs_handoff.md),
[playback](browser_media_playback_handoff.md),
[transformations](browser_media_transforms_handoff.md), and
[image attachment](browser_media_attachment_handoff.md) handoffs describe
their respective implementation branches and test boundaries. The
[acceptance record](browser_media_acceptance.md) tracks the combined 96-tool
source inventory, verified checks and remaining platform limits; it is not a
release record. Read each handoff at the commit containing its code, since
earlier pending-PR statements may describe historical topic checkpoints.

Quarto notebook-gallery source merged by PR #30 as `8ce8e2e`. The browser/media
foundation merged by PR #29 as `90c5aee`. Capture plus live outputs source
merged by PR #31 as `11eae2b`. Playback and transformations merged by PR #32
as `b38d684`, and image attachment merged by PR #33 as `d862d46`. All 45
approved new public APIs are now on `main` as source, yielding 96 public tools
plus three setup helpers. These additions and the five application notebooks
are included in published 0.1.16; see the [release verification](releasing.md#version-0116--published-and-verified).

## A new task's reading order

1. [AGENTS.md](../AGENTS.md): constraints, invariants, tools, and verification workflow.
2. [Developer handoff](developer_handoff.md): released state, source map, testing details, and known limitations.
3. Read [Automatic tools and notebook handoffs](agent_tools_implementation.md) for the implementation released in 0.1.20, then [account and workspace implementation](account_workspace_implementation.md) for the implementation released in 0.1.21.
4. [Cell/kernel model and context selection](cell_kernel_model_and_context_selection.md) covers the released snapshot, selection, tool discovery, budget, preview and execution boundaries.
5. [Bundled tools and frontend interface](bundled_tools.md) describes released tools and transports, with a pointer to the new source contract.
6. [Release records](releasing.md): tested and published versions, hashes, and deployment results.

## Approved experimental design

- [Notebook execution handoff spec](notebook_execution_handoff_spec.md) gives the approved
  same-notebook contract for `add_code_cell_and_execute`, `prompt_and_run` and
  `run_and_prompt`; queued terminal handoffs, stable IDs and actual run results.
- [Copyable implementation task prompt](notebook_execution_handoff_task_prompt.md) gives
  experimental topic worktree and PR instructions; primary checkout stays on `main`.

These pre-work documents are maintained on `main`; record their approved
revision when implementing them. They do not add runtime functionality. The
experiment's implementation handoff belongs on its own branch until promotion.
The new main-based source checkpoint has its own [implementation record](agent_tools_implementation.md)
and selected PR target; it does not promote the experimental branch wholesale.

## Context-selection implementation references

- [Feature brief and recommended semantics](context_selection_next_feature.md)
- [Frontend feasibility and upstream evidence](context_selection_frontend_feasibility.md)
- [Copyable task prompt](context_selection_task_prompt.md)

The brief and task prompt preserve the original design contract. Context selection is published in 0.1.8; the handoff and release record contain the source tests, final artifact checks, clean-install verification and publication hashes.

## Research and historical decisions

| Document | Status and purpose |
| --- | --- |
| [JupyterLite feasibility](jupyterlite_feasibility.md) | 2026-09-25 exploration: published frontend loads in Lite Notebook/Lab; embedded Pyodide execution succeeds; current AI server routes need a port. |
| [Browser, app and local-media tools](browser_media_tool_research.md) | September 28 dialoghelper survey; camera/video/audio, local Jupyter-folder saves, no extra browser extensions, desktop/mobile gaps and main-versus-handoff dependencies. |
| [Browser and media API spec](browser_media_tool_spec.md) | Proposed callable APIs, dialoghelper naming, camera video, local saves, image attachment, ownership and verification; apps deferred; no runtime implementation. |
| [Browser/media implementation task prompt](browser_media_tool_task_prompt.md) | Approved Astra orchestration with six Sol-6 implementation/test workstreams, existing/new tool-to-notebook example coverage, isolated worktrees and staged delivery to main; apps excluded. |
| [Deferred notebook-app direction](notebook_app_direction.md) | Future ipywidgets/anywidget and inline JavaScript direction; separate spec and implementation deferred until after browser/media work. |
| [Notebook execution handoff research](notebook_execution_handoffs.md) | September 25 Solveit/Jupyter execution and cell-identity research, preserved from the experiment. The approved handoff spec resolves its initial open choices. |
| [One-kernel RLM and Python 3.14 research](one_kernel_rlm_python314.md) | September 25 follow-on investigation of REPLs, interpreters and event loops; future work after handoff primitives, before multiple kernels. |
| [ChatGPT subscription runtime gate](chatgpt_subscription_gate.md) | Pinned runtime isolation evidence, the superseded strict one-request gate, local live acceptance, and cross-platform CI results for 0.1.13. |
| [ChatGPT subscription integration spec](chatgpt_subscription_integration.md) | Implemented 0.1.13 contract: packaged pinned SDK/runtime, ChatGPT sign-in, notebook-owned structured tool plans (no ACP), exact host-submission budget, private runtime cwd, disabled native direct files, API coexistence and release checks. |
| [Subscription implementation task prompt](chatgpt_subscription_task_prompt.md) | Historical 0.1.13 task contract and acceptance checklist; use the handoff and release record for current status. |
| [Subscription configuration preview](design/chatgpt-configure-ai.html) | Historical interactive design reference with [editable source](design/chatgpt-configure-ai.fragment.html). All interactions are simulated; its active file-scope control is superseded by the current read-only “Notebook tools only” contract. |
| [Jupyter AI directories and permissions](jupyter_ai_directory_and_permissions.md) | Empirical kernel/ACP directory tests, adapter-policy source review, and direct Codex sandbox tests with 0.155 and SDK runtime 0.156.1. ACP is prior art only. |
| [Prompt intent and cell landmarks](prompt_intent_design.md) | Shipped in 0.1.10: distinguish the cell or task being asked about from wider context, with shared instructions and editable prompt starters. |
| [Jupyter AI coexistence](jupyter_ai_compatibility.md) | Pinned official Jupyter AI/ACP research, isolated co-install evidence, execution-command differences, and separate authentication boundaries. |
| [Codex ACP example run](codex_acp_example_run.md) | Successful authenticated Codex trial through Jupyter AI: read, repair and execute explicit code cells while preserving the inline questions. Includes versions, isolation and limits. |
| [dialoghelper catalog](dialoghelper_tool_catalog.md) | Pinned upstream capability survey: portable tools, tools needing browser integration, Solveit-specific facilities, and current implementation mapping. |
| [Fastcore tools and next candidates](fastcore_tool_candidates.md) | September 23 upstream survey and 0.1.12 implementation matrix for 51 tools, including source search, tracing, checked edits, and live-cell operations. |
| [ipylab assessment](ipylab_frontend_bridge_assessment.md) | Historical alternatives analysis; its proposed narrow bridge shipped in 0.1.6, and direct `insert_tools` comms shipped in 0.1.7. No ipylab dependency. |
| [ai-jup analysis](ai_jup_research_and_design.md) | Pinned original source study: cell metadata, context, live values, schema conversion, extension packaging, licensing. Its Lisette proposal was superseded. |
| [FastLLM and subscription research](fastllm_and_chatgpt_subscription.md) | Historical API transport decision and now-superseded future Codex App Server proposal; use the 0.1.13 spec and release record for implementation status. |
| [MVP implementation](mvp_implementation.md) | Historical implementation/test log through 0.1.5; use current handoff and release records for present behavior. |
| [Response style followups](response_style_followups.md) | Historical 0.1.4 design; subsequent releases completed Keep defaults, native Run All, examples and tools. |

Public documentation: the [manual index](../docs/user-guide.md) links eight chapters, including [Context selection](../docs/manual/context-selection.md); the [FAQ](../docs/faq.md), [tools reference](../docs/tools.md), [examples](../docs/examples.md), [architecture](../docs/architecture.md), and [development guide](../docs/development.md) remain separate. The split manual and refreshed screenshots are included in 0.1.14 and verified on the website. Update public instructions whenever a shipped feature changes; keep future proposals clearly labeled here.

The [application examples handoff](application_examples_handoff.md) records five
application tutorials merged by PR #43 and shipped in 0.1.16, plus the original
read-only audit of 25 notebooks. It distinguishes actual Python values from
browser receipts and AI snapshots. The later background refresh adds saved model
answers; neither record establishes new physical-device acceptance.
