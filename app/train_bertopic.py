from bertopic import BERTopic
from sentence_transformers import SentenceTransformer
import pandas as pd


def run_bertopic(texts: list[str], params: dict) -> dict:
    embedding_model_name = params.get("embedding_model", "all-MiniLM-L6-v2")
    min_topic_size = params.get("min_topic_size", 10)
    nr_topics = params.get("nr_topics")

    zeroshot_topics = params.get("zeroshot_topics")
    zeroshot_min_similarity = params.get("zeroshot_min_similarity", 0.3)

    embedding_model = SentenceTransformer(embedding_model_name)

    topic_model = BERTopic(
        embedding_model=embedding_model,
        min_topic_size=min_topic_size,
        nr_topics=nr_topics,
        zeroshot_topic_list=zeroshot_topics,
        zeroshot_min_similarity=zeroshot_min_similarity,
    )

    topics, probs = topic_model.fit_transform(texts)

    topic_info = topic_model.get_topic_info()

    return {
        "topic_info": topic_info.to_dict(orient="records"),
        "assignments": [
            {"doc_index": i, "topic": t}
            for i, t in enumerate(topics)
        ],
    }
