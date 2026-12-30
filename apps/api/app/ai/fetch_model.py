"""Tải mô hình embedding về EMBED_MODEL_DIR, khóa đúng phiên bản và kiểm mã băm.

python -m app.ai.fetch_model
"""

import hashlib
import urllib.request

from app.core.config import settings

_HUB = "https://huggingface.co"
FILES = {
    # tên lưu: (địa chỉ kèm mã phiên bản, sha256)
    "model.onnx": (
        f"{_HUB}/Xenova/multilingual-e5-small/resolve/"
        "761b726dd34fb83930e26aab4e9ac3899aa1fa78/onnx/model_int8.onnx",
        "4d24e2bc01a447951524466ef533e52944bf48509e6552810bcee1a2711cb02c",
    ),
    "tokenizer.json": (
        f"{_HUB}/intfloat/multilingual-e5-small/resolve/"
        "614241f622f53c4eeff9890bdc4f31cfecc418b3/tokenizer.json",
        "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
    ),
}


def main() -> None:
    folder = settings.embed_model_dir
    folder.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in FILES.items():
        target = folder / name
        if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == expected:
            print(f"Đã có {name}")
            continue
        partial = folder / f"{name}.part"
        urllib.request.urlretrieve(url, partial)
        if hashlib.sha256(partial.read_bytes()).hexdigest() != expected:
            partial.unlink()
            raise SystemExit(f"{name}: tệp tải về không khớp mã băm")
        partial.replace(target)
        print(f"Đã tải {name}")


if __name__ == "__main__":
    main()
