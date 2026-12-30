# Notebook agents: default tools, composite operations and delegation

> Implementation note (2026-12-30). The user selected current `main` as the
> implementation baseline and PR target, superseding the experimental target
> in this proposal. This topic implements phase 1a and the three opt-in native
> notebook handoffs. Phase 1b composite captures and phase 2 delegation remain
> proposals. See [the implementation record](agent_tools_implementation.md).
> The proposal below retains the technical scope of committed spec revision
> `b8653a82b1bc5172649c3a7e444bb16a6b6c4390`, with plain-language edits.
> Its full acceptance list does not mean that every later phase is implemented.
> This source work is unreleased.

**Status:** proposed pre-work specification, 2026-12-17; revised
2026-12-30. No runtime change, release or promotion is authorized by this
draft. Recovered from the retained mirror of the December proposal at
`15461727cce774074017233aab9fa158701edf3f`; the original Git object is
unavailable. The revision puts editing and subprocess execution together
in the Agent profile.

**Reference revisions:** main `cb86992bd3c38c51e4b8801a1a5d011795f0515f`
(0.1.19); experimental integration
`541fe37938b27f35c285425d90eaa2f14f430de6` (older code baseline).
This design is based on current main contracts, not an assertion that the
experimental branch already contains them. Pre-work documentation targets
main. The original proposal targeted owned topics from
`codex/agentic-notebook-experiments`, after reconciling the required runtime
prerequisites. The implementation note above records the later main target.
Do not merge main merely to obtain this spec.

## 1. The goal

An AI question should be able to do useful work without the user first
importing a library, declaring a dozen functions, or manually coordinating
each step. The AI answer should contain the result of that work. For example:

- "Find the configuration in this project and explain it." The agent lists,
  searches and reads files on the Jupyter server.
- "Create a script that does X and test it." With editing and execution
  enabled together in Agent, the agent creates the file, tests it if the
  kernel can access that same file, and reports the results.
- "Take a photo of me and save it." With media tools enabled, one tool
  presents a preview and capture control, saves the photo and returns the
  result; no second AI question or intervening Python setup is needed.

Start with one logical agent per running AI question, with its orchestration
in the existing Jupyter Server process. The kernel, model transport and
subprocesses can run in other processes. No new agent daemon, gateway,
second notebook server or distributed scheduler is required.

## 2. Architectural boundary: extend, do not replace Jupyter

The existing `run_prompt` in `nbinlineai/prompt.py` already runs a model/tool
loop, and `PromptHandler` in `nbinlineai/handlers.py` carries events and
answers over authenticated SSE. Extend that loop rather than introducing
a second agent runtime. Both API and ChatGPT subscription transports use
the same host-owned tool selection, dispatch and result contracts.

```text
JupyterLab AI question
    |
    | existing authenticated prompt request
    v
Jupyter Server: run_prompt
    |---- model request / tool plan
    |---- server-local tools (files, search)
    |---- live document / browser actions (existing SSE + reply)
    |---- bound kernel's user-declared Python tools
    |---- await terminal tool result; update context; repeat
    v
existing SSE -> paired AI answer Markdown cell
```

Preserve these boundaries:

- The live JupyterLab model is authoritative for open cells, including
  unsaved edits. The bound kernel is authoritative for its Python objects.
  The saved notebook is a separate artifact.
- Keep ordinary Markdown AI question/answer cells, stable cell IDs,
  public `INotebookCellExecutor`, native Run All/Shift+Enter, per-notebook
  queues, Keep settings and cancellation/error behavior. Do not intercept
  arbitrary kernel messages, replace the kernel manager or patch
  IPython execution hooks used by other extensions.
- Use the existing server extension initialization to register our
  built-in capabilities. Do not modify other extensions' configuration,
  global kernel startup files or the user's Python namespace on notebook
  open. Do not start kernels merely to register or preview server tools.
- Use the existing authenticated frontend-action/reply transport for
  model browser operations and execution-bound comms for Python helpers.
  Preserve Run All boundaries and owner identifiers. Focus changes must
  not redirect an action.
- Keep ChatGPT's native direct file, shell and external agent tools
  disabled. The tools in this proposal run through the notebook host,
  including when the model uses the subscription runtime. They do not
  change its sandbox or require ACP.

