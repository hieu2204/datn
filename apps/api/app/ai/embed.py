"""Biến câu chữ thành vector bằng multilingual-e5-small chạy ngay trên máy, không gửi đi đâu.

Thiếu tệp mô hình thì `available()` trả False và việc tìm quay về chỉ dùng từ khóa.
Tải mô hình: python -m app.ai.fetch_model
"""

from functools import lru_cache
from typing import Any, Literal

from app.core.config import settings

SIZE = 384
_MAX_TOKENS = 512


def available() -> bool:
    folder = settings.embed_model_dir
    return (folder / "model.onnx").is_file() and (folder / "tokenizer.json").is_file()


@lru_cache(maxsize=1)
def _load(folder: str) -> tuple[Any, Any]:
    import onnxruntime
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(f"{folder}/tokenizer.json").compile()
    options = onnxruntime.SessionOptions()
    # Máy chủ nhỏ: không để một câu hỏi chiếm hết nhân CPU.
    options.intra_op_num_threads = 2
    session = onnxruntime.InferenceSession(
        f"{folder}/model.onnx", options, providers=["CPUExecutionProvider"]
    )
    return tokenizer, session


def encode(texts: list[str], kind: Literal["query", "passage"]) -> list[list[float]]:
    """Vector đã chuẩn hóa độ dài 1. Mô hình e5 cần tiền tố phân biệt câu hỏi và đoạn văn."""
    import numpy

    tokenizer, session = _load(str(settings.embed_model_dir))
    wanted = {item.name for item in session.get_inputs()}
    out: list[list[float]] = []
    # Từng đoạn một: kho chỉ vài chục đoạn, câu hỏi chỉ một câu, nên không cần gom lô và đệm.
    for text in texts:
        ids = tokenizer.encode(f"{kind}: {text}").ids
        if len(ids) > _MAX_TOKENS:
            ids = [*ids[: _MAX_TOKENS - 1], ids[-1]]
        tokens = numpy.array([ids], dtype=numpy.int64)
        feed = {
            "input_ids": tokens,
            "attention_mask": numpy.ones_like(tokens),
            "token_type_ids": numpy.zeros_like(tokens),
        }
        hidden = session.run(None, {k: v for k, v in feed.items() if k in wanted})[0]
        mean = hidden[0].mean(axis=0)
        out.append((mean / numpy.linalg.norm(mean)).tolist())
    return out
