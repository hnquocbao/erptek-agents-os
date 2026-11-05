# kb-bench gold set

`gold.jsonl`: 72 questions, one JSON object per line.

```json
{"id": "v02", "question": "lam sao de tao san pham moi", "lang": "vi",
 "relevant_doc_ids": ["hep-quy-trinh-tao-san-pham", "hep-huong-dan-tao-san-pham"],
 "answer_snippet": "Mở Sản phẩm → bấm Tạo mới", "difficulty": "easy", "tags": ["no_diacritic"]}
```

`tags` is optional: `no_diacritic` (the question has no Vietnamese diacritics) and `typo`. A question counts as **cross-lingual** when its language is not the language of any relevant document; the harness derives that from the corpus.

| type | count |
|---|---|
| Vietnamese questions (`lang: vi`) | 50 |
| English questions (`lang: en`) | 22 |
| cross-lingual (EN question, VI doc: 8; VI question, EN doc: 5) | 13 |
| no diacritics | 12 |
| with typos | 7 (2 of them also no-diacritic) |
| difficulty easy / medium / hard | 19 / 39 / 14 |

## How it was built

The questions were written by Claude (an AI) after reading the corpus documents, not by ERPTEK staff and not from real query logs. For each question the author picked the document(s) that hold the answer and copied a short verbatim `answer_snippet` from one of them. The style tries to match how staff ask: short, informal, some without accents ("khach doi dia chi sau khi dat thi xu ly sao"), some with typos ("refun tren Etsy co tu dong dong bo ko"), some mixing in product words (Gearment, tracking, Publish to Etsy).

`relevant_doc_ids` lists every document that answers the question. Overlapping pages (a process page and its user guide, or the EN and VI copies of a site section) are all marked relevant. Because of that, `recall@k` is below 1 when only one of the two is found; the reports also give `hit@5` (any relevant doc in the top 5).

`python bench.py validate` and `pytest tests/test_gold.py` check: unique ids, valid language and difficulty, every `relevant_doc_id` exists, `no_diacritic` questions really have no diacritics, and each `answer_snippet` appears verbatim in a relevant document.

## Review needed before results are trusted

**A Vietnamese speaker who works with these processes must review the gold set.** The checks above are mechanical; they do not tell whether a Vietnamese question sounds natural, whether staff would really ask it, or whether a relevant-document list is complete or too generous. In particular:

- Check the tone and wording of the 50 Vietnamese questions, and the "typo" ones (typos were invented, not collected).
- Check that no question marked relevant to two documents should really be relevant to only one, and that no document that answers a question is missing.
- Cross-lingual items depend on English product terms that also appear in the Vietnamese pages (Etsy, Gearment, tracking), so lexical retrievers score above zero on them; judge them with that in mind.
- 72 questions over 49 documents is small: one question moves a headline number by about 1.4 points. Replace or extend it with real staff queries before using it for a final model decision.
