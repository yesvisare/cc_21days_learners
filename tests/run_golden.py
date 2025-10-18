import json
import time
import csv
import requests
from pathlib import Path

API = "http://127.0.0.1:8000/api/query"
SRC = Path(__file__).parent / "golden_qs.jsonl"
REPORT_DIR = Path("logs")
REPORT_DIR.mkdir(parents=True, exist_ok=True)
REPORT = REPORT_DIR / f"golden_results_{int(time.time())}.csv"

# Map textual levels to numeric for comparisons if the API returns a float
LEVEL_ORDER = {"red": 0, "amber": 1, "green": 2}


def level_of(confidence):
    """
    Accept either string labels or numeric [0..1] and map to LEVEL_ORDER.
    """
    if isinstance(confidence, str):
        return LEVEL_ORDER.get(confidence.lower(), -1)
    try:
        c = float(confidence)
        if c >= 0.7:
            return LEVEL_ORDER["green"]
        elif c >= 0.3:
            return LEVEL_ORDER["amber"]
        else:
            return LEVEL_ORDER["red"]
    except Exception:
        return -1


def run_case(case):
    payload = {
        "query": case["query"],
        "top_k": case.get("top_k", 6),
        "fallback": case.get("fallback", True),
    }
    t0 = time.time()
    r = requests.post(API, json=payload, timeout=60)
    ms = int((time.time() - t0) * 1000)
    r.raise_for_status()
    data = r.json()

    # Expected structure: { answer, citations: [...], confidence: { level|score|max_score } }
    citations = data.get("citations") or []
    conf = data.get("confidence") or {}
    level = conf.get("level")
    score = conf.get("score") or conf.get("max_score")

    # Validate expectations
    exp = case.get("expect", {})
    min_level = exp.get("min_confidence", "amber")
    ok_conf = level_of(level if level is not None else score) >= LEVEL_ORDER[min_level]

    req_cites = exp.get("require_citations", True)
    ok_cites = (len(citations) > 0) if req_cites else True

    ok = ok_conf and ok_cites

    return {
        "id": case.get("id"),
        "query": case["query"],
        "ms": ms,
        "confidence_level": level,
        "confidence_score": score,
        "citations": len(citations),
        "ok": ok,
    }, data


def main():
    results = []
    raw_dump = REPORT_DIR / f"golden_raw_{int(time.time())}.jsonl"

    with open(SRC, "r", encoding="utf-8") as f_in, open(raw_dump, "w", encoding="utf-8") as f_raw:
        for line in f_in:
            if not line.strip():
                continue
            case = json.loads(line)
            try:
                row, payload = run_case(case)
            except Exception as e:
                row = {
                    "id": case.get("id"),
                    "query": case.get("query"),
                    "ms": -1,
                    "confidence_level": None,
                    "confidence_score": None,
                    "citations": 0,
                    "ok": False,
                }
                payload = {"error": str(e)}
            results.append(row)
            f_raw.write(json.dumps({"case": case, "response": payload}, ensure_ascii=False) + "\n")

    with open(REPORT, "w", newline="", encoding="utf-8") as f_out:
        w = csv.DictWriter(
            f_out,
            fieldnames=["id", "query", "ms", "confidence_level", "confidence_score", "citations", "ok"],
        )
        w.writeheader()
        for r in results:
            w.writerow(r)

    failed = [r for r in results if not r["ok"]]
    print(f"Total: {len(results)} | Passed: {len(results)-len(failed)} | Failed: {len(failed)}")
    if failed:
        print("\nFailed cases:")
        for r in failed:
            print(
                f" - {r['id']}: '{r['query']}' "
                f"(citations={r['citations']}, conf={r['confidence_level'] or r['confidence_score']})"
            )
    print(f"\nReport: {REPORT}")
    print(f"Raw dump: {raw_dump}")


if __name__ == "__main__":
    main()
