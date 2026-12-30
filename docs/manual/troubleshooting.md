---
title: Troubleshooting and limits
---

# Troubleshooting and limits

- [Manual](../user-guide.md)
- [Previous: Saved notebooks and privacy](saving-and-privacy.md)

| Symptom | What to do |
| --- | --- |
| **Configure AI** or **+ AI Prompt** is missing | Open a notebook, confirm installation in the server environment, restart the whole server, and refresh the page. |
| Server endpoint unavailable / 404 | Try **Retry** in Configure AI. If you just installed or updated, restart the whole server; browser reload alone may leave the server component unloaded. |
| Provider unavailable / Run disabled | Save that provider's key, or select one already configured. |
| Name is not defined | Run the Python cell defining the referenced variable or function in this notebook's kernel. |
| An automatic tool is unavailable | Open **Details → Check context** for its reason. A packaged kernel tool needs nbinlineai in that kernel environment; server file tools need a supported local ContentsManager and contents authorization. |
| A server file tool cannot find a path | Check **Files: Notebook folder** or **Files: Server root** in the header. These paths are on Jupyter Server, while kernel file tools use the kernel's current working directory. |
| AI misses your notes | Select the intended question, check its Context mode and cell choices, use **Details → Check context** if you want a fresh estimate, and inspect partial/omitted feedback. Rerun with Keep answer off after editing. |
| AI misses code output | In 0.1.18 or later, selecting a code cell includes displayed text results, prints/stdout, stderr and errors. Check the cell selection, output truncation and request budget in **Details → Check context**, then rerun the question with Keep answer off. For plot pixels, confirm an image attachment; output tools can inspect additional data. |
| AI asks questions when you want a direct answer | Choose Compact or Full in the notebook defaults or the cell's Override controls, then run it again. |
| One cell ignores changed notebook defaults | Check its **Override** controls. Choose **Notebook default** in the provider menu to clear its provider, model, and effort choices, or **Use notebook defaults** to clear its provider, model, style, and effort choices. |
| A completed AI prompt will not run again | Turn off Keep answer on that prompt. Protected prompts are skipped by Shift+Enter. |
| Later answers still contain a mistake you corrected above | Rerun the affected prompts with Keep answer off. Editing earlier text does not update existing later answers automatically. |
| A prompt ignores the notebook's Keep AI answers toggle | Reset that cell's explicit Keep answer choice to inherit the notebook default. |
| Run All does not run AI prompts | Restart the Jupyter server after installing or updating the extension, refresh the page, and check Keep answer. Headless notebook execution does not activate the JupyterLab frontend hook. |
| A variable is missing after restarting and running all | A kept AI answer did not repeat its old function calls. Recreate the variable in a code cell or deliberately rerun the AI prompt that created it. |
| A tutor conversation keeps starting over | Put your reply in a new AI Prompt below the tutor's answer. Rerunning the original prompt replaces that exchange. |
| Code will not copy | If the browser blocks clipboard access, select the code text and copy it manually. |
| Old answer disappeared after rerunning | Reruns replace the paired answer. Copy text into an ordinary Markdown cell beforehand to preserve another version. |
| Model unavailable / key rejected / quota reached | Check the selected connection and model. For ChatGPT, reconnect if needed or wait for the displayed reset time; your selection is preserved. For API mode, check the key and that account's access or quota. |
| A media receipt says `running` after its Python cell ended | This is the expected initial acknowledgement. Complete any visible permission or chooser step, then run the later inspection cell again. The original receipt changes as the browser finishes. |
| An AI media answer has no image or source ID yet | The tool reply is an initial snapshot. Ask `operation_status` for its exact operation ID in a later question; wait for a completed result before using dependent IDs. Status lookup itself does not wait. |
| A media save has no file, or reports `unsupported` | Run `capabilities = browser_capabilities()` in one code cell. After its receipt completes, inspect `capabilities.result["file_media_supported"]` in a later cell. An in-memory capture can still work when this server cannot safely save files. A file save also requires an unused server-root-relative destination. |
| A camera, microphone, or display action waits for permission | Use the visible browser control and chooser, on a supported secure origin when required. A passive capabilities check does not request device permission. Stop the source when finished. |

Current size limits are deliberately bounded:

| Item | Limit and behavior |
| --- | --- |
| Request context | A 64,000-character host estimate for each submitted question or notebook-tool round, including tool definitions and message framing. Tools, instructions, the expanded question, and completed tool results take priority; remaining space goes to nearest selected source and complete earlier AI pairs. The ChatGPT runtime may make internal inference or recovery requests within a round; this limit does not account for those internal calls. |
| Notebook snapshot | Up to 10,000 ordered cells as a transport safety limit. All earlier eligible Markdown/AI questions are scanned for declarations before text selection. |
| Source at the context boundary | Source may contribute only its ending above or beginning below, labeled partial. AI history pairs are never split. More distant material is omitted. |
| Current prompt | Up to 16,000 characters before live-value substitution. |
| Offered tools | Up to 128 distinct tool schemas after automatic and explicit selections are combined. Provider or character budgets may be lower. |
| Live references | Up to 20 distinct variables in the current question, separate from tool names. |
| Server file reads | Up to 16,000 UTF-8 bytes from a file of at most 1 MB; hidden and credential paths are excluded. |
| Notebook handoff chain | Up to eight queued native execution handoffs. They must be explicitly declared. |
| Variable representation | Up to 2,000 characters per value. |
| Displayed code output | Up to 12,000 characters per selected code cell, with a truncation marker; source and outputs also share the request budget. |
| Function result | Up to 4,000 characters per tool result. |
| Notebook-tool rounds | Default 5; configurable from 0 to 10 in nbinlineai's JupyterLab settings. One returned group may contain several declared tool calls; internal ChatGPT inference does not count as another notebook-tool round. |

Selected code cells include displayed text outputs with their source, subject to the per-cell output limit and shared context budget. Plot text/data representations are included; image pixels and interactive media need an output tool or an explicitly confirmed image attachment. `insert_code` creates an unexecuted draft. An explicitly offered [execution handoff](../agent-tools.md#hand-a-turn-to-a-native-notebook-cell) can instead run a cell and schedule a follow-up.

- [Manual](../user-guide.md)
- [Previous: Saved notebooks and privacy](saving-and-privacy.md)
