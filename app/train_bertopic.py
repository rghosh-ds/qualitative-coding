from bertopic import BERTopic
from sentence_transformers import SentenceTransformer


def _normalize_zeroshot_topics(value):
    """Accept flexible zero-shot topic inputs.

    Supported inputs:
    - None
    - list[str]
    - comma-separated string: "topic a, topic b"
    - newline-separated string

    Returns list[str] | None
    """
    if value is None:
        return None

    if isinstance(value, list):
        topics = [str(x).strip() for x in value if str(x).strip()]
        return topics or None

    if isinstance(value, str):
        # split on newlines or commas
        raw = value.replace('\r', '\n').split('\n')
        parts = []
        for line in raw:
            parts.extend([p.strip() for p in line.split(',')])
        topics = [p for p in parts if p]
        return topics or None

    # fallback
    return None


def _auto_name_topics(topic_model: BERTopic, params: dict):
    """Optionally assign human-friendly topic labels using a local HF text-generation model.

    This is designed for local/offline use (no external API calls).

    Params supported:
    - auto_label_topics: bool (default False)
    - topic_label_model: str (e.g. "google/flan-t5-small")
    - topic_label_max_examples: int (default 15)
    """
    if not params.get('auto_label_topics', False):
        return

    model_name = params.get('topic_label_model', 'google/flan-t5-small')
    max_examples = int(params.get('topic_label_max_examples', 15))

    try:
        from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
        import torch
    except Exception:
        # transformers/torch not installed
        return

    try:
        tokenizer = AutoTokenizer.from_pretrained(model_name)
        model = AutoModelForSeq2SeqLM.from_pretrained(model_name)
        model.eval()
    except Exception:
        # Model couldn't be loaded locally
        return

    def sample_examples(examples, k=max_examples):
        if not examples:
            return []
        return list(examples)[:k]

    def build_prompt(keywords, examples):
        ex_block = "\n".join([f"- {e}" for e in sample_examples(examples)])
        kw_block = ", ".join(keywords[:12])
        return (
            "You are naming a topic cluster from customer feedback.\n"
            f"Keywords: {kw_block}\n\n"
            "Example texts:\n"
            f"{ex_block}\n\n"
            "Instructions:\n"
            "- Produce a short topic name (3–6 words).\n"
            "- Focus on the subject or theme.\n"
            "- Do not explain. Output only the topic name.\n\n"
            "Topic name:"
        )

    topic_names = {}

    for topic_id in topic_model.get_topics().keys():
        topic_id = int(topic_id)
        if topic_id == -1:
            topic_names[topic_id] = "Noise / Miscellaneous"
            continue

        keywords = [w for w, _ in (topic_model.get_topic(topic_id) or [])]
        reps = topic_model.get_representative_docs(topic_id) or []
        prompt = build_prompt(keywords, reps)

        inputs = tokenizer(prompt, return_tensors='pt', truncation=True, max_length=512)
        with torch.no_grad():
            out = model.generate(**inputs, max_new_tokens=12, do_sample=False)
        name = tokenizer.decode(out[0], skip_special_tokens=True).strip()
        if name:
            topic_names[topic_id] = name

    if topic_names:
        try:
            topic_model.set_topic_labels(topic_names)
        except Exception:
            # set_topic_labels can differ by BERTopic version
            pass


def _extract_topic_labels(topic_model: BERTopic) -> dict:
    """Best-effort extraction of topic_id -> label from BERTopic across versions."""
    labels = {}

    # 1) If we've used set_topic_labels with a dict, BERTopic may keep it internally.
    # There isn't a stable public attribute across versions, so we fall back to topic_info.
    try:
        info = topic_model.get_topic_info()
        # Common columns: Topic, Name, CustomName
        if "Topic" in info.columns:
            for _, row in info.iterrows():
                topic_id = int(row["Topic"])
                custom = None
                if "CustomName" in info.columns and row.get("CustomName") is not None:
                    custom = str(row.get("CustomName") or "").strip()
                name = str(row.get("Name") or "").strip() if "Name" in info.columns else ""
                final = custom or name
                if final:
                    labels[topic_id] = final
    except Exception:
        pass

    # Ensure noise label exists
    labels.setdefault(-1, "Noise / Miscellaneous")
    return labels


