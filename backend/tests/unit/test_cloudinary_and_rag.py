from pathlib import Path
from unittest.mock import MagicMock

import chromadb
import pytest

from app.core.exceptions import ConfigurationError
from app.core.image_utils import validate_image_bytes
from app.rag.ingestion import load_and_split_document
from app.rag.knowledge_base import ChromaKnowledgeBase, seed_knowledge_base
from app.rag.retriever import AuthorityRagRetriever
from app.services.cloudinary_service import upload_complaint_image
from backend_helpers import DeterministicTestEmbeddings, make_test_image_bytes


def test_cloudinary_upload_signature_and_error_handling(test_settings):
    img = validate_image_bytes(make_test_image_bytes("PNG"))

    mock_post = MagicMock()
    resp = MagicMock()
    resp.ok = True
    resp.status_code = 200
    resp.json.return_value = {"secure_url": "https://res.cloudinary.com/demo/image/upload/v1/test.png"}
    mock_post.return_value = resp

    url = upload_complaint_image(img, user_id="user-1", settings=test_settings, http_post=mock_post)
    assert url.startswith("https://")
    sent_files = mock_post.call_args.kwargs["files"]
    assert sent_files["file"][0] == "complaint.png"
    assert sent_files["file"][2] == "image/png"

    no_cloud = test_settings.model_copy(update={"CLOUDINARY_API_SECRET": ""})
    with pytest.raises(ConfigurationError):
        upload_complaint_image(img, user_id="user-1", settings=no_cloud)


def test_rag_pdf_ingestion_and_authority_isolation(test_settings):
    pdf_path = Path(test_settings.KNOWLEDGE_DIR) / "Integrate_With_Swachhata_App_V2.2.pdf"
    chunks = load_and_split_document(
        file_path=pdf_path,
        authority_id="swachhata_mohua",
        authority_name="Swachhata (MoHUA)",
        document_type="official_api_pdf",
        sector="sanitation",
    )
    assert len(chunks) > 5
    assert all(c.metadata["authority_id"] == "swachhata_mohua" for c in chunks)
    assert all(c.metadata["source_name"] == "Integrate_With_Swachhata_App_V2.2.pdf" for c in chunks)
    assert any(c.metadata.get("page") == 1 for c in chunks)

    client = chromadb.EphemeralClient()
    kb = ChromaKnowledgeBase(
        persist_directory=test_settings.CHROMA_PERSIST_DIR,
        embedding_function=DeterministicTestEmbeddings(),
        collection_name="test_isolation_col",
        client=client,
    )
    added = seed_knowledge_base(kb, test_settings)
    assert added > 0

    retriever = AuthorityRagRetriever(settings=test_settings, knowledge_base=kb, auto_seed=False)

    # Swachhata query returns only Swachhata PDF chunks
    sw_res = retriever.retrieve_for_authority(
        authority_id="swachhata_mohua",
        query="post-complaint categoryId Open Manholes complaintLandmark",
        top_k=3,
    )
    assert sw_res.status == "retrieved"
    assert len(sw_res.sources) > 0
    assert all(src.authority_id == "swachhata_mohua" for src in sw_res.sources)
    assert all(src.source_name == "Integrate_With_Swachhata_App_V2.2.pdf" for src in sw_res.sources)

    # AP CDMA query returns only AP CDMA guide, never Swachhata
    ap_res = retriever.retrieve_for_authority(
        authority_id="ap_cdma_puraseva",
        query="Andhra Pradesh municipal portal pothole roads",
        top_k=3,
    )
    assert ap_res.status == "retrieved"
    assert all(src.authority_id == "ap_cdma_puraseva" for src in ap_res.sources)
    assert all(src.source_name == "ap_cdma_citizen_guide.md" for src in ap_res.sources)

    # Unknown / undocumented authority handles missing documentation gracefully
    missing_res = retriever.retrieve_for_authority(
        authority_id="undocumented_city_board",
        query="any query",
        top_k=3,
    )
    assert missing_res.status == "no_documents_for_authority"
    assert missing_res.sources == []


def test_rag_incremental_document_addition_without_rebuild(tmp_path: Path, test_settings):
    client = chromadb.EphemeralClient()
    kb = ChromaKnowledgeBase(
        persist_directory=test_settings.CHROMA_PERSIST_DIR,
        embedding_function=DeterministicTestEmbeddings(),
        collection_name="test_incremental_col",
        client=client,
    )
    seed_knowledge_base(kb, test_settings)
    before_sw_count = kb.count_for_authority("swachhata_mohua")

    new_doc = tmp_path / "ghmc_rules.md"
    new_doc.write_text(
        "# GHMC Streetlight Portal Rules\nReport non-functional street lights with pole number and GPS coordinates.",
        encoding="utf-8",
    )
    added = kb.ingest_file(
        file_path=new_doc,
        authority_id="ghmc_hyderabad",
        authority_name="GHMC",
        document_type="portal_guide",
        sector="street_lighting",
    )
    assert added >= 1
    assert kb.count_for_authority("swachhata_mohua") == before_sw_count
    assert kb.count_for_authority("ghmc_hyderabad") == added
