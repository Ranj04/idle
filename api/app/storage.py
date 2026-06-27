"""S3-compatible object storage (MinIO in dev). Photos live in a private bucket
and are only ever reachable through short-lived presigned URLs.

These functions are synchronous (boto3); call them via run_in_threadpool from
async endpoints.
"""

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from app.config import settings

_client = None
_signing_client = None
_bucket_ready = False

_S3_CONFIG = Config(signature_version="s3v4", s3={"addressing_style": "path"})


def _build_client(endpoint_url: str):
    return boto3.client(
        "s3",
        endpoint_url=endpoint_url,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name="us-east-1",
        # Path-style + sigv4 so presigned URLs work against MinIO.
        config=_S3_CONFIG,
    )


def _get_client():
    global _client
    if _client is None:
        _client = _build_client(settings.s3_endpoint_url)
    return _client


def _get_signing_client():
    """Client whose endpoint matches what the device will fetch (split-horizon)."""
    global _signing_client
    if _signing_client is None:
        _signing_client = _build_client(settings.s3_signing_endpoint)
    return _signing_client


def _ensure_bucket() -> None:
    global _bucket_ready
    if _bucket_ready:
        return
    client = _get_client()
    try:
        client.head_bucket(Bucket=settings.s3_bucket)
    except ClientError:
        client.create_bucket(Bucket=settings.s3_bucket)
    _bucket_ready = True


def put_object(key: str, data: bytes, content_type: str) -> None:
    _ensure_bucket()
    _get_client().put_object(
        Bucket=settings.s3_bucket, Key=key, Body=data, ContentType=content_type
    )


def presigned_get_url(key: str, expires_in: int) -> str:
    return _get_signing_client().generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.s3_bucket, "Key": key},
        ExpiresIn=expires_in,
    )
