---
title: Automatic tools and notebook handoffs
---

# Automatic tools and notebook handoffs

**Version:** Automatic tool profiles and native notebook handoffs require nbinlineai **0.1.20** or later. The folder tools in the table below are part of the source update after 0.1.20; published 0.1.20 does not include them. Upgrade the Jupyter server installation and any separate kernel installation, then restart those processes before trying the examples.

An AI question can use a small set of tools without a setup cell. The notebook's **Tools** choice controls that automatic set. You can still offer your own Python functions or individual bundled tools with ``&`name` `` in the question or an earlier Markdown note.

## Choose an automatic tool set

The notebook header offers `Tools: User default (Core)`, **Core**, **Agent**, and **None**. The user default is Core unless you change `defaultToolProfile` in JupyterLab's nbinlineai settings. A notebook choice overrides that setting and is saved with the notebook. An inherited choice does not change the notebook file when you open or preview it.

| Choice | Automatically offered | What it allows |
| --- | --- | --- |
| **Core** | `list_cells`, `read_cell`, `server_folder_info`, `server_list_files`, `server_search_files`, `server_read_file` | Read live cells and bounded text from files in the selected server scope. |
| **Agent** | Core, live ordinary-cell editing, `server_ensure_directory`, `server_create_file`, `server_replace_file`, `run_python`, `run_shell` | Edit the open notebook and scoped server files; run bounded subprocess commands with the kernel user's OS permissions. |
| **None** | No automatic tools | Use only functions you explicitly declare with `&`. |

The separate **Media** checkbox adds `record_camera` and `record_microphone` when Core or Agent is selected. It starts off. Recording can save files by default, so Core with Media also permits those saves. Browser permission and visible controls still apply, and a capture is not an image attachment. **None** also turns off automatic Media. See [browser capture](browser-media-capture.md) and [image attachment](browser-media-attachment.md).

Core file reads can send selected file content to your chosen AI connection as bounded tool results. Review the scope before asking a question about files. Agent grants editing and command execution together. Its `run_python` and `run_shell` tools start fresh processes on the kernel machine; they do not execute code in the live notebook namespace.

Those commands use the kernel user's OS permissions, which are wider than the server file scope. The model must call a validated tool before any command runs. Core does not automatically offer commands or edits.

Open **Details → Check context** to see the final available tool names and reasons a tool is unavailable. Checking does not call the AI provider, run a tool, or change files. A missing bundled package in a separate kernel environment can make packaged kernel tools unavailable; server file tools can still work. Install nbinlineai in that kernel environment if you want its kernel tools. See [setup](manual/setup.md).

## What the model is told

Each question includes a fixed explanation of its effective tools. The explanation follows the final tool list, including explicit additions and unavailable tools. It describes the server file scope separately from kernel permissions. The same explanation appears in the request used for context preview and execution, before optional notebook text is budgeted.

Selecting Core does not erase earlier explicit write declarations. None turns off automatic tools but retains enabled explicit declarations. An unfamiliar custom function is not assumed to be read-only. User response instructions and the Learning style remain separate from tool permissions.

## Choose the server file scope

**Files: Notebook folder** is the default. Server file paths are relative to the originating notebook's directory. **Files: Server root** widens them to the Jupyter server's authorized root for that notebook. The scope is fixed for each AI run; renaming the notebook or changing its session or kernel makes the old scope invalid.

These tools use the Jupyter server's local ContentsManager, not the kernel's working directory:

| Tool | Arguments | Result or condition |
| --- | --- | --- |
| `server_folder_info` | None | Report the notebook directory and sibling assets/data folder status without creating them. |
| `server_ensure_directory` | `path` | Create a scoped directory, or report that it already exists; Agent only by default. |
| `server_list_files` | `path` (optional) | List bounded visible entries below the selected scope. |
| `server_search_files` | `query`, `path` (optional) | Search bounded visible text below the selected scope. |
| `server_read_file` | `path` | Read bounded UTF-8 text, with the full-file SHA-256 and truncation reported. |
| `server_create_file` | `path`, `content` | Create a new file; an existing path is a conflict. |
| `server_replace_file` | `path`, `content`, `expected_sha256` | Replace only if the existing content still has that SHA-256. |

File tools exclude hidden and credential paths, reject binary and large files, and honor the Jupyter server's contents permissions. Reads return at most 16 KB of text from files of at most 1 MB. A list or search returns at most 100 entries. Search scans at most 500 entries or 2 MB within two seconds.

Server file tools may read a saved `.ipynb` file but cannot create or replace one. Use the live cell tools to change the open notebook. Custom or remote ContentsManagers and custom authorizers make server file tools unavailable when the same scope and permission checks cannot be enforced.

Configured ContentsManager save hooks make server file writes unavailable, including folder creation. Their atomic writes cannot preserve those hooks. The read tools remain available.

These initial server file tools require descriptor-safe local filesystem operations on POSIX systems. On other platforms, Core can still offer live-cell reads, and Agent can offer its other supported tools. The preview lists unavailable file tools with a reason.

The existing `search_files`, `view_file`, `create_file`, and other kernel file tools keep their own path rules. Their relative paths start at the kernel's current working directory. A server file and a kernel file with the same relative name need not be the same file. Check that both machines see the same file before running a command against a file the server tool changed.

## Use assets and data beside the notebook