See [bundled tools](bundled_tools.md), [current handoff](developer_handoff.md),
[context selection](cell_kernel_model_and_context_selection.md),
[subscription integration](chatgpt_subscription_integration.md) and
[Jupyter AI coexistence](jupyter_ai_compatibility.md) for existing contracts.

## 3. First increment: automatic tools, one agent, bounded operations

### 3.1 Tool profiles

Add a small server-side capability registry that offers tool schemas and
dispatch descriptors independently of notebook Python imports. Reuse
existing implementations and schema documentation wherever applicable.
The model sees only enabled tools, not the whole bundled catalog.

Proposed initial profiles (names are working names, not released APIs):

| Selection | Automatically available | Purpose |
| --- | --- | --- |
| Core (default) | Existing `list_cells`, `read_cell`; new `server_list_files`, `server_search_files`, `server_read_file` | Inspect live notebook and server project. |
| Agent | Core plus existing `insert_markdown`, `insert_code`, `replace_cell`, `cell_str_replace`, `cell_insert_line`, `cell_replace_lines`, `delete_cell`, `move_cell`, `copy_cell`, `split_cell`, `merge_cells`; new `server_create_file`, `server_replace_file`; existing `run_python`, `run_shell` when supported by the bound kernel | Edit the live notebook and scoped project files, and execute bounded Python or shell subprocess commands. |
| Media (add-on) | Proposed `take_photo`, `take_screenshot`; existing `record_camera`, `record_microphone` | Complete user-visible capture operations. |
| None | No automatically offered tools | Existing explicit declarations only. |

In the current phase 1a implementation, Media adds only `record_camera` and
`record_microphone`. The two capture composites remain phase 1b proposals.

One compact notebook Tools setting selects Core, Agent or None, with
Media as an independently selectable add-on (None disables all automatic
tools). The installation default is Core, configurable by the user; a
notebook may override it. Switching to Agent once grants the packaged
live-notebook and server-file editing tools together with bounded Python
and shell subprocess execution; no separate Execution add-on or second
activation is needed. Clearly label the editing and command-execution
grant together when choosing Agent, including that commands run with the
kernel OS user's permissions and are not confined to the server-file scope.

Settings inheritance must not dirty a notebook that has not explicitly
changed its settings. Label the automatic Core grant in the Tools setting
and preview, including that selected file contents can be sent to the
chosen model transport as bounded tool results. Core grants new access to
existing notebooks; users can turn it off using None. Core never offers
automatic editing or command-execution tools, and Media is not silently
enabled. Availability is capability-dependent; unsupported tools are
omitted with a clear reason in the tool preview. A future catalog group
can use the same mechanism without requiring a different registration
route.

Agent live-notebook edits use the existing origin-bound frontend actions
and stable cell IDs, including source-checked replacements and structural
edits of ordinary cells. Preserve expected-source and match-count checks,
metadata, output clearing for code source changes, and the existing
restrictions on AI cells. These operations change the live model; they
never imply saving or executing a cell. File editing uses the checked
server operations in section 3.3, not direct writes to open notebooks.

Existing `&function` declarations remain the way users offer their
own functions or pick individual bundled tools, including explicitly
declared action tools even when the automatic profile is None. Users
can still import and use Python functions normally and still call
`insert_tools()`. Automatic profiles add to the existing tools syntax.
Packaged kernel tools may be resolved lazily by the existing
kernel dispatch machinery from a trusted, fixed package registry;
avoid persistent user-visible Python bindings. If the package is
unavailable in a separate kernel environment, explain how to install it
if the user wants those tools; server-native tools still work. No
automatic import of arbitrary files discovered in a project.

### 3.2 Selection, dispatch and budgets

Resolve the automatic profile, then the existing explicit declarations
from eligible Markdown and AI questions before trimming optional
context. Explicit declarations take precedence over an identical
automatic exported name. Deduplicate schemas by exported name; show
the final selected tool in preview. Route calls using the registered
descriptor or resolved callable identity, never merely the spelling of
the function name (including aliases of the special tools).

Keep per-cell `toolsInclude`, current-question-only context behavior,
and current-question-only live `$` references. Automatic tools do not
depend on the context text window.

