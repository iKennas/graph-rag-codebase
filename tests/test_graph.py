from graphrag.parser import parse_tree
from graphrag.query import answer
from graphrag.store import GraphStore


FIXTURE = "tests/fixtures/sample_app"


def test_parse_finds_functions():
    graph = parse_tree(FIXTURE)
    names = {n.name for n in graph.nodes if n.kind == "function"}
    assert "process_data" in names
    assert "load_data" in names
    assert "run_pipeline" in names


def test_call_edges():
    graph = parse_tree(FIXTURE)
    store = GraphStore()
    store.load(graph)
    callers = store.callers_of("process_data")
    caller_names = {c["name"] for c in callers}
    assert "run_pipeline" in caller_names


def test_callees():
    graph = parse_tree(FIXTURE)
    store = GraphStore()
    store.load(graph)
    callees = store.callees_of("process_data")
    callee_names = {c["name"] for c in callees}
    assert "normalize" in callee_names
    assert "save" in callee_names


def test_ask_what_calls():
    graph = parse_tree(FIXTURE)
    store = GraphStore()
    store.load(graph)
    out = answer(store, "what calls process_data?")
    assert "run_pipeline" in out


def test_ask_where_defined():
    graph = parse_tree(FIXTURE)
    store = GraphStore()
    store.load(graph)
    out = answer(store, "where is normalize defined")
    assert "normalize" in out
    assert "pipeline.py" in out


def test_semantic_search():
    graph = parse_tree(FIXTURE)
    store = GraphStore()
    store.load(graph)
    hits = store.search("data cleaning pipeline")
    assert hits
    assert hits[0]["name"] in {"process_data", "normalize", "run_pipeline", "pipeline"}
