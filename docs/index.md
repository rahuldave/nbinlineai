---
title: nbinlineai
---

# AI questions inside your notebook

**nbinlineai** adds editable AI questions and paired answers to JupyterLab notebooks. Ask about nearby code, refer to a live Python value, or use the default Core tools to read live cells and scoped server files. You can offer more functions explicitly. The conversation stays as readable Markdown when you save the notebook.

## Start here

1. Install **nbinlineai** in the environment running JupyterLab and restart the whole server. In a uv project, run `uv add jupyterlab nbinlineai`, then `uv run jupyter lab`.
2. Open a Python notebook. Use **Configure AI** to sign in with ChatGPT or save an OpenAI or Anthropic API key; choose the notebook's model in **AI defaults**.
3. Click **+ AI Prompt**, write a question, and press **Shift+Enter**. The answer appears in a separate Markdown cell.

![Notebook defaults, an AI question, and its saved answer](images/overview.png)

The [setup chapter](manual/setup.md) walks through installation and connections. The [user guide](user-guide.md) explains prompts, context, tools, editing, Run All, and saved notebook data.

## Learn by doing

Since **0.1.19**, nbinlineai includes parameter descriptions for model tools and a [worked starter tutorial](https://rahuldave.com/nbinlineai/notebooks/starter-tools-tutorial.html). The [Tool API reference](tool-api.md) gives types, parameter descriptions, result descriptions and function docstrings from the Python source.

The [notebook gallery](examples.md) has walkthroughs and complete tool-catalog notebooks. Each tool in the [Tool catalog](tools.md) links to a concrete normal Python or JupyterLab action and an AI question. The examples use disposable inputs; copy a notebook before editing it.

The [automatic tools guide](agent-tools.md) explains Core, Agent, None, optional Media, server file scope, and native notebook execution handoffs. **Agent** grants live edits and bounded subprocess commands as well as scoped file writes. The new [automatic tools](https://rahuldave.com/nbinlineai/notebooks/automatic-tools.html), [tool groups](https://rahuldave.com/nbinlineai/notebooks/tool-groups.html), and [notebook handoffs](https://rahuldave.com/nbinlineai/notebooks/notebook-execution-handoffs.html) notebooks include worked deterministic-provider answers and real tool effects.

Version **0.1.21** adds runtime model choices, effective tool instructions and notebook folder tools to the automatic tools and handoffs introduced in 0.1.20. Upgrade the package in the environment that starts JupyterLab, then restart the whole Jupyter server and refresh its page. Restart notebook kernels before importing updated tools.

A tool declaration gives the model access to a selected function, but it does not make the function run by itself. A direct browser-media call from Python returns a mutable receipt before browser work finishes. Its status and result can change after the call returns.

An AI call returns an initial snapshot. Inspect the receipt later, or ask `operation_status` in a later AI turn, before using a source ID, media result, or saved path. [Browser media operations](browser-media-foundation.md) shows the pattern.

## Find a topic

| Guide | What it covers |
| --- | --- |
| [User guide](user-guide.md) | A reading path through the eight manual chapters. |
| [Automatic tools and handoffs](agent-tools.md) | Notebook tool choices, file scope, explicit functions, limits, and queued execution. |
| [Tool catalog](tools.md) | Function signatures, bounds, and exact notebook demonstrations. |
| [Tool API reference](tool-api.md) | Types, parameter descriptions, result descriptions and function docstrings. |
| [Notebook examples](examples.md) | Walkthroughs, complete catalog notebooks, and how to use their results. |
| [FAQ](faq.md) | Common questions about context, Keep answer, tools, and execution. |
| [Architecture](architecture.md) | The browser, Jupyter server, notebook kernel, and model request boundary. |
| [Prior art](prior-art.md) | The ideas behind this notebook workflow. |
| [Development](development.md) | Contributor setup and verification commands. |

Questions and answers remain in the notebook. API keys stay in the server user's configuration, and a confirmed image attaches only to the question you choose. [Saved notebooks and privacy](manual/saving-and-privacy.md) explains these boundaries.