**Relax the existing 20 combined tool/variable reference cap in phase 1a.**
The 19-tool starter group already nearly fills it, and automatic tools
and notebook delegation will make a limit of twenty increasingly
inappropriate. Distinguish three independent limits:

- A proposed host maximum of **128 distinct offered tool schemas**
  after explicit/automatic selection, alias handling and deduplication.
  This includes both automatic and explicitly declared tools; respect
  any lower supported transport/model limit. The ceiling is a guard.
  Offer only the enabled profile and explicitly selected tools by default.
- Retain a separate maximum of **20 distinct live variable references**
  in the current question. They no longer consume tool-name capacity.
- Retain the **64,000-character host submission budget** for each
  request, including schemas and expanded variable values. Large
  toolsets may hit this real budget well before the count ceiling.

The 128 ceiling is an initial engineering guard, not a claim every model
accepts 128 tools or every collection of that size fits. Bound
discovery before performing expensive kernel introspection; if larger
collections require batching, use bounded, identity-checked introspection
with an aggregate deadline and no added effects on preview. Apply the
same policy to the server discovery/validation path, `tools_markdown`,
`insert_tools` and catalog helpers, frontend context-report parser and
preview, provider schema assembly and user documentation.

Avoid
independent hardcoded twenty-name checks that reject otherwise valid
requests. If a chosen set exceeds either the count or serialized
budget, explain the limit and how to reduce the selection; never
silently discard explicit selections. Use the same assembly in preview
and execution.
No model calls, file changes or tool execution in preview. Update the
model's tool preamble as well as preview to distinguish host server,
live-document/browser and kernel tools; do not tell the model that all
tools come from the kernel or reopen subscription-native tools.

Use existing provider-neutral tool validation and tool history. Each
host-assembled submission must retain the 64,000-character estimate
contract, with mandatory prompt, schemas and executed tool groups
budgeted before optional context. In particular the subscription
transport must retain its exact serializer/envelope check.
`maxToolSteps` continues to count validated tool-plan groups, not
internal provider calls or individual steps inside a composite. Each
composite has its own bounded execution limits. Never repeat effects
to re-budget or recover a provider request.

A run executes tools serially in this increment. It awaits completion,
then passes a bounded result or a structured error to the model and
continues with the same run; no automatic execution of unrequested text
or fenced code. Failed, uncertain and cancelled operations are distinct;
never retry a side effect simply because acknowledgement was lost.

### 3.3 Filesystem: the server is not necessarily the kernel machine

Use the authenticated Jupyter Server's ContentsManager and local
`FileContentsManager` root for the initial server filesystem capability.
The default relative directory is the originating notebook's directory
under that root, not the server process cwd or the kernel cwd. The user
can explicitly select a wider scope within the authorized server root.
Paths are relative to that scope. Derive the path from the authenticated
SessionManager record, not browser-provided paths or call arguments.

Freeze the authorized scope for the run and revalidate the originating
session, path and kernel before dispatch; a rename or changed binding
invalidates that scope rather than silently widening or redirecting it.
Reuse the existing NotebookScopeResolver where appropriate, without
making its saved-file/local-root requirements prerequisites for existing
API prompts or user tools.

Preserve the extension's single-user server boundary.

Existing kernel filesystem tools keep their own semantics and must be
labelled as kernel-side tools. Results identify whether paths are on
the server or kernel; never assume they share a filesystem. A workflow
that writes a server file and then runs it in the kernel must establish
that the kernel can access that same file, or explain the limitation
instead of testing a different file with the same name.

- List and search with bounded entries, matches, bytes and time; read
  bounded text with truncation information. Enforce credential and hidden
  control-path exclusions for listing, searching and direct reads,
  including paths outside the default crawl. Exclude large/binary data. Tool results
  may be sent to the selected model; the notebook-directory scope is
  an access boundary, not a complete sandbox or secret detector.
- Validate normalized paths and containment, including symlinks and
  write-time race protections. Existing prompt execute-kernel
  authorization is insufficient for server file access. Check the
  authenticated user's Jupyter Server authorizer for the corresponding
  contents read/write action at dispatch. Enforce contents permissions
  and visibility policy; unsupported authorization/visibility semantics
  fail closed. Never give file tools unrestricted OS paths or infer extra
  rights from a provider login.
