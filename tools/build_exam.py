"""Build data/exam.json (and per-cert splits) from the Chinese classified bank.

Reads D:\\exam\\NV-AI应用考题库\\中文分类题库 (override with NV_BANK env or argv[1]).
Mirrors build_site.py conventions. Practice-mode quiz data only.
"""
import re, os, json, csv, sys, collections, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BANK = os.environ.get("NV_BANK") or (sys.argv[1] if len(sys.argv) > 1 else r"D:\exam\NV-AI应用考题库\中文分类题库")
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "exam.json")

CERT_RE = re.compile(r"(NCA-GENL|NCA-GENM|NCA-AMAD|NCP-AAI|NCP-GENL)")
TOPICS = ["Agent", "RAG", "多模态", "模型微调", "提示词工程", "推理部署与优化",
          "模型架构", "数据准备", "评估与监控", "安全与合规", "GPU与性能优化", "其他"]
CERT_LABEL = {
    "NCA-GENL": "NCA-GENL · 生成式 AI 入门",
    "NCA-GENM": "NCA-GENM · 多模态入门",
    "NCA-AMAD": "NCA-AMAD · AI 应用与 Agent 入门",
    "NCP-AAI": "NCP-AAI · Agentic AI 工作级",
    "NCP-GENL": "NCP-GENL · 生成式 AI 工作级",
}
CERT_LEVEL = {"NCA-GENL": "入门级", "NCA-GENM": "入门级", "NCA-AMAD": "入门级",
              "NCP-AAI": "工作级", "NCP-GENL": "工作级"}
# NCP-GENL topic by file sequence (files 03-23 are single-topic)
GENL_TOPIC = {3: "Agent", 4: "RAG", 5: "RAG", 6: "RAG",
              7: "推理部署与优化", 8: "推理部署与优化", 9: "推理部署与优化",
              10: "推理部署与优化", 11: "推理部署与优化", 12: "推理部署与优化",
              13: "模型微调", 14: "模型微调", 15: "模型架构", 16: "模型架构",
              17: "提示词工程", 18: "GPU与性能优化", 19: "多模态", 20: "评估与监控",
              21: "数据准备", 22: "安全与合规", 23: "其他"}

OPT_RE = re.compile(r"^- ([A-E])\. (.*)$")
ANS_RE = re.compile(r"^答案：(.*)$")
EXPL_RE = re.compile(r"^解析：(.*)$")
REF_RE = re.compile(r"^参考要点：\s*$")
HEAD_RE = re.compile(r"^#{1,6}\s")
TAG_RE = re.compile(r"^\[([^\]]+)\]\s*(.*)$", re.S)


def parse_block(num, body):
    lines = body.split("\n")
    m = TAG_RE.match(lines[0])
    tag = m.group(1).strip() if m else ""
    stem_first = m.group(2).strip() if m else lines[0].strip()
    stem_parts = [stem_first] if stem_first else []
    options, answer_raw, expl_parts, ref_parts = [], None, [], []
    mode = "stem"
    for ln in lines[1:]:
        s = ln.strip()
        if not s or HEAD_RE.match(ln):
            continue
        mo = OPT_RE.match(ln)
        if mo:
            options.append({"key": mo.group(1), "text": mo.group(2).strip()})
            mode = "opt"
            continue
        ma = ANS_RE.match(ln)
        if ma:
            answer_raw = ma.group(1).strip()
            mode = "ans"
            continue
        me = EXPL_RE.match(ln)
        if me:
            expl_parts.append(me.group(1).strip())
            mode = "expl"
            continue
        if REF_RE.match(ln):
            mode = "ref"
            continue
        # continuation line
        if mode == "stem":
            stem_parts.append(s)
        elif mode == "opt" and options:
            options[-1]["text"] += " " + s
        elif mode == "expl":
            expl_parts.append(s)
        elif mode == "ref":
            ref_parts.append(s)
        elif mode == "ans":
            expl_parts.append(s)  # parenthetical note about the answer
    stem = " ".join(p for p in stem_parts if p).strip()
    expl = " ".join(p for p in expl_parts if p).strip() or None
    answer = re.findall(r"[A-E]", answer_raw or "")
    # dedupe preserve order
    seen = set(); ans = []
    for k in answer:
        if k not in seen:
            seen.add(k); ans.append(k)
    if ref_parts and not options:
        qtype = "open"
    elif len(ans) > 1:
        qtype = "multi"
    else:
        qtype = "single"
    return {
        "num": int(num), "tag": tag, "type": qtype, "stem": stem,
        "options": options, "answer": ans, "explanation": expl,
        "reference_points": ref_parts,
    }


def load_csv_topics():
    """Authoritative coarse topic per non-GENL question, positional within cert."""
    path = os.path.join(BANK, "分类索引.csv")
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    bycert = collections.OrderedDict()
    for r in rows:
        bycert.setdefault(r["认证"], []).append(r["主题"])
    return bycert


