import re

from .store import GraphStore


_PATTERNS = [
    (re.compile(r"what calls (\w+)", re.I), "callers"),
    (re.compile(r"who calls (\w+)", re.I), "callers"),
    (re.compile(r"what does (\w+) call", re.I), "callees"),
    (re.compile(r"where is (\w+) defined", re.I), "define"),
    (re.compile(r"find (\w+)", re.I), "define"),
]


def _format_node(n):
    return f"{n['qualname']} ({n['path']}:{n['lineno']})"


def answer(store: GraphStore, question: str, llm=None):
    """Route a natural-language question to graph lookups."""
    q = question.strip()
    for pat, mode in _PATTERNS:
        m = pat.search(q)
        if not m:
            continue
        name = m.group(1)
        if mode == "callers":
            rows = store.callers_of(name)
            if not rows:
                return f"No callers found for `{name}`."
            lines = [_format_node(r) for r in rows]
            body = "\n".join(f"- {line}" for line in lines)
            return llm.polish(q, body) if llm else f"Callers of `{name}`:\n{body}"
        if mode == "callees":
            rows = store.callees_of(name)
            if not rows:
                return f"`{name}` does not call anything tracked."
            lines = [_format_node(r) for r in rows]
            body = "\n".join(f"- {line}" for line in lines)
            return llm.polish(q, body) if llm else f"`{name}` calls:\n{body}"
        if mode == "define":
            rows = store.find_by_name(name)
            if not rows:
                hits = store.search(q, k=3)
                if hits:
                    lines = [_format_node(r) for r in hits]
                    body = "\n".join(f"- {line}" for line in lines)
                    return (
                        llm.polish(q, body)
                        if llm
                        else f"No exact match for `{name}`. Closest:\n{body}"
                    )
                return f"Nothing found for `{name}`."
            lines = [_format_node(r) for r in rows]
            body = "\n".join(f"- {line}" for line in lines)
            return llm.polish(q, body) if llm else f"Definitions of `{name}`:\n{body}"

    hits = store.search(q, k=5)
    if not hits:
        return "No matching nodes in the graph."
    lines = [f"{_format_node(r)} (score {r['score']})" for r in hits]
    body = "\n".join(f"- {line}" for line in lines)
    return llm.polish(q, body) if llm else f"Top matches:\n{body}"
