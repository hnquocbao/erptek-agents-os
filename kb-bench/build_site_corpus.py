#!/usr/bin/env python3
"""Generate the site-copy part of the corpus from erptek/src/i18n/copy.ts.

Usage: python build_site_corpus.py [path/to/copy.ts]
Writes corpus/site-*.md (EN + VI twins). The Confluence documents in corpus/
were exported by hand via the Atlassian MCP (read only) and are not rebuilt here.
"""
import ast, re, sys
from pathlib import Path

SRC = Path(sys.argv[1] if len(sys.argv) > 1 else "/home/user/erptek/src/i18n/copy.ts")
OUT = Path(__file__).parent / "corpus"
STR = r"""('(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")"""


def lit(s):
    return ast.literal_eval(s)


def section(text, name, nxt):
    i = text.index(f"  {name}: {{")
    j = text.index(f"  {nxt}: {{", i)
    return text[i:j]


def front(id_, title, lang, bin_):
    t = title.replace('"', '\\"')
    return f'---\nid: {id_}\ntitle: "{t}"\nsource_url: repo:erptek/src/i18n/copy.ts\nlang: {lang}\nbin: {bin_}\n---\n\n'


FAQ_BINS = ["OPS-02", "OPS-02", "LEG-02", "SAL-01", "SAL-01", "HR-01"]


def build(text, lang):
    docs = []
    faq = section(text, "faq", "book")
    items = re.findall(r"\{ q: " + STR + r", a: " + STR + r" \}", faq)
    for n, (q, a) in enumerate(items, 1):
        q, a = lit(q), lit(a)
        docs.append((f"site-faq-{n}-{lang}", q, FAQ_BINS[n - 1], f"# {q}\n\n{a}\n"))
    ais = section(text, "aisles", "principle")
    for m in re.finditer(r"code: '(\w+)',\s*title: " + STR + r",\s*service: " + STR + r",\s*text: " + STR + r",\s*get: \[(.*?)\]", ais, re.S):
        code, title, service, body, get = m.groups()
        gets = [lit(x) for x in re.findall(STR, get)]
        title, service, body = lit(title), lit(service), lit(body)
        label = "You get" if lang == "en" else "Bạn nhận được"
        md = f"# {title} ({service})\n\n{body}\n\n{label}:\n" + "".join(f"- {g}\n" for g in gets)
        docs.append((f"site-aisle-{code.lower()}-{lang}", f"{title} ({service})", "SAL-01", md))
    meth = section(text, "method", "readiness")
    mt = lit(re.search(r"title: " + STR, meth).group(1))
    ml = lit(re.search(r"lede: " + STR, meth).group(1))
    steps = re.findall(r"\{ name: " + STR + r", does: " + STR + r", text: " + STR + r" \}", meth)
    md = f"# {mt}\n\n{ml}\n\n" + "".join(f"## {lit(a)}: {lit(b)}\n\n{lit(c)}\n\n" for a, b, c in steps)
    docs.append((f"site-method-{lang}", mt, "PRJ-02", md))
    pr = section(text, "principle", "method")
    f = {k: lit(v) for k, v in re.findall(r"(title|badTitle|bad|goodTitle|good): " + STR, pr)}
    md = f"# {f['title']}\n\n## {f['badTitle']}\n\n{f['bad']}\n\n## {f['goodTitle']}\n\n{f['good']}\n"
    docs.append((f"site-principle-{lang}", f["title"], "QA-03", md))
    rd = section(text, "readiness", "faq")
    rt = lit(re.search(r"title: " + STR, rd).group(1))
    ri = lit(re.search(r"intro: " + STR, rd).group(1))
    checks = [lit(x) for x in re.findall(STR, re.search(r"checks: \[(.*?)\],", rd, re.S).group(1))]
    zones = re.findall(r"zone: " + STR + r", advice: " + STR, rd)
    md = f"# {rt}\n\n{ri}\n\n" + "".join(f"- {c}\n" for c in checks) + "\n" + "".join(f"## {lit(z)}\n\n{lit(a)}\n\n" for z, a in zones)
    docs.append((f"site-readiness-{lang}", rt, "TRN-03", md))
    return docs


def main():
    text = SRC.read_text()
    k = text.index("const vi: Copy")
    n = 0
    for lang, part in (("en", text[:k]), ("vi", text[k:])):
        for id_, title, bin_, md in build(part, lang):
            (OUT / f"{id_}.md").write_text(front(id_, title, lang, bin_) + md)
            n += 1
    print(f"wrote {n} site docs")


if __name__ == "__main__":
    main()
