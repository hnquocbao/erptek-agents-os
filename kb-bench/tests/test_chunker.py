from bench import chunk_text, chunk_corpus, Doc, CHUNK_MAX, CHUNK_OVERLAP


def words(n, prefix="w"):
    return " ".join(f"{prefix}{i}" for i in range(n))


def test_short_text_is_one_chunk():
    t = words(120)
    assert chunk_text(t) == [t]


def test_long_text_chunks_within_bounds_and_overlap_50():
    paras = [words(90, f"p{i}_") for i in range(12)]  # 1080 words in 12 paragraphs
    chunks = chunk_text("\n\n".join(paras))
    assert len(chunks) >= 2
    for c in chunks:
        assert len(c.split()) <= CHUNK_MAX + CHUNK_OVERLAP
    for a, b in zip(chunks, chunks[1:]):
        tail = a.split()[-CHUNK_OVERLAP:]
        assert b.split()[:CHUNK_OVERLAP] == tail


def test_every_word_is_covered():
    paras = [words(70, f"q{i}_") for i in range(15)]
    chunks = chunk_text("\n\n".join(paras))
    covered = set(" ".join(chunks).split())
    assert covered == set(" ".join(paras).split())


def test_oversized_paragraph_is_split():
    chunks = chunk_text(words(1500))
    assert len(chunks) >= 3
    assert all(len(c.split()) <= CHUNK_MAX + CHUNK_OVERLAP for c in chunks)


def test_chunk_corpus_keeps_ids_and_title():
    docs = [Doc("doc-a", "Tiêu đề A", "vi", "OPS-02", "u", words(30)),
            Doc("doc-b", "B", "en", "OPS-02", "u", "\n\n".join(words(100, f"x{i}_") for i in range(10)))]
    chunks = chunk_corpus(docs)
    assert chunks[0].doc_id == "doc-a" and chunks[0].chunk_id == "doc-a#0"
    assert chunks[0].index_text.startswith("Tiêu đề A\n")
    b_ids = [c.chunk_id for c in chunks if c.doc_id == "doc-b"]
    assert b_ids == [f"doc-b#{i}" for i in range(len(b_ids))] and len(b_ids) >= 2
    assert not chunk_corpus(docs, with_title=False)[0].index_text.startswith("Tiêu đề")
