"""So cách tìm tài liệu trên bộ câu `retrieval.jsonl`.

Chạy trong apps/api:  .venv/Scripts/python evals/run_retrieval.py
Dựng CSDL riêng (ANTAM_TEST_DB, mặc định antam_test_retrieval), không đụng CSDL thật.

Đo ở mức tài liệu: đúng ngay kết quả đầu (top-1), có trong ba tài liệu đầu (top-3), MRR.
"Trả lời" là hệ thống cho rằng đã đủ căn cứ; với câu ngoài phạm vi thì càng ít càng tốt.
"""

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
os.environ.setdefault("ANTAM_TEST_DB", "antam_test_retrieval")

import run_eval  # noqa: E402


def keyword(db, query):
    from app.ai import kb

    result = kb.search(db, query, limit=50, hybrid=False)
    return [hit.document.id for hit in result.hits], result.answered


def vector(db, query):
    from sqlalchemy import select

    from app.ai import kb
    from app.models import KbChunk

    closeness = kb.similarities(db, query)
    owner = dict(db.execute(select(KbChunk.id, KbChunk.document_id)).all())
    ranked = sorted(closeness, key=closeness.__getitem__, reverse=True)
    best = closeness[ranked[0]] if ranked else 0
    return [owner[item] for item in ranked], best >= kb.MIN_SIMILARITY


def hybrid(db, query):
    from app.ai import kb

    result = kb.search(db, query, limit=50)
    return [hit.document.id for hit in result.hits], result.answered


METHODS = {"từ khóa": keyword, "vector": vector, "kết hợp": hybrid}


def evaluate(db, search, rows):
    out = []
    for row in rows:
        ids, answered = search(db, row["text"])
        ranked = list(dict.fromkeys(ids))
        rank = ranked.index(row["expect"]) + 1 if row["expect"] in ranked else 0
        out.append((row, rank, answered))
    return out


def report(name, results):
    print(f"\n== {name}")
    print(f"{'nhóm':<8}{'số câu':>7}{'top-1':>8}{'top-3':>8}{'MRR':>7}{'trả lời':>9}")
    for style in ("gan", "xa", "tất cả"):
        part = [r for r in results if r[0]["expect"] and style in (r[0]["style"], "tất cả")]
        n = len(part)
        top1 = sum(rank == 1 for _, rank, _ in part) / n
        top3 = sum(0 < rank <= 3 for _, rank, _ in part) / n
        mrr = sum(1 / rank for _, rank, _ in part if rank) / n
        answered = sum(a for _, _, a in part) / n
        print(f"{style:<8}{n:>7}{top1:>8.0%}{top3:>8.0%}{mrr:>7.2f}{answered:>9.0%}")
    outside = [a for row, _, a in results if not row["expect"]]
    print(f"ngoài phạm vi: trả lời nhầm {sum(outside)}/{len(outside)}")


def main():
    from app.ai import embed

    if not embed.available():
        raise SystemExit("Chưa có mô hình. Chạy: python -m app.ai.fetch_model")
    run_eval.prepare_database()
    from app.core.db import SessionLocal

    lines = (HERE / "retrieval.jsonl").read_text(encoding="utf-8").splitlines()
    rows = [json.loads(line) for line in lines if line.strip()]
    with SessionLocal() as db:
        for name, search in METHODS.items():
            report(name, evaluate(db, search, rows))


if __name__ == "__main__":
    main()
