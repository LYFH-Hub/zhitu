from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import Settings, get_settings


def split_resume(text: str, settings: Settings | None = None) -> list[str]:
    active_settings = settings or get_settings()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=active_settings.resume_chunk_size,
        chunk_overlap=active_settings.resume_chunk_overlap,
        separators=["\n\n", "\n", "。", "；", ";", "，", ",", " "],
        length_function=len,
    )
    return [chunk.strip() for chunk in splitter.split_text(text) if chunk.strip()]
