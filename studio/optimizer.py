"""Rank local records with multilingual MiniLM and fit inspectable filter rules."""

import re
from collections import Counter
from itertools import combinations

from .model import matches, norm
from .setup_ai import ROOT

SAMPLE = 160
STOP = {
    "a",
    "an",
    "and",
    "the",
    "is",
    "in",
    "it",
    "this",
    "for",
    "with",
    "from",
    "that",
    "of",
    "to",
    "as",
    "on",
    "your",
    "by",
    "can",
    "are",
    "we",
    "our",
    "you",
    "at",
    "or",
    "so",
    "be",
    "have",
    "will",
    "all",
    "và",
    "là",
    "cho",
    "của",
    "các",
    "có",
    "trong",
    "muốn",
    "tìm",
    "dự",
    "án",
    "về",
    "hoặc",
    "những",
    "một",
    "tôi",
    "để",
}


def similarities(goal, rows):
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.log_severity_level = 3
    model = ort.InferenceSession(
        str(ROOT / "model_quantized.onnx"), opts, providers=["CPUExecutionProvider"]
    )
    tokenizer = Tokenizer.from_file(str(ROOT / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=128)
    tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
    texts = [goal] + [r["title"] + " " + r["text"][:1500] for r in rows]
    vectors = []
    for start in range(0, len(texts), 8):
        batch = tokenizer.encode_batch(texts[start : start + 8])
        ids = np.array([b.ids for b in batch], dtype=np.int64)
        mask = np.array([b.attention_mask for b in batch], dtype=np.int64)
        hidden = model.run(
            None,
            {
                "input_ids": ids,
                "attention_mask": mask,
                "token_type_ids": np.zeros_like(ids),
            },
        )[0]
        pooled = (hidden * mask[:, :, None]).sum(1)
        vectors.extend(
            pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-9)
        )
    return (np.stack(vectors[1:]) @ vectors[0]).tolist()


def phrases(text):
    words = re.findall(r"[\w-]+", norm(text))
    return {
        p
        for n in (1, 2)
        for i in range(len(words) - n + 1)
        if not STOP.intersection(words[i : i + n])
        and 3 <= len(p := " ".join(words[i : i + n])) <= 50
        and not p.isnumeric()
    }


def optimize(cfg, rows, scorer=similarities):
    # Explicit exclusions and URL constraints remain hard limits across trials.
    eligible = cfg.model_copy(update={"keywords": []})
    sample = [row for row in rows if matches(row, eligible)][:SAMPLE]
    if not sample:
        return [], {"reason": "Không có mẫu sau điều kiện loại trừ và URL.", "size": 0}
    scores = scorer(cfg.goal, sample)
    threshold = max(0.30, max(scores) * 0.60)
    target = {i for i, s in enumerate(scores) if s >= threshold}
    report = {"size": len(sample), "relevant": len(target), "tested": 0, "trials": []}
    if not target:
        report["reason"] = (
            "AI chưa tìm thấy mục đủ gần mục tiêu. Thử mô tả khác hoặc đổi nguồn."
        )
        return [], report
    counts = Counter()
    positive = Counter()
    for i, row in enumerate(sample):
        terms = phrases(row["title"] + " " + row["text"][:600])
        counts.update(terms)
        if i in target:
            positive.update(terms)
    seeds = phrases(cfg.goal)

    def weight(term):
        relevance = positive[term] / (counts[term] + len(target))
        return relevance * (2 if term in seeds else 1) * (1.1 if " " in term else 1)

    reusable = {t for t in positive if counts[t] >= 2 or t in seeds}
    best = sorted(reusable or positive, key=lambda t: (-weight(t), t))[:10]
    supplied = list(dict.fromkeys(cfg.keywords))
    candidates = [(supplied, cfg.match)] if supplied else []
    candidates.extend(([w], "any") for w in best)
    candidates.extend(
        (list(pair), mode)
        for pair in combinations(best[:7], 2)
        for mode in ("any", "all")
    )
    for k in (3, 5, 8):
        candidates.append((best[:k], "any"))
        if supplied:
            candidates.append(((supplied + best[:k])[:30], "any"))
    trials = {}
    for keywords, mode in candidates:
        if not keywords:
            continue
        scopes = [cfg.scope] if cfg.exclude else [cfg.scope, "all", "title", "text"]
        for scope in dict.fromkeys(scopes):
            key = (tuple(keywords), mode, scope)
            if key in trials:
                continue
            settings = {"keywords": keywords, "match": mode, "scope": scope}
            # Keep the original exclusion scope as well as respecting any new one.
            rule = cfg.model_copy(update=settings)
            hits = {i for i, row in enumerate(sample) if matches(row, rule)}
            trials[key] = {
                **settings,
                "_hits": frozenset(hits),
                "count": len(hits),
                "score": round(
                    100 * 2 * len(hits & target) / (len(hits) + len(target)), 1
                ),
            }
    report["tested"] = len(trials)
    ranked = sorted(trials.values(), key=lambda t: (-t["score"], len(t["keywords"])))
    if not ranked or not ranked[0]["score"]:
        report["reason"] = "Không có bộ từ khóa phù hợp. Hãy thử mô tả cụ thể hơn."
        return [], report
    displayed = set()
    for trial in ranked:
        hits = trial.pop("_hits")
        if hits in displayed or not trial["score"]:
            continue
        displayed.add(hits)
        report["trials"].append(trial)
        if len(displayed) == 3:
            break
    winner = ranked[0]
    selected = cfg.model_copy(
        update={k: winner[k] for k in ("keywords", "match", "scope")}
    )
    result = [
        sample[i]
        for i in sorted(range(len(sample)), key=scores.__getitem__, reverse=True)
        if matches(sample[i], selected)
    ]
    return result, report
