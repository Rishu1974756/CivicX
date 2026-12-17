from pathlib import Path

import chromadb
import pytest

from app.rag.ingestion import load_and_split_document
from app.rag.knowledge_base import ChromaKnowledgeBase, seed_knowledge_base
from app.rag.retriever import AuthorityRagRetriever
from tests.qa_helpers import DeterministicEmbeddings


def test_rag_loads_splits_and_isolates_authorities(qa_settings):
    pdf_path = Path(qa_settings.KNOWLEDGE_DIR) / "Integrate_With_Swachhata_App_V2.2.pdf"
    chunks = load_and_split_document(
        file_path=pdf_path,
        authority_id="swachhata_mohua",
        authority_name="Swachhata (MoHUA)",
        document_type="official_api_pdf",
    )
    assert len(chunks) > 5
    assert all(c.metadata["authority_id"] == "swachhata_mohua" for c in chunks)
    assert all(c.metadata["source_name"] == "Integrate_With_Swachhata_App_V2.2.pdf" for c in chunks)

    client = chromadb.EphemeralClient()
    kb = ChromaKnowledgeBase(
        persist_directory=qa_settings.CHROMA_PERSIST_DIR,
        embedding_function=DeterministicEmbeddings(),
        collection_name="qa_rag_isolation",
        client=client,
    )
    seed_knowledge_base(kb, qa_settings)
    retriever = AuthorityRagRetriever(settings=qa_settings, knowledge_base=kb, auto_seed=False)

    sw = retriever.retrieve_for_authority("swachhata_mohua", "post-complaint categoryId Open Manholes", top_k=4)
    assert sw.status == "retrieved"
    assert all(src.authority_id == "swachhata_mohua" for src in sw.sources)
    assert any(src.source_name == "Integrate_With_Swachhata_App_V2.2.pdf" for src in sw.sources)

    cp = retriever.retrieve_for_authority("cpgrams_national", "pgportal national grievance", top_k=4)
    assert cp.status == "retrieved"
    assert all(src.authority_id == "cpgrams_national" for src in cp.sources)
    assert all(src.source_name == "cpgrams_citizen_guide.md" for src in cp.sources)


def test_rag_handles_missing_docs_irrelevant_queries_and_new_authority_docs(tmp_path: Path, qa_settings, qa_client):
    # Unsupported file extension & missing file errors
    with pytest.raises(FileNotFoundError):
        load_and_split_document(tmp_path / "missing.pdf", "a", "A", "pdf")
    bad_ext = tmp_path / "binary.exe"
    bad_ext.write_bytes(b"MZ")
    with pytest.raises(ValueError):
        load_and_split_document(bad_ext, "a", "A", "exe")

    client = chromadb.EphemeralClient()
    kb = ChromaKnowledgeBase(
        persist_directory=qa_settings.CHROMA_PERSIST_DIR,
        embedding_function=DeterministicEmbeddings(),
        collection_name="qa_rag_add",
        client=client,
    )
    seed_knowledge_base(kb, qa_settings)
    retriever = AuthorityRagRetriever(settings=qa_settings, knowledge_base=kb, auto_seed=False)

    # Missing docs for un-ingested authority
    missing = retriever.retrieve_for_authority("unknown_board", "pothole repair", top_k=3)
    assert missing.status == "no_documents_for_authority"
    assert missing.sources == []

    # Irrelevant query against documented authority still respects isolation
    irrel = retriever.retrieve_for_authority("ap_cdma_puraseva", "quantum computing spacecraft mars", top_k=2)
    assert irrel.status == "retrieved"
    assert all(s.authority_id == "ap_cdma_puraseva" for s in irrel.sources)

    # Add new authority doc incrementally
    new_doc = tmp_path / "bmc_roads.md"
    new_doc.write_text("# BMC Mumbai Pothole Portal\nReport Mumbai road potholes with ward code.", encoding="utf-8")
    before = kb.count_for_authority("swachhata_mohua")
    added = kb.ingest_file(new_doc, "bmc_mumbai", "BMC Mumbai", "portal_guide", sector="roads")
    assert added >= 1
    assert kb.count_for_authority("swachhata_mohua") == before

    # API endpoint guidelines check
    api_resp = qa_client.get("/api/authorities/swachhata_mohua/guidelines", params={"query": "complaintLandmark"})
    assert api_resp.status_code == 200
    assert api_resp.json()["rag_status"] == "retrieved"

    unknown_api = qa_client.get("/api/authorities/nonexistent/guidelines", params={"query": "test"})
    assert unknown_api.status_code == 404
