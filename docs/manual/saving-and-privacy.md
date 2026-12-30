---
title: Saved notebooks and privacy
---

# Saved notebooks and privacy

- [Manual](../user-guide.md)
- [Previous: Live values and tools](variables-and-tools.md)
- [Next: Troubleshooting and limits](troubleshooting.md)

## How cells are stored

The notebook's explicit Tools choice, Media choice, and file scope are saved as `nbinlineai.defaults.autoTools`, `autoMedia`, and `serverScope`. A new or inherited user choice does not write these fields merely because you open or preview the notebook. Cell-level **Tools** checkboxes still save the separate choice to use that cell's explicit declarations. See [automatic tools](../agent-tools.md).

Both kinds of AI cell are **standard Markdown cells inside the `.ipynb` file**:

| Cell | Saved text | nbinlineai metadata |
| --- | --- | --- |
| Prompt | Your editable question in the cell's `source` | `isPromptCell`, optional Keep answer override, and any provider/model/style/effort overrides |
| Answer | The generated Markdown in the cell's `source` | `isOutputCell`, `promptCellId`, and run status |

The fields live under `metadata.nbinlineai`. The answer's `promptCellId` links it to the prompt's notebook cell ID. The link lets a rerun find and update its existing answer. If you delete the answer cell, the next run creates one again.

Notebook-level choices, including Keep AI answers, live under the notebook's `metadata.nbinlineai.defaults`, separately from cell metadata. An absent cell Keep answer choice inherits the notebook default. The preferred connection for notebooks without saved choices and common and custom style instructions live in JupyterLab user settings. API keys live in a private server-side credential file; ChatGPT sign-in is managed by its runtime. None of those credentials or instructions is stored in the notebook.

An AI answer is **not** an entry in a code cell's `outputs` array. Consequently, Jupyter's normal code-output clearing does not remove its Markdown text. Delete the answer cell to remove it; delete the prompt separately if you want to remove the whole exchange.

Someone opening the saved notebook without nbinlineai can still read the Markdown prompts and answers. The extension supplies their AI controls and execution behavior. API keys and ChatGPT credentials are not stored in the notebook. Tool-call arguments and results are used during the request; nbinlineai does not normally save a separate structured tool transcript in notebook metadata. The published worked-example notebooks include an added observed-tool table for teaching and verification.

Browser-media captures are separate from notebook Markdown. A completed Python receipt may hold a Pillow image or media clip in the live kernel; managed bytes on the Jupyter server expire or can be released. `save_media` writes a new file only when you request it. A saved notebook can retain a rendered code-cell display, but that display does not keep a managed media reference alive. Use the media notebook's cleanup steps for temporary sources and files. [Browser media operations](../browser-media-foundation.md) explains the receipt and save paths.

Selected code cells send their displayed text outputs with their source, including stdout, stderr, expression results and error tracebacks. Treat printed sensitive data as context too. Exclude that cell in Custom context or clear its output before asking. The snapshot uses the live notebook, so unsaved output can be included. [Context selection](context-selection.md) explains selection and budget limits.

Core server file tools can read files in the selected notebook folder or server root and return bounded text to the chosen model. Hidden and credential paths are excluded, but a visible file can still contain sensitive text. Agent adds checked server file writes and subprocess commands with the kernel user's OS permissions. The server and kernel can have different filesystems; the file scope does not confine commands. [Automatic tools](../agent-tools.md) describes each grant and its limits.

An image is not sent to the model merely because you opened, captured, previewed, or saved it. `attach_media` asks you to confirm one image for one AI question. Confirmation changes that question's pending attachment; it does not run the question. Review the image and run the question when ready. Removing the attachment or deleting the question changes later submissions, not an answer that already ran. See [Attach an image](../browser-media-attachment.md).

## Where keys are stored

**Configure AI → Connections & models** saves API keys in a private per-user JSON file on the computer running Jupyter Server:

- macOS/Linux: `~/.config/nbinlineai/credentials.json` by default.
- An absolute `XDG_CONFIG_HOME` changes that to `$XDG_CONFIG_HOME/nbinlineai/credentials.json`.
- Windows: the user's AppData configuration location, unless overridden by an absolute `XDG_CONFIG_HOME`.

The storage folder is created automatically. Different project environments running under the same OS user share these saved keys. Removing a saved key affects those environments too. The file is protected by file permissions, not encrypted; notebook code running as the same OS user can read that user's files.

A saved key takes precedence over a server environment key. Removing it can therefore reveal an environment-provided key rather than making that provider unavailable. A `.env` file is optional for development, not required for normal student setup.

ChatGPT sign-in is separate from this key store. The account runtime owns its login and refresh state; nbinlineai does not copy its tokens into notebooks or API-key files. Choosing **Disconnect** detaches this Jupyter server and does not clear sign-in in another app or project.

## How it works underneath

```text
JupyterLab interface
    | prompt + preceding cell snapshot
    v
nbinlineai extension inside Jupyter Server
    |-- FastLLM --> OpenAI or Anthropic API
    |-- owned ChatGPT runtime --> ChatGPT account allowance
    |-- kernel connection --> your separate Python kernel
    |
    +-- streamed text/events --> paired Markdown answer in JupyterLab
```

The TypeScript frontend creates the controls, reads the notebook model, and updates the answer cell. The Python server extension builds the model context and manages requests and notebook-tool rounds. FastLLM adapts API requests; the ChatGPT runtime uses its account connection. The host chooses notebook text, automatic tools, and explicit declarations in each submitted request, then validates and executes returned tool groups.

The runtime may make internal inference or recovery requests within one host round; those are outside the 64,000-character submitted-request estimate. Live variable inspection and ordinary function execution happen in the notebook's existing Python kernel, which is a separate process. Built-in live notebook tools use an authenticated request/reply interface between the server and the original notebook panel; they do not block the Python kernel while waiting for the browser.

The AI networking runs asynchronously in Jupyter Server and streams results back over HTTP. API model requests go through FastLLM; ChatGPT model requests use a private native runtime supplied by the installed Python dependency, with no separate student installation. Neither mode nests a notebook event loop. There is no new notebook cell type or cell magic. AI behavior is attached to Markdown cells through their metadata.

For the request lifecycle, tool schemas, module map, and event-loop details, see [Architecture](../architecture.md).

- [Manual](../user-guide.md)
- [Previous: Live values and tools](variables-and-tools.md)
- [Next: Troubleshooting and limits](troubleshooting.md)