def main():
    csv_topics = load_csv_topics()
    csv_pos = collections.Counter()
    questions = []
    files = []
    for d in ["01-入门级", "02-工作级"]:
        files += sorted(glob_md(os.path.join(BANK, d)))
    percert = collections.Counter()
    for path in files:
        b = os.path.basename(path)
        if b.startswith("00-"):
            continue
        cert = CERT_RE.search(b).group(1)
        level = CERT_LEVEL[cert]
        seq = int(re.match(r"(\d+)", b).group(1))
        text = open(path, encoding="utf-8").read()
        parts = re.split(r"^### (\d+)\. ", text, flags=re.M)
        rel = os.path.relpath(path, BANK).replace("\\", "/")
        for i in range(1, len(parts), 2):
            q = parse_block(parts[i], parts[i + 1])
            if cert == "NCP-GENL":
                topic = GENL_TOPIC[seq]
            else:
                idx = csv_pos[cert]
                topic = csv_topics[cert][idx]
                csv_pos[cert] += 1
            qid = "%s-%02d-%03d" % (cert, seq, q["num"])
            questions.append({
                "id": qid, "cert": cert, "level": level, "topic": topic,
                "tag": q["tag"], "type": q["type"], "stem": q["stem"],
                "options": q["options"], "answer": q["answer"],
                "explanation": q["explanation"], "reference_points": q["reference_points"],
                "source": rel,
            })
            percert[cert] += 1
    # ---- self-checks ----
    total = len(questions)
    assert total == 1874, "total %d != 1874" % total
    assert percert == {"NCA-GENL": 24, "NCA-GENM": 22, "NCA-AMAD": 174, "NCP-AAI": 45, "NCP-GENL": 1609}, percert
    types = collections.Counter(q["type"] for q in questions)
    assert types["open"] == 21, types
    assert types["single"] + types["multi"] == 1853, types
    ids = [q["id"] for q in questions]
    assert len(set(ids)) == total, "duplicate ids"
    for q in questions:
        assert q["stem"], "empty stem %s" % q["id"]
        if q["type"] == "open":
            assert q["reference_points"], "open without ref %s" % q["id"]
            assert not q["options"] and not q["answer"], "open has options %s" % q["id"]
        else:
            assert q["options"], "choice without options %s" % q["id"]
            assert q["answer"], "choice without answer %s" % q["id"]
            keys = {o["key"] for o in q["options"]}
            assert set(q["answer"]) <= keys, "answer not in options %s" % q["id"]
            assert all(o["text"] for o in q["options"]), "empty option %s" % q["id"]
        for fld in [q["stem"], q["explanation"] or ""] + [o["text"] for o in q["options"]]:
            assert not re.search(r"(Q:|ANS:|META:|EXPL:|REM-|\*\*解析\*\*|### 题目)", fld), "marker in %s" % q["id"]
    topic_counts = collections.Counter(q["topic"] for q in questions)
    assert sum(topic_counts.values()) == total
    with_expl = sum(1 for q in questions if q["explanation"])
    genl = [q for q in questions if q["cert"] == "NCP-GENL"]
    assert all(q["explanation"] for q in genl), "GENL missing expl"

    certs = [{"id": c, "label": CERT_LABEL[c], "level": CERT_LEVEL[c], "count": percert[c]}
             for c in ["NCA-GENL", "NCA-GENM", "NCA-AMAD", "NCP-AAI", "NCP-GENL"]]
    topics = [{"id": t, "count": topic_counts.get(t, 0)} for t in TOPICS]
    meta = {
        "generated": datetime.date.today().isoformat(),
        "total": total,
        "counts": {"choice": types["single"] + types["multi"], "open": types["open"],
                   "single": types["single"], "multi": types["multi"], "with_explanation": with_expl},
        "certs": certs, "topics": topics,
        "disclaimer": "本题库为非官方社区回忆·模拟题，仅供学习参考，不代表 NVIDIA 官方考题；题目版权归原作者/来源站点所有，答案与解析为社区共识或本站摘译，请以 NVIDIA 官方认证大纲为准。",
    }
    os.makedirs(DATA, exist_ok=True)
    payload = dict(meta); payload["questions"] = questions
    blob = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    open(OUT, "w", encoding="utf-8", newline="\n").write(blob)
    nbytes = len(blob.encode("utf-8"))
    print("exam.json bytes:", nbytes, "(%.2f MB)" % (nbytes / 1048576))
    print("total", total, "types", dict(types), "with_expl", with_expl)
    print("percert", dict(percert))
    print("topics", dict(topic_counts))

    # per-cert split (lazy/parallel load) + index without questions.
    # Big certs are chunked so the page can ingest and render part-by-part
    # instead of waiting for one multi-MB download.
    split_dir = os.path.join(DATA, "exam")
    os.makedirs(split_dir, exist_ok=True)
    index = dict(meta); index["files"] = {}
    PART_MAX = 450
    for c in percert:
        cq = [q for q in questions if q["cert"] == c]
        chunks = [cq[i:i + PART_MAX] for i in range(0, len(cq), PART_MAX)]
        parts = []
        for pi, chunk in enumerate(chunks):
            fn = "%s.json" % c if len(chunks) == 1 else "%s.p%d.json" % (c, pi + 1)
            b2 = json.dumps({"cert": c, "count": len(chunk), "questions": chunk}, ensure_ascii=False, separators=(",", ":"))
            open(os.path.join(split_dir, fn), "w", encoding="utf-8", newline="\n").write(b2)
            parts.append({"file": "exam/" + fn, "count": len(chunk), "bytes": len(b2.encode("utf-8"))})
            print("  exam/%s bytes %d (%d q)" % (fn, len(b2.encode("utf-8")), len(chunk)))
        if len(chunks) > 1:
            stale = os.path.join(split_dir, "%s.json" % c)
            if os.path.exists(stale):
                os.remove(stale)
        index["files"][c] = {"parts": parts, "count": len(cq), "bytes": sum(p["bytes"] for p in parts)}
    ib = json.dumps(index, ensure_ascii=False, separators=(",", ":"))
    open(os.path.join(DATA, "exam_index.json"), "w", encoding="utf-8", newline="\n").write(ib)
    print("exam_index.json bytes:", len(ib.encode("utf-8")))


def glob_md(d):
    import glob
    return glob.glob(os.path.join(d, "*.md"))


if __name__ == "__main__":
    main()