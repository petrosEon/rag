from app.rag.chunking import chunk_text


def test_chunk_text_returns_multiple_chunks() -> None:
    text = "a" * 1500
    chunks = chunk_text(text, chunk_size=500, chunk_overlap=100)

    assert len(chunks) >= 3
    assert all(chunks)
