import hashlib
from pathlib import Path
from typing import Dict, List, Optional

from langchain_core.documents import Document


def compute_file_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()
    with open(file_path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_and_split_document(
    file_path: Path,
    authority_id: str,
    authority_name: str,
    document_type: str,
    sector: str = "general",
    chunk_size: int = 900,
    chunk_overlap: int = 150,
) -> List[Document]:
    """
    Load a PDF or text/markdown document with LangChain loaders, split into coherent
    chunks using RecursiveCharacterTextSplitter, and attach mandatory authority metadata.
    """
    if not file_path.exists():
        raise FileNotFoundError(f"Knowledge document not found: {file_path}")

    from langchain_community.document_loaders import PyPDFLoader, TextLoader
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        loader = PyPDFLoader(str(file_path))
        raw_docs = loader.load()
    elif suffix in {".md", ".txt", ".json"}:
        loader = TextLoader(str(file_path), encoding="utf-8")
        raw_docs = loader.load()
    else:
        raise ValueError(f"Unsupported knowledge document extension: {suffix}")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_documents(raw_docs)
    doc_hash = compute_file_sha256(file_path)

    enriched: List[Document] = []
    for idx, chunk in enumerate(chunks):
        text = chunk.page_content.strip()
        if not text:
            continue
        raw_page = chunk.metadata.get("page")
        page_num: Optional[int] = int(raw_page) + 1 if isinstance(raw_page, int) else None
        meta: Dict = {
            "authority_id": authority_id,
            "authority_name": authority_name,
            "sector": sector,
            "document_type": document_type,
            "source_name": file_path.name,
            "doc_hash": doc_hash,
            "chunk_index": idx,
        }
        if page_num is not None:
            meta["page"] = page_num
        enriched.append(Document(page_content=text, metadata=meta))

    return enriched
