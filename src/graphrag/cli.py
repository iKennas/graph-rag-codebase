import argparse
import sys
from pathlib import Path

from .llm import LLM
from .parser import parse_tree
from .query import answer
from .store import GraphStore


def _index(args):
    graph = parse_tree(args.path)
    store = GraphStore()
    count = store.load(graph)
    db_path = Path(args.db or ".grag/graph.db")
    store.save(db_path)
    print(f"indexed {count} nodes -> {db_path}")
    return 0


def _ask(args):
    db_path = args.db or ".grag/graph.db"
    if not Path(db_path).exists():
        print(f"no index at {db_path}; run `grag index` first", file=sys.stderr)
        return 1
    store = GraphStore.open(db_path)
    llm = LLM() if args.polish else None
    print(answer(store, args.question, llm=llm))
    return 0


def build_parser():
    p = argparse.ArgumentParser(
        prog="grag",
        description="graph RAG over Python codebases",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    idx = sub.add_parser("index", help="parse a tree and build the graph")
    idx.add_argument("path", default=".", nargs="?")
    idx.add_argument("--db", help="sqlite path (default .grag/graph.db)")
    idx.set_defaults(fn=_index)

    ask = sub.add_parser("ask", help="ask a natural-language question")
    ask.add_argument("question")
    ask.add_argument("--db", help="sqlite path (default .grag/graph.db)")
    ask.add_argument(
        "--polish",
        action="store_true",
        help="rewrite the answer via an LLM (stub offline)",
    )
    ask.set_defaults(fn=_ask)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
