import json
from collections import Counter

import pytest

import bench


@pytest.fixture(scope="module")
def docs():
    return bench.load_corpus()


@pytest.fixture(scope="module")
def items():
    return bench.load_gold()


def test_corpus_front_matter_and_size(docs):
    assert 30 <= len(docs) <= 60
    ids = [d.id for d in docs]
    assert len(ids) == len(set(ids))
    for d in docs:
        assert d.lang in ("vi", "en")
        assert d.bin and "-" in d.bin and d.source_url and d.title and d.text.strip()


def test_every_relevant_doc_id_exists(docs, items):
    known = {d.id for d in docs}
    for it in items:
        assert it.relevant_doc_ids, it.id
        assert set(it.relevant_doc_ids) <= known, it.id


def test_gold_set_validates_clean(docs, items):
    assert bench.validate_gold(items, docs) == []


def test_gold_composition(docs, items):
    by_id = {d.id: d for d in docs}
    c = Counter(it.lang for it in items)
    assert len(items) >= 60 and c["vi"] >= 40 and c["en"] >= 20
    cross = [it for it in items if "cross_lingual" in bench.item_slices(it, by_id)]
    assert len(cross) >= 10
    assert sum("no_diacritic" in it.tags for it in items) >= 8
    assert sum("typo" in it.tags for it in items) >= 5


def test_gold_lines_have_required_keys():
    for line in bench.GOLD_PATH.read_text(encoding="utf-8").splitlines():
        o = json.loads(line)
        assert {"id", "question", "lang", "relevant_doc_ids", "answer_snippet", "difficulty"} <= o.keys()


def test_validate_catches_problems(docs, items):
    bad = bench.Item("zz", "câu hỏi", "vi", ["no-such-doc"], "x", "easy")
    assert any("unknown doc id" in e for e in bench.validate_gold([bad], docs))
    d0 = docs[0].id
    bad2 = bench.Item("zz2", "co dau: đơn", "vi", [d0], "this text is nowhere", "easy", ["no_diacritic"])
    errs = bench.validate_gold([bad2], docs)
    assert any("no_diacritic" in e for e in errs) and any("snippet" in e for e in errs)
    dup = [items[0], items[0]]
    assert any("duplicate" in e for e in bench.validate_gold(dup, docs))


def test_no_personal_data_in_corpus(docs):
    import re
    email = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
    phone = re.compile(r"(?<!\d)(?:\+?84|0)\d{9,10}(?!\d)")
    for d in docs:
        assert not email.search(d.text), d.id
        assert not phone.search(d.text), d.id