def _dedupe_topic_info_records(topic_info_records: list[dict]) -> list[dict]:
    """Reduce redundant columns in BERTopic topic_info output.

    Problem:
    - Depending on BERTopic version and whether labels are set, `Name` and `CustomName`
      can end up being identical, which makes the UI noisy.

    Strategy:
    - Keep `Topic`, `Count`.
    - Prefer returning a single friendly label in `topic_name`.
    - Drop `Name`/`CustomName` if they are duplicates (or if `topic_name` already holds the value).
    """
    if not isinstance(topic_info_records, list) or not topic_info_records:
        return topic_info_records

    cleaned = []
    for row in topic_info_records:
        if not isinstance(row, dict):
            cleaned.append(row)
            continue

        r = dict(row)

        # Normalize values
        name = str(r.get("Name") or "").strip() if "Name" in r else ""
        custom = str(r.get("CustomName") or "").strip() if "CustomName" in r else ""
        topic_name = str(r.get("topic_name") or "").strip() if "topic_name" in r else ""

        # If topic_name missing but one of Name/CustomName exists, populate it.
        if not topic_name:
            topic_name = custom or name
            if topic_name:
                r["topic_name"] = topic_name

        # If Name/CustomName are duplicates of each other or of topic_name, drop them.
        if name and topic_name and name == topic_name:
            r.pop("Name", None)
            name = ""
        if custom and topic_name and custom == topic_name:
            r.pop("CustomName", None)
            custom = ""
        if name and custom and name == custom:
            r.pop("CustomName", None)

        cleaned.append(r)

    return cleaned


def _is_small_eigsh_error(exc: Exception) -> bool:
    msg = str(exc)
    return (
        "Cannot use scipy.linalg.eigh for sparse A" in msg
        or "k >= N" in msg
        or "reduce k" in msg
    )


def _is_small_umap_error(exc: Exception) -> bool:
    """Detect common UMAP failures on tiny N (e.g., zero-size arrays in reductions)."""
    msg = str(exc)
    return (
        "zero-size array to reduction operation maximum" in msg
        or "graph.data" in msg
    )


def _compute_doc_points_2d(embeddings, topics, params: dict):
    """Compute true 2D coordinates for each document for plotting.

    Uses UMAP directly on embeddings. Returns list[dict] with x/y/topic/doc_index.
    For stability and to avoid small-N crashes, only call this for reasonably-sized datasets.

    Supported param shapes:
    - nested UMAP dict (preferred): {"n_neighbors":..., "min_dist":..., "metric":..., "random_state":...}
    - legacy flat keys: umap_n_neighbors, umap_min_dist, umap_metric, umap_random_state
    """
    import numpy as np

    try:
        import umap
    except Exception:
        return None

    n_docs = len(embeddings)
    if n_docs < 10:
        return None

    # Accept either nested or legacy flat shapes
    if params is None:
        params = {}

    if any(k in params for k in ("n_neighbors", "min_dist", "metric", "random_state")):
        n_neighbors = int(params.get('n_neighbors', 15))
        min_dist = float(params.get('min_dist', 0.0))
        metric = str(params.get('metric', 'cosine'))
        random_state = int(params.get('random_state', 42))
    else:
        n_neighbors = int(params.get('umap_n_neighbors', 15))
        min_dist = float(params.get('umap_min_dist', 0.0))
        metric = str(params.get('umap_metric', 'cosine'))
        random_state = int(params.get('umap_random_state', 42))

    n_neighbors = max(2, min(n_neighbors, n_docs - 1))

    reducer = umap.UMAP(
        n_components=2,
        n_neighbors=n_neighbors,
        min_dist=min_dist,
        metric=metric,
        random_state=random_state,
    )

    coords = reducer.fit_transform(embeddings)
    coords = np.asarray(coords)

    points = []
    for i in range(n_docs):
        points.append({
            'doc_index': i,
            'x': float(coords[i, 0]),
            'y': float(coords[i, 1]),
            'topic': int(topics[i]),
        })

    return points