- Create a new file without overwriting. Replace a file only against an
  expected content hash/version (or exact checked text); conflict means
  no write. Use safe writes and return the final path/version.
- These tools may inspect a saved notebook as a saved artifact, but
  must not modify .ipynb files. Use live-model actions for open notebooks;
  lifecycle and safe editing of other notebooks are phase 2.
- Initial raw filesystem tools are limited to compatible local contents
  backends. For remote or custom contents managers, expose only
  operations that can honor equivalent scope and permission semantics;
  otherwise mark them unavailable rather than silently falling back
  to the server's OS filesystem.

Agent includes subprocess execution, a more powerful grant than scoped
file access. Document the Agent command-execution capability as running
with the kernel OS user's permissions, not as a filesystem sandbox.
Use `run_shell` for shell/process commands and `run_python` for Python
subprocess commands. Selecting Agent offers both where supported; the
model must explicitly call a validated tool to run a command.

Never run arbitrary Python or shell supplied by the model inside the
Jupyter Server process. Blocking I/O must not block the server event
loop. Preserve the existing execution time and output limits.

The simplest first version uses existing subprocess tools, whose
Python state is not the live notebook namespace. A subsequent **phase
1c** may offer opt-in `execute_python` in the *idle bound kernel*,
through an ordinary Jupyter execute request with matched message IDs,
bounded output, no stdin and normal execution authorization. This
requires proving coexistence with native execution and other clients.
The operation must not hijack a kernel, bypass a queue or interrupt
unrelated work.

On uncertain completion, report uncertainty rather than replay.
If safe admission cannot be established, defer that operation to the
identified-cell execution handoff work. Existing explicitly declared
kernel functions continue to use their existing dispatch.

### 3.4 Composite tools: fewer model decisions, fewer user steps

Keep low-level primitives available for advanced workflows; compose
common operations under a single schema with meaningful defaults.
Composition should be deterministic host code, not a prompt to another
model or a succession of AI cells.

Proposed first two composites:

- `take_photo(save_to="auto", facing="user", max_size=1280)` opens
  its own temporary camera source, shows a local preview and explicit
  Capture/Cancel controls, captures a frame on the user's action,
  optionally saves a new file, returns a media descriptor and releases
  its temporary source. `save_to=None` keeps the capture in memory.
- `take_screenshot(save_to="auto", max_size=1280)` offers the
  user-clicked browser display chooser, then lets the user capture a
  frame; returns the saved path or in-memory descriptor and stops
  only its own share. Never bypass browser activation or permissions.

Reuse the existing media ownership, preview, storage, path, receipt
and size contracts. The Media add-on authorizes media saves under the
existing media-save policy, independently of Agent file editing; make
that grant clear in the setting and retain contents authorization for
saves. `record_camera` and `record_microphone` already
provide temporary-source lifecycle composition; expose those instead of
introducing duplicate record APIs. Cancellation, denial, timeout,
navigation and error must clean up temporary resources without stopping
unrelated or previously active sources. Do not recapture on an uncertain
save. Audit other high-friction combinations after these examples;
introduce composites only where they remove a recurring workflow.

The AI run should await a terminal result of the operation, not treat
the initial "requested" receipt as a successful photo. Use the existing
browser operation registry and authenticated action path, extended
where necessary with owner-bound terminal completion/progress delivery.
Bind even an ordinary prompt with no preexisting image attachment to
the originating tab/model media owner, associating its run/action IDs
with the unique media operation ID. Separate the existing frontend
action acknowledgement wait from the bounded operation-terminal wait;
capture and recording may outlast the acknowledgement timeout. An AI
run may show a compact waiting state while the user chooses; allow
cancellation and a bounded permission/interaction timeout. On SSE
disconnect, cancel the owned operation and ignore late replies.

One composite call owns one operation with one final outcome. The
model can continue with its next tool call without a new AI question.

Direct Python calls still return mutable receipts promptly and may be
inspected in a later cell. Never synchronously wait in the active
kernel shell for its own browser acknowledgement. Both paths use the
same underlying operation; only the server agent waits for completion.

