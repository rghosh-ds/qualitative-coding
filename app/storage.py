from google.cloud import storage
import uuid
import pandas as pd
import io

BUCKET_NAME = "qualitative-coder-datasets"


def upload_dataset_file(project_id: str, filename: str, data: bytes) -> tuple[str, str]:
    dataset_id = str(uuid.uuid4())

    client = storage.Client()
    bucket = client.bucket(BUCKET_NAME)

    blob_path = f"projects/{project_id}/datasets/{dataset_id}/{filename}"
    blob = bucket.blob(blob_path)

    blob.upload_from_string(data)

    return dataset_id, f"gs://{BUCKET_NAME}/{blob_path}"


def load_dataset_texts(gcs_path: str, text_column: str | None = "text"):
    client = storage.Client()
    bucket_name, blob_path = gcs_path.replace("gs://", "").split("/", 1)

    bucket = client.bucket(bucket_name)
    blob = bucket.blob(blob_path)

    data = blob.download_as_bytes()
    df = pd.read_csv(io.BytesIO(data))

    if df.shape[1] == 0:
        raise ValueError("CSV has no columns")

    # If caller passes a column name and it exists, use it.
    if text_column and text_column in df.columns:
        series = df[text_column]
    else:
        # Fallback: first column, regardless of its name.
        series = df.iloc[:, 0]

    return series.astype(str).tolist()


def delete_gcs_blob(gcs_path: str):
    """Delete a single GCS blob by its gs://bucket/path URI."""
    client = storage.Client()
    bucket_name, blob_path = gcs_path.replace("gs://", "").split("/", 1)
    bucket = client.bucket(bucket_name)
    blob = bucket.blob(blob_path)
    blob.delete()
