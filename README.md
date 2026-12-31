# nbinlineai

Ask AI questions inside a JupyterLab notebook. Each question and answer is an editable Markdown cell that stays with the notebook. The default Core tools can read live cells and scoped server files without setup. You can also refer to live Python values, offer selected functions, and choose when an image is attached to one question.

![Notebook AI defaults, a question, and its saved answer](https://raw.githubusercontent.com/rahuldave/nbinlineai/main/docs/images/overview.png)

Version **0.1.21** adds runtime model choices, tool instructions that reflect each question's available tools, and shared notebook folders for assets and data. The Core, Agent, and None choices and three native notebook handoffs remain available from 0.1.20. The [worked examples](https://rahuldave.com/nbinlineai/examples.html) explain setup, AI questions, and observed results.

## Start in JupyterLab

1. Install **nbinlineai 0.1.21** in the environment that runs JupyterLab. In Extension Manager, search for nbinlineai and install it; then restart the whole Jupyter server. In a uv project, use `uv add jupyterlab "nbinlineai==0.1.21"` and launch with `uv run jupyter lab`.
2. Open a Python notebook and choose **Configure AI**. Sign in with ChatGPT or save an OpenAI or Anthropic API key. Set the notebook's connection and model in **AI defaults**.
3. Select a cell, click **+ AI Prompt**, ask a question, and press **Shift+Enter** or **Run AI**. The answer appears in its own Markdown cell below the question.

The [setup chapter](https://rahuldave.com/nbinlineai/manual/setup.html) covers connections, model choices, and hosted JupyterLab installs. ChatGPT uses your account allowance; API providers bill their own requests. The extension does not silently switch to a paid API connection.

## Ask about live notebook work

Run a Python cell:

```python
score = 7

def add_bonus(value: int) -> int:
    """Add a bonus to the live score."""
    return score + value
```

Then put this in an AI question:

```text
What is $`score`? Call &`add_bonus` with value 3 and explain the result briefly.
```

`$` reads a live value from the notebook's current Python kernel. `&` offers a function for the model to call; ask for the call explicitly when it matters. You can put tool declarations in an ordinary Markdown note above several questions. The [automatic tools guide](https://rahuldave.com/nbinlineai/agent-tools.html) explains Core, Agent, None, Media, file scope, and explicit declarations.

Questions use the notebook's **Context** choice and can include code and its displayed text outputs (including `print()` and stderr), notes, and completed AI exchanges. **Details → Check context** previews the current selection without contacting a provider. A saved answer can be edited like any other Markdown; turn off **Keep answer** before rerunning its question. JupyterLab's **Run All Cells** includes AI questions in order, while kept completed answers avoid repeating their tool actions. [Read the manual](https://rahuldave.com/nbinlineai/user-guide.html) for context, editing, and Run All.

Use **Configure AI → Defaults → Common response instructions** to set guidance shared by every response style. The default requests dollar-delimited inline and display math; edit it, clear it, or reset it to suit your notebooks. [Response instructions](https://rahuldave.com/nbinlineai/manual/models-and-styles.html#common-instructions-for-every-style) explains the controls.

## Explore the tool catalog and examples

The notebook's **Tools** choice starts at **Core**. Choose **Agent** to allow live notebook edits, checked server file writes, and bounded commands with the kernel user's OS permissions. Choose **None** for explicit `&` declarations only. **Media** is a separate opt-in. **Details → Check context** shows the tools actually offered and why a tool is unavailable. [Automatic tools](https://rahuldave.com/nbinlineai/agent-tools.html) describes the grants and file scope.

Since **0.1.19**, the model receives parameter descriptions from tool source comments when those comments are available. Start with the [worked tools tutorial](https://rahuldave.com/nbinlineai/notebooks/starter-tools-tutorial.html), then use the [Tool API reference](https://rahuldave.com/nbinlineai/tool-api.html) to check parameters and results.

The [Tool catalog](https://rahuldave.com/nbinlineai/tools.html) lists each function and links to a normal Python or JupyterLab demonstration and a concise AI-tool question. The [notebook examples](https://rahuldave.com/nbinlineai/examples.html) include Core/Agent, explicit groups, and three native execution handoffs. Open a copy before editing it. `insert_code` still leaves a code draft unexecuted; handoff tools execute a named cell only when you explicitly offer them.

Run `from nbinlineai.tools import *`, then `catalog_receipt = insert_tool_catalog(group="code")` in a Python cell to insert an editable Markdown declaration below it. Choose a group, delete unwanted references, inspect the receipt in a later cell, and save the notebook. With no argument, the helper uses the starter group.

Browser-media tools can inspect selected outputs, capture from a source you approve, play or transform media, and attach an image to one question with explicit confirmation. A direct Python call promptly returns a **mutable receipt** whose status and result can change after the call returns. Read the same receipt in a later Python cell after permission, recording, or transfer finishes.

An AI tool reply is an initial snapshot, so ask `operation_status` later before using a result ID. A capture or preview does not silently send its pixels to the model. [Browser media operations](https://rahuldave.com/nbinlineai/browser-media-foundation.html) explains receipts and cleanup.

## Where your work lives

Questions, answers, and notebook overrides are saved in the `.ipynb` file. API keys are saved outside notebooks in the Jupyter server user's configuration; ChatGPT sign-in is managed by its account runtime. Core can send selected scoped file text to the chosen model. Agent commands run with the kernel user's OS permissions, beyond the server file scope. A confirmed image attachment belongs to one question, and confirmation alone does not run it. [Saved notebooks and privacy](https://rahuldave.com/nbinlineai/manual/saving-and-privacy.html) has the details.

[Documentation](https://rahuldave.com/nbinlineai/) | [FAQ](https://rahuldave.com/nbinlineai/faq.html) | [Development](https://rahuldave.com/nbinlineai/development.html) | [Report an issue](https://github.com/rahuldave/nbinlineai/issues)

Version 0.1.21 uses the signed-in ChatGPT runtime's supported model catalog for choices and recommended defaults. The catalog can be cached, and a listed model is not a guarantee of account access. The connection keeps the same sign-in flow. See the [explained folder walkthrough](examples/notebook-folders.ipynb) and [notebook folder guide](docs/notebook-folders.md) for the new `assets/` and `data/` tools.

Licensed under GPL-3.0-only.
