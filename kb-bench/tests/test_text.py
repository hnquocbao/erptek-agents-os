from bench import strip_diacritics, has_diacritics, tokenize_raw, tokenize_nodiac, BM25, Chunk


def test_strip_diacritics_vietnamese():
    assert strip_diacritics("Quy trình tạo sản phẩm mới") == "quy trinh tao san pham moi"
    assert strip_diacritics("Đơn hàng được đổi trả") == "don hang duoc doi tra"
    assert strip_diacritics("ĐƯỜNG") == "duong"
    assert strip_diacritics("Hậu mãi") == "hau mai"


def test_strip_diacritics_handles_decomposed_input_and_ascii():
    decomposed = "Hậu mãi"  # NFD form of "Hậu mãi"
    assert strip_diacritics(decomposed) == "hau mai"
    assert strip_diacritics("API v3 / Etsy") == "api v3 / etsy"


def test_has_diacritics():
    assert has_diacritics("đơn")
    assert not has_diacritics("don hang")


def test_tokenizers():
    assert tokenize_raw("Đơn hàng, Etsy!") == ["đơn", "hàng", "etsy"]
    assert tokenize_nodiac("Đơn hàng, Etsy!") == ["don", "hang", "etsy"]


def _chunks(*texts):
    return [Chunk(f"d{i}", f"d{i}#0", t) for i, t in enumerate(texts)]


def test_bm25_raw_misses_unaccented_query_but_nodiac_and_qfold_find_it():
    chunks = _chunks("quy trình tạo sản phẩm mới", "tỷ giá tự động mỗi ngày")
    raw = BM25("raw", tokenize_raw)
    raw.build(chunks)
    assert raw.search("san pham moi") == []
    nod = BM25("nod", tokenize_nodiac)
    nod.build(chunks)
    assert nod.search("san pham moi")[0][0] == 0
    qf = BM25("qf", tokenize_raw, expand=True)
    qf.build(chunks)
    assert qf.search("san pham moi")[0][0] == 0
    assert qf.search("tỷ giá")[0][0] == 1  # accented query stays precise