A media descriptor is not the image or audio contents. Preserve
explicit `attach_media` confirmation to a specific AI question and
its subsequent execution semantics. Capturing or saving media must not
automatically send its pixels to a model. Inline same-run image analysis
would require a distinct authorized attachment design; this increment
does not promise it. See [media capture](../docs/browser-media-capture.md)
and [media attachment](../docs/browser-media-attachment.md).

## 4. Second increment: other notebooks as other agents

Build on the same tool registry and run loop. A child agent is initially
an ordinary notebook, with its own session/kernel, AI question, tool
profile, queue, visible answer and run identity. Do not build a separate
agent transport or require a proprietary notebook gateway.

Proposed operations, with exact signatures in the later phase-2 spec:

- List accessible notebooks; create a new notebook using Jupyter
  ContentsManager, with no overwrite. Open it or locate its live model.
- Add a question to its live document, start its AI-cell execution,
  and return a child run handle. First support a connected Lab client;
  headless collaboration/document ownership needs separate validation.
- Obtain run status and terminal result by handle, or await completion
  asynchronously from the server-side parent run.
- Combine those into `delegate_to_notebook`. Create or reuse an
  authorized notebook, submit a task and return a bounded result and a
  reference to the child's answer. The child notebook is an inspectable
  record of its work, not hidden conversation state.

Use the standard Jupyter sessions, contents, kernels and live models.
For closed notebooks use saved content with explicit ownership/version
checks or open a live model before mutating. Never write behind an open
document; never use the currently focused panel to infer a target.
Respect existing Keep, execution queues and UI cancellation. The
[identified-cell handoff spec](notebook_execution_handoff_spec.md)
defines the prior terminal scheduling design for inserting and running
visible cells; reuse it where required, rather than running native
cells out of band.

Limit child count, depth, total steps, result size and run duration;
inherit or narrow the parent's capabilities, never escalate them.
Initially allow an independently running child kernel only. Waiting on
oneself, a busy same-kernel dependency, or a cycle must fail clearly.
Cancellation propagates to descendants owned by that run, not unrelated
notebook activities. Preserve the child notebook and terminal outcome.

Do not start the next execution behind an answer whose delivery is
uncertain. Parallel children, persistent messaging between notebooks
and resumable runs can follow; they are not prerequisites to a single
delegation.

## 5. Where await belongs

There are three distinct kinds of waiting. They should not be conflated.

| Wait | When | Reason |
| --- | --- | --- |
| Server awaits a tool or browser operation, continues the current AI run | Phase 1 | Already the direction of the existing async server architecture; necessary for a simple usable agent. |
| Parent server task awaits another notebook's independently scheduled agent | Phase 2 | Same server event loop can continue serving both; standard separate sessions/kernels avoid same-shell dependency. |
| Python in an executing cell awaits an agent or cell that may call again into the same kernel | Later | Requires a defined execution handoff/concurrency contract; Python's top-level await by itself does not free the occupied shell for another execute request. |

