"""Sample module for graph-rag tests."""


def load_data(path):
    return open(path).read()


def process_data(raw):
    cleaned = normalize(raw)
    return save(cleaned)


def normalize(text):
    return text.strip().lower()


def save(data):
    return {"bytes": len(data), "data": data}


def run_pipeline(path):
    raw = load_data(path)
    return process_data(raw)
