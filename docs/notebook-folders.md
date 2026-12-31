---
title: Notebook folders
---

# Notebook folders

**Source update:** These folder tools and the `assets/` default are included in this source branch. They are not in the published 0.1.20 package. Use the [source development setup](development.md#set-up-from-source) to try them before the next release.

Keep reusable files beside the notebook that uses them:

```text
lesson/
  analysis.ipynb
  assets/
  data/
```

Use `assets/` for images, recordings and other media. Use `data/` for inputs and results such as CSV or JSON files. Notebooks in the same directory share these folders. The names are conventions, not separate access permissions. Opening a notebook or checking context does not create either directory.

## Inspect the location with Core

Choose **Tools: Core** and **Files: Notebook folder** in the notebook header. Ask:

```text
Use server_folder_info to report the notebook directory and whether
assets/ and data/ exist. Explain the result without creating anything.
```

`server_folder_info` returns the notebook directory relative to the Jupyter server root. Each folder has a path relative to the selected file scope and an `exists`, `missing` or `unavailable` status. A file or symlink at the expected directory makes it unavailable. It does not expose an absolute host path or change the filesystem.

Use `server_list_files` to inspect a directory's entries. For example, ask it to list `data/` only after the folder report says that directory exists. Reading the report does not load data into the Python kernel.

The server tools require a supported local ContentsManager and permission checks. **Details → Check context** explains when a tool is unavailable. A custom or remote storage backend can make these tools unavailable even when the notebook itself works.

## Create folders with Agent

Switch to **Tools: Agent** before asking:

```text
Use server_ensure_directory to create assets/ and data/ if needed.
Report which directories were created and which already existed.
```

The operation is idempotent. A second call returns `exists` for an existing directory. It creates missing parent directories within the selected scope. It rejects symlinks, blocked paths and a regular file with the requested directory name. Existing write restrictions and notebook-session checks still apply.

Check the new directories in JupyterLab's file browser. For a manual comparison, create them in a second disposable folder. The automatic server tools have no Python import route. A Python `Path("data").mkdir()` call uses the kernel's working directory, which might be on a different machine.

## Write and inspect a small data file

In a disposable copy, keep Agent selected and ask:

```text
Ensure data/ exists. Create data/folder-lesson.csv containing exactly:
value
2
4
6
Then read it back with server_read_file and report its SHA-256.
Stop if that file already exists.
```

`server_create_file` creates a new bounded UTF-8 text file. It never overwrites an existing file. `server_read_file` returns the observed contents and hash. A model's suggested CSV or an unverified success statement is not evidence of a save; inspect the returned result and the file browser.

Switch back to Core to read the file again without offering automatic writes. An explicit write-tool declaration can still widen Core, so review the final tool list in Details.

To analyze that file in Python, first verify how the server folder maps to the bound kernel's filesystem. Compare the file's bytes or hash. Do not assume that `Path("data/folder-lesson.csv")` names the server file. Agent subprocess commands have the kernel user's OS permissions; the server file scope does not sandbox them.

## Save media in assets

Media-producing tools with `save_to="auto"` save a new file in `assets/` beside the originating notebook. They create the required directory during the authorized save. A receipt reports the server-root-relative `path` and a `notebook_relative_path` suitable for a notebook link:

```markdown
![Observed plot](assets/actual-returned-name.png)
```

Use the returned filename. The receipt must reach a completed state before you treat the file as saved. `save_to=None` retains bounded temporary media in memory. An explicit `save_to` destination remains relative to the Jupyter server root, even when the notebook file scope is narrower.

The optional **Media** checkbox offers camera and microphone recording under Core or Agent. Those recording tools can save files by default; Core with Media is therefore more than read-only inspection. Browser permissions and visible recording controls still apply. Exporting an existing plot uses an explicitly declared output tool instead; see [output examples](browser-media-outputs.md).

Existing `media/` files and saved links stay where they are. There is no automatic migration. Saving or previewing an image does not submit its pixels to a model; [image attachment](browser-media-attachment.md) remains a separate confirmed action.

## Keep each run bound to its notebook

The server resolves folder paths from the authenticated notebook session. A run retains its original scope. Renaming or moving the notebook invalidates that run's server file binding; start a new question afterward to resolve the new location. A missing notebook location does not fall back to the kernel's current directory.

Try the [explained folder walkthrough](https://rahuldave.com/nbinlineai/notebooks/notebook-folders.html) or download its [editable notebook](https://github.com/rahuldave/nbinlineai/blob/main/examples/notebook-folders.ipynb).

[Automatic tools](agent-tools.md) | [Examples](examples.md) | [Setup](manual/setup.md)
