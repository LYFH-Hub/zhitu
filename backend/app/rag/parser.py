import io
import re
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pypdfium2 as pdfium
from PIL import Image
from pypdf import PdfReader
from rapidocr_onnxruntime import RapidOCR

from app.core.exceptions import ResumeParseError


@dataclass(frozen=True)
class ParsedResume:
    text: str
    parser: str


@lru_cache(maxsize=1)
def get_ocr_engine() -> RapidOCR:
    return RapidOCR()


def parse_resume_pdf(data: bytes) -> ParsedResume:
    if not data.startswith(b"%PDF"):
        raise ResumeParseError("文件不是有效的 PDF")
    try:
        reader = PdfReader(io.BytesIO(data))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as exc:
        raise ResumeParseError("PDF 文件损坏或无法读取") from exc

    normalized = normalize_resume_text(text)
    if len(normalized) >= 80:
        return ParsedResume(text=normalized, parser="text")

    ocr_text = _ocr_scanned_pdf(data)
    normalized_ocr = normalize_resume_text(ocr_text)
    if len(normalized_ocr) < 80:
        raise ResumeParseError("没有识别到足够的简历文字，请上传清晰的 PDF")
    return ParsedResume(text=normalized_ocr, parser="ocr")


def _ocr_scanned_pdf(data: bytes) -> str:
    try:
        document = pdfium.PdfDocument(data)
        engine = get_ocr_engine()
        pages: list[str] = []
        for page in document:
            bitmap = page.render(scale=2.0)
            image: Image.Image = bitmap.to_pil().convert("RGB")
            result, _elapsed = engine(np.asarray(image))
            if result:
                pages.append("\n".join(str(line[1]) for line in result if len(line) > 1))
        return "\n".join(pages)
    except Exception as exc:
        raise ResumeParseError("扫描版 PDF 的 OCR 识别失败") from exc


def normalize_resume_text(text: str) -> str:
    lines = []
    for line in text.replace("\x00", "").splitlines():
        cleaned = re.sub(r"[ \t]+", " ", line).strip()
        if cleaned:
            lines.append(cleaned)
    return "\n".join(lines)