For the third case, distinguish a Python coroutine waiting for independent
server work from work requiring its own kernel. The former may be feasible
earlier, but the latter must not be promised until terminal handoffs
and any needed kernel concurrency mechanisms are verified. Start with
the approved P0 -> C1 -> P1 terminal handoff design if native cells are
needed, then investigate the [one-kernel RLM / Python 3.14](one_kernel_rlm_python314.md)
direction and [Jupyter kernel subshells (JEP 91)](https://jupyter.org/enhancement-proposals/kernel-subshells/).
Do not make nonstandard subshell behavior a prerequisite for phases 1
or 2. The proposed order is a deliberate refinement of the older
research sequence, not an assertion that the approved handoff spec or
one-kernel work has been implemented.

## 6. Delivery and acceptance

The original proposal split implementation into small experimental PRs.
The current phase 1a topic targets main, as noted above. The proposed
sequence remains:

1. **1a: profiles and registry.** Automatic Core/Agent/None and optional
   Media selection, schema discovery and coexistence with explicit user
   tools, relaxed tool-name limits, scoped server files, live-notebook
   editing and bounded subprocess execution together in Agent. Use the
   existing server loop and answer delivery.
2. **1b: composite operations.** Implement photo and screenshot and
   terminal completion in the same agent run. Preserve direct Python
   receipt behavior and existing media primitives.
3. **1c: execution refinement.** Existing subprocess tools ship in Agent
   with 1a. Investigate safe idle live-kernel execution separately;
   do not hold 1a/1b or multi-notebook delegation hostage to nested
   same-kernel execution.
4. **2: notebook delegation.** Write the detailed notebook lifecycle
   and child-run contract after phase 1 experience, including any
   needed identified-cell handoff prerequisite.
5. **3: Python-facing await / same-kernel recursive work.** Separate
   design and experiments; no runtime dependency from earlier phases.

Phase-1 acceptance uses deterministic providers (including the structured
subscription tool-plan path) and a real isolated Lab with a real kernel:

- In a new notebook with no bootstrap imports, core schemas appear in both preview
  and actual request; a multi-step file-reading question completes in
  its paired answer. Preview/open does not dirty the document.
- Agent profile creates and checked-edits project files; conflict,
  traversal, symlink, permission, unsupported backend and file size
  failures are bounded. Explicit contents denial despite authorized kernel
  execution, attempted payload scope widening, and notebook rename/session
  changes cannot expose or change files. Kernel cwd and server scope
  differ in a test; a separate filesystem is correctly reported as such.
  No notebook is overwritten by server file tools. Agent also inserts
  and checked-edits live ordinary Markdown/code cells, including unsaved
  source and structural edits; stable-ID, stale-source, ownership and
  AI-cell protections are retained. A code insertion or edit does not
  execute or save the cell. Core alone offers no automatic file or notebook
  writes; explicitly enabled Media retains its separate save policy.
- No automatic tools under None; explicit imports and aliases still work.
  Name collision, per-cell tools selection, context trimming, 64k
  estimate, provider recovery and maxToolSteps have regression coverage.
  Verify 19 starter tools with automatic tools and live variables.
  Verify more than 20 distinct explicit tools on a real kernel and
  frontend and helper acceptance above twenty. Check separate variable
  limits and deduplicated combined counts. Reject requests at transport,
  schema or provider limits before any effects occur.
- With Agent selected, deterministic tool plans run actual `run_shell`
  and `run_python` commands and return bounded subprocess results without
  a separate Execution setting. Verify a file-edit-and-command workflow
  when the server and kernel can establish the same file, and bounded
  failure/limitation reporting otherwise. Core and None do not offer
  automatic editing or execution schemas; explicit declarations retain
  their existing semantics. A kernel environment without the bundled
  package still supports server tools and correctly reports unavailable
  packaged kernel tools. No bootstrap imports or execution of model prose.
  A rejected call has no effects; cancellation stops new dispatches and
  requests cleanup of owned work, but does not undo completed actions or
  guarantee rollback of an already-started subprocess.
- One AI question invokes a composite and receives its terminal outcome
  without an intermediate question or bootstrap cell. Deterministic
  browser fixtures cover success, cancellation, permission denial,
  timeout, navigation, focus changes and source cleanup; assert stable
  controls and completed results, not transient status text.
- Existing direct Python media receipts, explicit attachments, native
  Run All, Keep defaults, stop behavior and coinstalled-extensions
  boundaries remain intact. An actual camera/display acceptance check
  is separately recorded; synthetic media does not prove hardware
  support.

Follow the [project workflow](workflow.md) and current handoff. Use
isolated browser server 8897, full runtime CI and independent review
for implementation; never use the user's Lab on 8888. A release or
later experimental-to-main promotion needs separate authorization.
Do not make paid provider calls for this proposal.

## 7. Research lineage

The [dialoghelper catalog](dialoghelper_tool_catalog.md) describes the
upstream notebook and tool functions. DialogHelper's dialog creation,
message insertion, prompt execution, and skill discovery are useful
capability precedents; they are not a reason to adopt its server
protocol or implementation. Recent research also reviewed
[DialogHelper core](https://answerdotai.github.io/dialoghelper/core.html),
[pyskills](https://github.com/AnswerDotAI/pyskills),
[Rustygate 0.1.62](https://pypi.org/project/rustygate/0.1.62/) and the
[Jupyter Server REST API](https://jupyter-server.readthedocs.io/en/latest/developers/rest-api.html).
Our initial registry is a fixed installed capability set; later
skill discovery can be an explicit, trusted optional tool group.
No upstream code is copied. The architectural choice is to keep
nbinlineai a Jupyter extension, not to recreate Solveit's gateway.
