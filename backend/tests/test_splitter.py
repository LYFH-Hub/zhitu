from app.core.config import Settings
from app.rag.splitter import split_resume


def test_split_resume_keeps_overlap_and_content() -> None:
    settings = Settings(_env_file=None, resume_chunk_size=80, resume_chunk_overlap=20)
    text = "\n".join(f"项目经历第{i}段：负责接口设计、数据库建模和测试。" for i in range(30))

    chunks = split_resume(text, settings)

    assert len(chunks) > 2
    assert all(chunk.strip() for chunk in chunks)
    assert "项目经历" in "".join(chunks)