The source update adds shared `assets/` and `data/` conventions beside the notebook. Core can inspect their location and status; Agent can create directories explicitly. New automatic media saves use `assets/`. Existing `media/` files and links are preserved. These additions are not in published 0.1.20; use the [source setup](development.md#set-up-from-source) until the next release.

See [Notebook folders](notebook-folders.md) for paths, permissions, runnable questions and the distinction between server files and kernel files.

## Add explicit tools

An ``&`name` `` reference in the current question or an earlier ordinary Markdown or AI question declares a kernel function. Import or define that function in the bound kernel first. The **Tools** checkbox on each eligible cell controls its declarations independently of the cell's **Context** text selection. Declarations are discovered before optional notebook text is trimmed, even in **Current question only** mode. Earlier `$` references do not read values; only those in the current question do.

Explicit declarations also work under **None**, including action tools. If an explicit name matches an automatic name, the explicit function wins. Aliases follow the actual callable they name. Use [`insert_tools()` or `insert_tool_catalog()`](tools.md#choose-and-declare-tools) to make an editable declaration note, or type the references yourself. The [starter tools tutorial](https://rahuldave.com/nbinlineai/notebooks/starter-tools-tutorial.html) remains a worked lesson for this advanced route.

At most **128 distinct tool schemas** can be offered after automatic and explicit names are combined and duplicates removed. The current question can separately reference up to **20 distinct live variables**. Both tools and values still count toward the **64,000-character host request estimate**, so a large schema or value can reach that budget before either count limit. A model or transport can impose a lower limit. Check context shows what was selected; an over-limit request fails instead of silently dropping an explicit tool.

## Hand a turn to a native notebook cell

The three notebook execution handoffs are opt-in tools, separate from the Agent profile. Import and explicitly declare a handoff function with `&`, or insert the `handoffs` catalog group. They finish the current AI turn and queue a visible successor in the same notebook:

| Tool | Sequence |
| --- | --- |
| `add_code_cell_and_execute` | Add a code cell or identify an existing one, then execute that cell in the bound live kernel. This does not add an AI follow-up. |
| `prompt_and_run` | Add a follow-up AI question that must choose one code cell through a handoff. If it does not choose one, the sequence stops visibly. |
| `run_and_prompt` | Run new code or an identified existing code cell, then add and run a follow-up AI question with its actual bounded result. |

These tools use native notebook execution and the per-notebook queue. They respect stable cell IDs, the original document and session, **Keep answer**, and the eight-step handoff chain limit. Completed effects are not replayed when a request is re-budgeted, and cancellation cannot undo an action already completed. A direct Python call returns a receipt promptly; it does not wait inside its own kernel execution. `run_python` is different: it starts a fresh subprocess without live notebook variables.

Import the functions from `nbinlineai.tools` before declaring them. `insert_tool_catalog(group="handoffs")` inserts the references but does not import those functions. `add_code_cell_and_execute(content="", cell_id="", after_cell_id="")` takes either new `content` or an existing `cell_id`. `prompt_and_run(prompt, after_cell_id="")` inserts a follow-up question. `run_and_prompt(prompt, content="", cell_id="", after_cell_id="")` runs new content or an existing code cell before that question.

`after_cell_id` positions a new cell; it does not move an existing cell. Direct calls return a mutable `ExecutionHandoffReceipt` whose `requested`, `scheduled`, or error state can be inspected later. The successor runs after the calling cell completes.

`insert_code` remains an unexecuted draft for you to review. Use `run_and_prompt` when you want visible native execution followed by a separate AI question that receives its actual bounded result. See the [notebook handoff example](https://rahuldave.com/nbinlineai/notebooks/notebook-execution-handoffs.html) and [editing and running](manual/editing-and-running.md).

## Compare a Python call with an AI question

The handoff lesson shows both routes with the same live data. Run this setup in a Python cell:

```python
from nbinlineai.tools import run_and_prompt

scores = [2, 4, 6]
```

For the direct route, run a separate Python cell:

```python
receipt = run_and_prompt(
    content="print(sum(scores))",
    prompt="Explain the actual output from the completed code step.",
)
```

The caller finishes before the new code cell runs. That cell prints `12`; a separate AI question then receives its actual result. Inspect the receipt in a later cell and read the inserted output. A `scheduled` receipt alone does not establish success.

For the AI route, offer the imported function in an AI question:

```text
Use &`run_and_prompt` with content="print(sum(scores))" and
prompt="Explain the actual output from the completed code step."
```

The model chooses and submits the tool call. The same notebook queue performs the native code execution and follow-up. Try each route once in its own disposable copy to compare the results without duplicating the work.

The automatic `server_*` schemas have no Python import route. Compare their AI questions with ordinary JupyterLab file-browser actions instead. Existing kernel file tools such as `view_file` remain callable from Python, with the different path rules described above.

## Try the examples

Each walkthrough explains its setup, direct or manual route, AI route, observed results, and ways to adapt it. The [website example guide](examples.md#automatic-tools-and-native-handoffs) gives a reading order and links to the relevant cells.

- [Automatic tools](https://rahuldave.com/nbinlineai/notebooks/automatic-tools.html): read with Core, then opt into Agent for edits and commands. [Editable source](https://github.com/rahuldave/nbinlineai/blob/main/examples/automatic-tools.ipynb).
- [Tool groups and aliases](https://rahuldave.com/nbinlineai/notebooks/tool-groups.html) uses None and explicit imports, groups, and custom names. [Editable source](https://github.com/rahuldave/nbinlineai/blob/main/examples/tool-groups.ipynb).
- [Notebook execution handoffs](https://rahuldave.com/nbinlineai/notebooks/notebook-execution-handoffs.html): try each queued native sequence. [Editable source](https://github.com/rahuldave/nbinlineai/blob/main/examples/notebook-execution-handoffs.ipynb).

[Tool catalog](tools.md) | [Tool API](tool-api.md) | [FAQ](faq.md) | [Architecture](architecture.md)
