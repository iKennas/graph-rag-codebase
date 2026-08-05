import json
import sqlite3
from pathlib import Path

from .embed import cosine, embed


SCHEMA = """
CREATE TABLE IF NOT EXISTS nodes (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    qualname TEXT NOT NULL,
    path TEXT NOT NULL,
    lineno INTEGER NOT NULL,
    text TEXT NOT NULL,
    vec TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS edges (
    src TEXT NOT NULL,
    dst TEXT NOT NULL,
    kind TEXT NOT NULL,
    FOREIGN KEY (src) REFERENCES nodes(id),
    FOREIGN KEY (dst) REFERENCES nodes(id)
);
CREATE INDEX IF NOT EXISTS idx_nodes_name ON nodes(name);
CREATE INDEX IF NOT EXISTS idx_edges_src ON edges(src);
CREATE INDEX IF NOT EXISTS idx_edges_dst ON edges(dst);
"""


class GraphStore:
    """SQLite-backed AST graph with optional in-memory mode."""

    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def clear(self):
        self.db.execute("DELETE FROM edges")
        self.db.execute("DELETE FROM nodes")
        self.db.commit()

    def load(self, graph):
        self.clear()
        texts = [
            f"{n.kind} {n.qualname} {n.path} {n.text}" for n in graph.nodes
        ]
        vecs = embed(texts)
        rows = [
            (
                n.node_id,
                n.kind,
                n.name,
                n.qualname,
                n.path,
                n.lineno,
                n.text,
                json.dumps(v),
            )
            for n, v in zip(graph.nodes, vecs)
        ]
        self.db.executemany(
            "INSERT INTO nodes (id, kind, name, qualname, path, lineno, text, vec) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            rows,
        )
        self.db.executemany(
            "INSERT INTO edges (src, dst, kind) VALUES (?, ?, ?)",
            [(e.src, e.dst, e.kind) for e in graph.edges],
        )
        self.db.commit()
        return len(rows)

    def find_by_name(self, name, kind=None):
        q = "SELECT * FROM nodes WHERE name = ?"
        params = [name]
        if kind:
            q += " AND kind = ?"
            params.append(kind)
        return [dict(r) for r in self.db.execute(q, params)]

    def callers_of(self, name):
        targets = self.find_by_name(name, "function")
        if not targets:
            return []
        ids = [t["id"] for t in targets]
        placeholders = ",".join("?" * len(ids))
        q = f"""
            SELECT n.* FROM nodes n
            JOIN edges e ON e.src = n.id
            WHERE e.dst IN ({placeholders}) AND e.kind = 'calls'
        """
        return [dict(r) for r in self.db.execute(q, ids)]

    def callees_of(self, name):
        sources = self.find_by_name(name, "function")
        if not sources:
            return []
        ids = [s["id"] for s in sources]
        placeholders = ",".join("?" * len(ids))
        q = f"""
            SELECT n.* FROM nodes n
            JOIN edges e ON e.dst = n.id
            WHERE e.src IN ({placeholders}) AND e.kind = 'calls'
        """
        return [dict(r) for r in self.db.execute(q, ids)]

    def search(self, query, k=5):
        rows = self.db.execute("SELECT * FROM nodes").fetchall()
        if not rows:
            return []
        qvec = embed([query])[0]
        scored = []
        for row in rows:
            vec = json.loads(row["vec"])
            score = cosine(qvec, vec)
            scored.append({**dict(row), "score": round(score, 4)})
        scored.sort(key=lambda r: r["score"], reverse=True)
        return scored[:k]

    def save(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        disk = sqlite3.connect(path)
        self.db.backup(disk)
        disk.close()

    @classmethod
    def open(cls, path):
        store = cls(path)
        return store
