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

    Params supported:
    - umap_n_neighbors (default 15)
    - umap_min_dist (default 0.0)
    - umap_metric (default 'cosine')
    - umap_random_state (default 42)
    """
    import numpy as np

    try:
        import umap
    except Exception:
        return None

    n_docs = len(embeddings)
    if n_docs < 10:
        return None

    n_neighbors = int(params.get('umap_n_neighbors', 15))
    n_neighbors = max(2, min(n_neighbors, n_docs - 1))

    reducer = umap.UMAP(
        n_components=2,
        n_neighbors=n_neighbors,
        min_dist=float(params.get('umap_min_dist', 0.0)),
        metric=str(params.get('umap_metric', 'cosine')),
        random_state=int(params.get('umap_random_state', 42)),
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


def run_bertopic(texts: list[str], params: dict) -> dict:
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
        doc_points = _compute_doc_points_2d(embeddings, topics, params)
    except Exception as e:
        # Don't fail the run just because plotting points couldn't be formed.
        doc_points = None
        # Attach a helpful note for the UI.
        params.setdefault('_plot_warning', str(e))

    # Optional: auto-label topics using a local HF model
    _auto_name_topics(topic_model, params)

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
    }

    if doc_points is not None:
        artifacts["doc_points"] = doc_points

    return artifacts