def _truthy(v) -> bool:
    if v is None:
        return False
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return v != 0
    if isinstance(v, str):
        return v.strip().lower() in {"1", "true", "yes", "y", "on"}
    return bool(v)


def _normalize_params(params: dict) -> dict:
    """Normalize incoming params for backward compatibility and clean UX.

    Supported inputs:
    - New nested shapes:
        params["umap"] (dict)
        params["hdbscan"] (dict)
    - Legacy flat plotting-only keys (kept for older UI/backends):
        umap_n_neighbors, umap_min_dist, umap_metric, umap_random_state

    Toggle behavior:
    - If params["disable_umap"] is truthy => treat as no UMAP (both for internal BERTopic and plotting)
    - If params["disable_hdbscan"] is truthy => treat as no custom HDBSCAN
    """
    if not isinstance(params, dict):
        return {}

    p = dict(params)

    # Explicit disable toggles (UI-friendly)
    if _truthy(p.get("disable_umap")):
        p.pop("umap", None)
    if _truthy(p.get("disable_hdbscan")):
        p.pop("hdbscan", None)

    # Legacy -> nested UMAP mapping (only if user didn't already send `umap`)
    if "umap" not in p or p.get("umap") is None:
        legacy_keys = {
            "n_neighbors": p.get("umap_n_neighbors"),
            "min_dist": p.get("umap_min_dist"),
            "metric": p.get("umap_metric"),
            "random_state": p.get("umap_random_state"),
        }
        if any(v is not None and v != "" for v in legacy_keys.values()):
            # Only include keys that are explicitly provided
            umap_cfg = {k: v for k, v in legacy_keys.items() if v is not None and v != ""}
            p["umap"] = umap_cfg

    # If `umap` provided but not a dict, ignore it.
    if "umap" in p and p.get("umap") is not None and not isinstance(p.get("umap"), dict):
        p.pop("umap", None)

    if "hdbscan" in p and p.get("hdbscan") is not None and not isinstance(p.get("hdbscan"), dict):
        p.pop("hdbscan", None)

    return p


