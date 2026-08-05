import ast
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class GraphNode:
    kind: str
    name: str
    path: str
    lineno: int
    text: str
    qualname: str = ""
    node_id: str = ""


@dataclass
class GraphEdge:
    src: str
    dst: str
    kind: str


@dataclass
class ParsedGraph:
    nodes: list[GraphNode] = field(default_factory=list)
    edges: list[GraphEdge] = field(default_factory=list)


def _node_id(path, qualname, kind, lineno):
    return f"{path}:{qualname}:{kind}:{lineno}"


class _Visitor(ast.NodeVisitor):
    def __init__(self, path, source):
        self.path = path
        self.source = source.splitlines()
        self.nodes: list[GraphNode] = []
        self.edges: list[GraphEdge] = []
        self._scope: list[str] = []
        self._parent_stack: list[str] = []
        self._current_fn: str | None = None
        self._pending_calls: list[tuple[str, str]] = []

    def _snippet(self, node):
        if hasattr(node, "lineno") and hasattr(node, "end_lineno"):
            start = max(node.lineno - 1, 0)
            end = min(node.end_lineno, len(self.source))
            return "\n".join(self.source[start:end]).strip()
        return ""

    def _qual(self, name):
        if self._scope:
            return ".".join(self._scope + [name])
        return name

    def _lineno(self, node):
        return getattr(node, "lineno", 1)

    def _add_node(self, kind, name, node):
        qual = self._qual(name) if kind != "module" else name
        lineno = self._lineno(node)
        nid = _node_id(self.path, qual, kind, lineno)
        text = self._snippet(node) if kind != "module" else f"module {name}"
        gn = GraphNode(
            kind=kind,
            name=name,
            path=self.path,
            lineno=lineno,
            text=text,
            qualname=qual,
            node_id=nid,
        )
        self.nodes.append(gn)
        return nid

    def _add_edge(self, src, dst, kind):
        if src and dst and src != dst:
            self.edges.append(GraphEdge(src=src, dst=dst, kind=kind))

    def visit_Module(self, node):
        mod_name = Path(self.path).stem
        mid = self._add_node("module", mod_name, node)
        self._parent_stack.append(mid)
        self.generic_visit(node)
        self._resolve_pending_calls()
        self._parent_stack.pop()

    def _resolve_pending_calls(self):
        for src, callee in self._pending_calls:
            target = self._resolve_call(callee)
            if target:
                self._add_edge(src, target, "calls")
        self._pending_calls.clear()

    def visit_ClassDef(self, node):
        parent = self._parent_stack[-1]
        cid = self._add_node("class", node.name, node)
        self._add_edge(parent, cid, "contains")
        self._scope.append(node.name)
        self._parent_stack.append(cid)
        self.generic_visit(node)
        self._parent_stack.pop()
        self._scope.pop()

    def visit_FunctionDef(self, node):
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node):
        self._visit_function(node)

    def _visit_function(self, node):
        parent = self._parent_stack[-1]
        fid = self._add_node("function", node.name, node)
        self._add_edge(parent, fid, "contains")
        prev = self._current_fn
        self._current_fn = fid
        self._scope.append(node.name)
        self._parent_stack.append(fid)
        self.generic_visit(node)
        self._parent_stack.pop()
        self._scope.pop()
        self._current_fn = prev

    def visit_Import(self, node):
        parent = self._parent_stack[-1]
        for alias in node.names:
            name = alias.asname or alias.name.split(".")[0]
            iid = self._add_node("import", name, node)
            self._add_edge(parent, iid, "imports")

    def visit_ImportFrom(self, node):
        parent = self._parent_stack[-1]
        mod = node.module or ""
        for alias in node.names:
            name = alias.asname or alias.name
            iid = self._add_node("import", f"{mod}.{name}", node)
            self._add_edge(parent, iid, "imports")

    def visit_Call(self, node):
        callee = _call_name(node.func)
        if callee and self._current_fn:
            self._pending_calls.append((self._current_fn, callee))
        self.generic_visit(node)

    def _resolve_call(self, name):
        simple = name.split(".")[-1]
        local = [
            n.node_id
            for n in self.nodes
            if n.kind == "function" and n.name == simple and n.path == self.path
        ]
        if local:
            return local[-1]
        global_ = [
            n.node_id
            for n in self.nodes
            if n.kind == "function" and n.name == simple
        ]
        return global_[-1] if global_ else None


def _call_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parts = []
        cur = node
        while isinstance(cur, ast.Attribute):
            parts.append(cur.attr)
            cur = cur.value
        if isinstance(cur, ast.Name):
            parts.append(cur.id)
        return ".".join(reversed(parts))
    return None


def parse_file(path):
    text = Path(path).read_text(encoding="utf-8")
    tree = ast.parse(text, filename=str(path))
    rel = str(path).replace("\\", "/")
    visitor = _Visitor(rel, text)
    visitor.visit(tree)
    return ParsedGraph(nodes=visitor.nodes, edges=visitor.edges)


def parse_tree(root):
    root = Path(root)
    graph = ParsedGraph()
    for path in sorted(root.rglob("*.py")):
        if any(part.startswith(".") for part in path.parts):
            continue
        parsed = parse_file(path)
        graph.nodes.extend(parsed.nodes)
        graph.edges.extend(parsed.edges)
    return graph
