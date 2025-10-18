import importlib.util, json, os
p = r".\modules\M1_Core_RAG\M1_4_Query_and_Response\app\rag_engine.py"
spec = importlib.util.spec_from_file_location("rag_engine", p)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)  # type: ignore
funcs = [n for n,v in vars(m).items() if callable(v)]
classes = [n for n,v in vars(m).items() if isinstance(v, type)]
print(json.dumps({"functions": funcs, "classes": classes}, indent=2))
