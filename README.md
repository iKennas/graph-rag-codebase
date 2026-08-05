# graph-rag-codebase

Parse a Python tree into an AST graph, embed every node, and ask questions
like "what calls this function?" in plain English. The graph lives in SQLite
(or `:memory:` for tests). Embeddings are a deterministic bag-of-words hash —
no API key required. An optional LLM stub can polish answers when you're
online.

I built this after grepping a repo for the fifth time trying to trace who
calls a helper buried three modules deep.

## Install

```bash
pip install -e .
```

## Use

```bash
# index a codebase
grag index ./src

# graph lookups via natural language
grag ask "what calls process_data?"
grag ask "where is UserService defined?"
grag ask "what does run_pipeline call?"

# optional rewrite (offline stub without a key)
grag ask "what calls save?" --polish
```

The index is written to `.grag/graph.db` next to your cwd.

## How it works

1. Walk every `.py` file and extract modules, classes, functions, imports.
2. Record `calls`, `contains`, and `imports` edges.
3. Embed node text into 256-d vectors (same trick as my doc QA toy).
4. Route questions with simple patterns, fall back to cosine search.

Point `GRAG_BASE_URL` / `GRAG_API_KEY` at an OpenAI-compatible endpoint if
you want `--polish` to actually rewrite instead of echoing facts.

## Tests

```bash
pytest -q
```

## License

MIT
