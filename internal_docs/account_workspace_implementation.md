# Account models, capability prompts and notebook folders

## Status and source

The implementation record covers the source change on `codex/nunokomm-account-workspace`, targeting `main`. The user approved the investigation plan on December 31, 2026. The source baseline and approved documentation revision are `14687df700c8d1bf433600c6c87d742999d87765` on main. PyPI remains at 0.1.20; these changes are not released.

The primary checkout stays on main. Root owns `/Users/rahul/Projects/nbinlineai-account-workspace`. Bounded model, prompt and folder work used separate physical worktrees and gpt-6-sol workers. Gest records their ownership and independent review evidence. Plain Git is used throughout.

## Model discovery contract

The pinned official Codex runtime remains the authentication and inference adapter. Its signed-in `model/list` results are intersected with bundled model metadata needed for the isolated round catalog. The fixed six-name application allowlist is removed. Models must support text input; hidden, invalid and unsupported records remain excluded.

The runtime's recommended model and reasoning default guide new choices. An empty subscription model after switching an initialized notebook resolves to the current runtime default. Explicit saved choices remain pinned, including an unavailable choice. Model denial produces an actionable error without a paid API fallback.

The native runtime catalog can be cached. Catalog membership and account usage allowance do not prove access to a particular model. OpenAI's newer account-specific discovery route needs its own authorized ChatGPT OAuth flow. It is not a drop-in use of existing Codex credentials. This change does not migrate authentication or claim the full ChatGPT website model menu.

Official contracts checked during the investigation:

- [Codex App Server](https://learn.chatgpt.com/docs/app-server).
- [Account model discovery and inference](https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference).
- [App Server with the newer authorization flow](https://developers.openai.com/siwc/token-sharing-open-source/codex-app-server).

## Effective capability instructions

`capability_prompt.py` describes the final descriptor set after explicit replacements and automatic-tool omissions. Read-only notebook and server operations, writes, subprocesses, recordings and unclassified custom functions receive distinct descriptions. Core or None alone cannot establish that every explicit function is read-only.

Media recordings default to saving and require browser permission. Server scope is described separately from kernel cwd and OS permissions. The summary is fixed system material, shared by preview and both transports, and budgeted before optional notebook context. It does not change validation or replace Learning style restrictions.

## Folder and media contract

Core offers `server_folder_info` without arguments. It reports a server-root-relative notebook directory and selected-scope-relative paths for `assets` and `data`. Status is `exists`, `missing` or `unavailable`. No directory is created, no absolute host path is exposed, and notebook metadata is untouched.

Agent offers `server_ensure_directory(path)`. It safely creates missing parents inside the selected server scope and returns `created` or `exists`. It retains descriptor-safe traversal, blocked paths, authorizer restrictions, save-hook restrictions and stale notebook-binding checks.

Notebooks in one directory share the sibling folders. The names are conventions rather than extra sandboxes. Server tools do not imply a filesystem mapping to the bound kernel.

New `save_to="auto"` media destinations use sibling `assets/`. Existing `media/` files are not moved. Explicit destinations remain server-root-relative. Save receipts add `notebook_relative_path` alongside the existing path so notebook links use the correct base. A completed receipt establishes the save; initial receipts do not.

## Examples and verification

The new `notebook-folders.ipynb` explains Core discovery, Agent directory creation, a repeated request, CSV creation and Core verification. Its ordinary Python cell analyzes literal CSV text without assuming shared server/kernel paths. Later notes link media examples and explain subscription choices. Expected-result prose is distinct from saved model answers.

The five questions ran in an isolated Jupyter Server session with a real bound kernel. A deterministic model fixture chose the tool calls. Core left missing directories untouched. Agent created the folders, returned existing statuses on repetition, and saved the exact CSV. The final Core read matched its hash. Saved answers and tool evidence come from those runs.

The browser test is written to repeat the five questions and inspect their real file effects. Browser UI validation remains pending because Chromium failed to launch with a Mach-port bootstrap error before reaching the app. The API run does not establish browser acceptance.

Focused worker and integrated unit tests, frontend compilation, API documentation coverage and internal Markdown links passed. Gest and the delivery packet record full check counts, independent review and remaining limits. No live account or inference test is part of this change. Network-dependent checks must be reported separately when DNS is unavailable; a skipped or blocked check is not a green result.

## Delivery limits

The initial remote fetch failed because SSH could not resolve local uid 501. HTTPS access also failed DNS resolution, and `gh auth status` reported invalid authentication. The recorded local main baseline was retained. Push, PR creation and remote CI need working connectivity and GitHub authentication.

No JupyterLab on port 8888 or Rex terminals are used. Isolated browser validation owns port 8897. A later release needs its own version, artifacts, publication and verification under the release contract.