def _apply_sensible_defaults(texts: list[str], params: dict) -> dict:
    """Fill in sane defaults based on dataset size.

    Contract:
    - Only sets values if the user didn't explicitly provide them.
    - Aims to reduce over-fragmentation (too many tiny topics).
    - Keeps small-N behaviour stable.

    Heuristics (tunable later):
    - nr_topics ~ sqrt(N), clamped to [5, 12]
    - min_topic_size ~ N / (2 * nr_topics), with floor 10 and cap N-1
    - umap.n_neighbors default ~ min(15, max(5, sqrt(N)))
    """
    import math

    p = dict(params or {})
    n = len(texts)

    # Only apply if N is non-trivial.
    if n <= 0:
        return p

    # nr_topics
    if p.get("nr_topics") in (None, ""):
        if n < 40:
            # For small datasets, avoid forcing a target number of topics.
            # Let BERTopic determine clusters.
            p["nr_topics"] = None
        else:
            nr = int(math.sqrt(n))
            nr = max(5, min(12, nr))
            p["nr_topics"] = nr

    # min_topic_size
    if p.get("min_topic_size") in (None, ""):
        nr_effective = p.get("nr_topics")
        try:
            nr_effective = int(nr_effective) if nr_effective is not None else None
        except Exception:
            nr_effective = None

        if nr_effective:
            mts = max(10, n // (nr_effective * 2))
        else:
            # If we didn't pick nr_topics, still set a mild floor.
            mts = max(10, n // 20)  # ~5% of docs

        # Cap so it can't be >= N
        mts = min(mts, max(2, n - 1))
        p["min_topic_size"] = mts

    # UMAP defaults: if user didn't specify `umap` (or explicitly disabled it),
    # we still want plotting to use a reasonable neighbor count.
    try:
        if not _truthy(p.get("disable_umap")):
            umap_cfg = p.get("umap") if isinstance(p.get("umap"), dict) else None
            if umap_cfg is None:
                umap_cfg = {}
                p["umap"] = umap_cfg

            if umap_cfg.get("n_neighbors") in (None, ""):
                nn = int(math.sqrt(n))
                nn = max(5, min(15, nn))
                nn = min(nn, max(2, n - 1))
                umap_cfg["n_neighbors"] = nn

            if umap_cfg.get("min_dist") in (None, ""):
                umap_cfg["min_dist"] = 0.0

            if umap_cfg.get("metric") in (None, ""):
                umap_cfg["metric"] = "cosine"

            if umap_cfg.get("random_state") in (None, ""):
                umap_cfg["random_state"] = 42

            # Keep compatibility flat plotting keys aligned if they were missing.
            p.setdefault("umap_n_neighbors", umap_cfg.get("n_neighbors"))
            p.setdefault("umap_min_dist", umap_cfg.get("min_dist"))
            p.setdefault("umap_metric", umap_cfg.get("metric"))
            p.setdefault("umap_random_state", umap_cfg.get("random_state"))
    except Exception:
        pass

    # HDBSCAN defaults (only if user didn't specify them explicitly)
    try:
        if not _truthy(p.get("disable_hdbscan")):
            hdb = p.get("hdbscan") if isinstance(p.get("hdbscan"), dict) else None
            if hdb is None:
                hdb = {}
                p["hdbscan"] = hdb

            # Heuristic: min_cluster_size tracks min_topic_size (or mildly larger on big datasets)
            if hdb.get("min_cluster_size") in (None, ""):
                mts = p.get("min_topic_size")
                try:
                    mts = int(mts) if mts is not None else None
                except Exception:
                    mts = None

                base = mts if mts and mts >= 2 else max(10, n // 20)
                # Slightly increase strictness for large N
                if n >= 400:
                    base = int(base * 1.2)
                hdb["min_cluster_size"] = max(2, int(base))

            # min_samples: leaving None often works best; but for larger datasets,
            # setting it to ~half of min_cluster_size can reduce tiny clusters.
            if "min_samples" not in hdb:
                hdb["min_samples"] = None

            # prediction_data is useful for probabilities; default to True.
            if hdb.get("prediction_data") in (None, ""):
                hdb["prediction_data"] = True

            if hdb.get("metric") in (None, ""):
                hdb["metric"] = "euclidean"

            if hdb.get("cluster_selection_method") in (None, ""):
                hdb["cluster_selection_method"] = "eom"
    except Exception:
        pass

    return p


def _dedupe_strings_keep_order(items: list[str]) -> list[str]:
    seen = set()
    out = []
    for x in items or []:
        s = str(x).strip()
        if not s:
            continue
        key = s
        if key in seen:
            continue
        seen.add(key)
        out.append(s)
    return out


def run_bertopic(texts: list[str], params: dict) -> dict:
    params = _normalize_params(params or {})
    params = _apply_sensible_defaults(texts, params)

    embedding_model_name = params.get("embedding_model", "all-MiniLM-L6-v2")
    min_topic_size = params.get("min_topic_size", 10)
    nr_topics = params.get("nr_topics")

    n_docs = len(texts)

    # --- Very small dataset short-circuit ---
    # BERTopic's default UMAP + HDBSCAN pipeline can fail for tiny datasets (N=1..3)
    # with errors like "zero-size array to reduction operation maximum".
    # In these cases, returning a single-topic clustering is more useful than failing.
    if n_docs <= 3:
        include_text = bool(params.get("include_text_in_artifacts", False))
        max_chars = int(params.get("text_snippet_max_chars", 220))

        topic_labels = {0: "Topic_0", -1: "Noise / Miscellaneous"}
        assignments = [{"doc_index": i, "topic": 0, "probability": 1.0} for i in range(n_docs)]

        document_table = []
        for a in assignments:
            row = {
                "doc_index": a["doc_index"],
                "topic": 0,
                "topic_name": topic_labels[0],
                "probability": 1.0,
            }
            if include_text:
                txt = str(texts[a["doc_index"]])
                if max_chars and len(txt) > max_chars:
                    txt = txt[: max_chars - 1] + "…"
                row["text"] = txt
            document_table.append(row)

        return {
            "schema_version": 2,
            "topic_info": [{"Topic": 0, "Count": n_docs, "Name": "Topic_0", "topic_name": "Topic_0"}],
            "topic_labels": {str(k): v for k, v in topic_labels.items()},
            "assignments": assignments,
            "document_table": document_table,
            "note": "fallback_single_topic_small_dataset",
        }

    # Guardrails: Ensure min_topic_size is sane.
    try:
        min_topic_size = int(min_topic_size)
    except Exception:
        min_topic_size = 10

    if n_docs > 0 and min_topic_size >= n_docs:
        min_topic_size = 2

    zeroshot_topics = _normalize_zeroshot_topics(params.get("zeroshot_topics"))
    zeroshot_min_similarity = params.get("zeroshot_min_similarity", 0.3)

    # --- Optional clustering knobs (HDBSCAN) ---
    # These mirror your notebook and let the UI/backend tune clustering without editing code.
    # If omitted, BERTopic will use its defaults.
    hdbscan_params = params.get("hdbscan", {}) or {}

    try:
        import hdbscan  # type: ignore
    except Exception:
        hdbscan = None

    hdbscan_model = None
    if hdbscan is not None and isinstance(hdbscan_params, dict) and hdbscan_params:
        # Safe get + coercions (tolerate explicit nulls)
        mcs_raw = hdbscan_params.get("min_cluster_size")
        if mcs_raw is None or mcs_raw == "":
            min_cluster_size = max(2, min_topic_size)
        else:
            # Some UIs may send 0; treat it as invalid and fallback.
            mcs_val = int(mcs_raw)
            min_cluster_size = mcs_val if mcs_val >= 2 else max(2, min_topic_size)

        min_samples_raw = hdbscan_params.get("min_samples")
        if min_samples_raw is None or min_samples_raw == "":
            min_samples = None
        else:
            min_samples = int(min_samples_raw)
        metric = str(hdbscan_params.get("metric", "euclidean"))
        cluster_selection_method = str(hdbscan_params.get("cluster_selection_method", "eom"))

        # prediction_data=True allows membership probabilities and later prediction.
        prediction_data = bool(hdbscan_params.get("prediction_data", True))

        # Some params are optional; include only if provided
        extra_kwargs = {}
        if hdbscan_params.get("cluster_selection_epsilon") is not None:
            extra_kwargs["cluster_selection_epsilon"] = float(hdbscan_params["cluster_selection_epsilon"])
        if hdbscan_params.get("alpha") is not None:
            extra_kwargs["alpha"] = float(hdbscan_params["alpha"])

        hdbscan_model = hdbscan.HDBSCAN(
            min_cluster_size=min_cluster_size,
            min_samples=min_samples,
            metric=metric,
            cluster_selection_method=cluster_selection_method,
            prediction_data=prediction_data,
            **extra_kwargs,
        )

    # --- Optional dimensionality reduction knobs (UMAP) ---
    # If set, this affects BERTopic's internal UMAP reduction *and* our plotting coords.
    umap_params = params.get("umap", {}) or {}
    umap_model = None
    if isinstance(umap_params, dict) and umap_params:
        try:
            import umap  # type: ignore

            n_neighbors = int(umap_params.get("n_neighbors", 15))
            n_neighbors = max(2, min(n_neighbors, max(2, n_docs - 1)))
            umap_model = umap.UMAP(
                n_components=int(umap_params.get("n_components", 5)),
                n_neighbors=n_neighbors,
                min_dist=float(umap_params.get("min_dist", 0.0)),
                metric=str(umap_params.get("metric", "cosine")),
                random_state=int(umap_params.get("random_state", 42)),
            )
        except Exception:
            umap_model = None

    try:
        embedding_model = SentenceTransformer(embedding_model_name)
    except Exception as e:
        raise RuntimeError(
            "Failed to load embedding model '{name}'. "
            "Try switching to a smaller SentenceTransformer model such as 'all-MiniLM-L6-v2'. "
            "Original error: {err}".format(name=embedding_model_name, err=str(e))
        )

    topic_model = BERTopic(
        embedding_model=embedding_model,
        min_topic_size=min_topic_size,
        nr_topics=nr_topics,
        zeroshot_topic_list=zeroshot_topics,
        zeroshot_min_similarity=zeroshot_min_similarity,
        hdbscan_model=hdbscan_model,
        umap_model=umap_model,
    )

    # Optional: allow passing externally computed embeddings (advanced).
    embeddings_override = params.get('embeddings')

    try:
        if embeddings_override is not None:
            topics, probs = topic_model.fit_transform(texts, embeddings=embeddings_override)
        else:
            topics, probs = topic_model.fit_transform(texts)
    except Exception as e:
        # Common failure modes on small datasets.
        if (_is_small_eigsh_error(e) or _is_small_umap_error(e)) and n_docs > 0:
            topics = [0 for _ in range(n_docs)]
            probs = [1.0 for _ in range(n_docs)]
        else:
            raise

    # Compute true 2D coordinates for plotting (optional, safe-guarded)
    doc_points = None
    try:
        embeddings = embedding_model.encode(texts, show_progress_bar=False)
        # Use nested umap config when available
        umap_for_plot = params.get("umap") if isinstance(params.get("umap"), dict) else params
        doc_points = _compute_doc_points_2d(embeddings, topics, umap_for_plot)
    except Exception as e:
        # Don't fail the run just because plotting points couldn't be formed.
        doc_points = None
        # Attach a helpful note for the UI.
        params.setdefault('_plot_warning', str(e))

    # Optional: auto-label topics using a local HF model
    _auto_name_topics(topic_model, params)

    # Representative docs per topic (deduped)
    topic_representative_docs = {}
    try:
        for topic_id in topic_model.get_topics().keys():
            tid = int(topic_id)
            reps = topic_model.get_representative_docs(tid) or []
            topic_representative_docs[str(tid)] = _dedupe_strings_keep_order([str(r) for r in reps])[:5]
    except Exception:
        topic_representative_docs = {}

    try:
        topic_info = topic_model.get_topic_info()
    except Exception:
        topic_info = None

    if topic_info is None:
        topic_info_records = [{"Topic": 0, "Count": n_docs, "Name": "Topic_0", "topic_name": "Topic_0"}]
        topic_labels = {0: "Topic_0", -1: "Noise / Miscellaneous"}
    else:
        topic_labels = _extract_topic_labels(topic_model)
        try:
            if "Topic" in topic_info.columns:
                topic_info["topic_name"] = topic_info["Topic"].apply(lambda t: topic_labels.get(int(t), ""))
        except Exception:
            pass
        topic_info_records = topic_info.to_dict(orient="records")

    # Dedupe noisy label columns (Name/CustomName) before returning artifacts
    topic_info_records = _dedupe_topic_info_records(topic_info_records)

    assignments = [
        {
            "doc_index": i,
            "topic": int(t),
            "probability": float(probs[i]) if probs is not None else None,
        }
        for i, t in enumerate(topics)
    ]

    include_text = bool(params.get("include_text_in_artifacts", False))
    max_chars = int(params.get("text_snippet_max_chars", 220))

    document_table = []
    for a in assignments:
        topic_id = a["topic"]
        row = {
            "doc_index": a["doc_index"],
            "topic": topic_id,
            "topic_name": topic_labels.get(topic_id, ""),
            "probability": a["probability"],
        }
        if include_text:
            txt = texts[a["doc_index"]] if 0 <= a["doc_index"] < len(texts) else ""
            txt = str(txt)
            if max_chars and len(txt) > max_chars:
                txt = txt[: max_chars - 1] + "…"
            row["text"] = txt
        document_table.append(row)

    artifacts = {
        "schema_version": 2,
        "topic_info": topic_info_records,
        "topic_labels": {str(k): v for k, v in topic_labels.items()},
        "assignments": assignments,
        "document_table": document_table,
        "topic_representative_docs": topic_representative_docs,
    }

    if doc_points is not None:
        artifacts["doc_points"] = doc_points

    return artifacts
