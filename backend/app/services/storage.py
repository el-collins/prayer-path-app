from pathlib import Path
from typing import Annotated, Any, Protocol
from urllib.parse import quote

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import Depends

from app.core.config import Settings, get_settings


class StorageUnavailable(Exception):
    pass


class InvalidUpload(Exception):
    pass


class DocumentStorage(Protocol):
    def download_file(self, key: str, target: Path, max_bytes: int) -> None: ...
    def upload_url(self, key: str, size: int) -> str: ...
    def promote_pdf(self, staging: str, destination: str, size: int) -> None: ...
    def download_url(self, key: str, filename: str) -> str: ...
    def upload_bytes(self, key: str, data: bytes, content_type: str) -> None: ...


class R2Storage:
    def __init__(self, client: Any, bucket: str):
        self.client = client
        self.bucket = bucket

    def download_file(self, key: str, target: Path, max_bytes: int) -> None:
        try:
            response = self.client.get_object(Bucket=self.bucket, Key=key)
            stream = response["Body"]
            try:
                if response["ContentLength"] > max_bytes:
                    raise InvalidUpload("Source PDF exceeds the processing size limit.")
                total = 0
                with target.open("wb") as output:
                    while chunk := stream.read(1024 * 1024):
                        total += len(chunk)
                        if total > max_bytes:
                            raise InvalidUpload("Source PDF exceeds the processing size limit.")
                        output.write(chunk)
            finally:
                stream.close()
        except (BotoCoreError, ClientError, OSError):
            raise StorageUnavailable from None

    def upload_url(self, key: str, size: int) -> str:
        try:
            return str(
                self.client.generate_presigned_url(
                    "put_object",
                    Params={
                        "Bucket": self.bucket,
                        "Key": key,
                        "ContentType": "application/pdf",
                        "ContentLength": size,
                    },
                    ExpiresIn=600,
                )
            )
        except (BotoCoreError, ClientError):
            raise StorageUnavailable from None

    def promote_pdf(self, staging: str, destination: str, size: int) -> None:
        try:
            metadata = self.client.head_object(Bucket=self.bucket, Key=staging)
            if (
                metadata["ContentLength"] != size
                or metadata.get("ContentType") != "application/pdf"
            ):
                raise InvalidUpload("The uploaded file size or content type does not match.")
            etag = metadata["ETag"]
            response = self.client.get_object(
                Bucket=self.bucket,
                Key=staging,
                Range="bytes=0-4",
                IfMatch=etag,
            )
            stream = response["Body"]
            try:
                if stream.read(5) != b"%PDF-":
                    raise InvalidUpload("The file does not have a PDF header.")
            finally:
                stream.close()
            # Only staging is writable with the upload URL. Freeze a verified version
            # into the private original key, even if the PUT URL is reused later.
            self.client.copy_object(
                Bucket=self.bucket,
                Key=destination,
                CopySource={"Bucket": self.bucket, "Key": staging},
                CopySourceIfMatch=etag,
                MetadataDirective="REPLACE",
                ContentType="application/pdf",
                CacheControl="private, no-store",
            )
        except ClientError as error:
            code = error.response.get("Error", {}).get("Code")
            if code in {
                "404",
                "NoSuchKey",
                "NotFound",
                "PreconditionFailed",
                "412",
                "InvalidRange",
                "416",
            }:
                raise InvalidUpload(
                    "The upload is missing or changed. Upload the PDF again."
                ) from None
            raise StorageUnavailable from None
        except BotoCoreError:
            raise StorageUnavailable from None

    def upload_bytes(self, key: str, data: bytes, content_type: str) -> None:
        try:
            self.client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
                CacheControl="private, no-store",
            )
        except (BotoCoreError, ClientError):
            raise StorageUnavailable from None

    def download_url(self, key: str, filename: str) -> str:
        try:
            return str(
                self.client.generate_presigned_url(
                    "get_object",
                    Params={
                        "Bucket": self.bucket,
                        "Key": key,
                        "ResponseContentDisposition": "attachment; filename*=UTF-8''"
                        + quote(filename, safe=""),
                        "ResponseCacheControl": "private, no-store",
                    },
                    ExpiresIn=60,
                )
            )
        except (BotoCoreError, ClientError):
            raise StorageUnavailable from None


def get_document_storage(settings: Annotated[Settings, Depends(get_settings)]) -> DocumentStorage:
    endpoint = (
        settings.r2_endpoint_url or f"https://{settings.r2_account_id}.r2.cloudflarestorage.com"
    )
    if not (
        settings.r2_bucket_name
        and settings.r2_access_key_id.get_secret_value()
        and settings.r2_secret_access_key.get_secret_value()
        and (settings.r2_endpoint_url or settings.r2_account_id)
    ):
        raise StorageUnavailable
    if not endpoint.startswith("https://"):
        raise StorageUnavailable
    try:
        client = boto3.client(
            "s3",
            endpoint_url=endpoint,
            region_name="auto",
            aws_access_key_id=settings.r2_access_key_id.get_secret_value(),
            aws_secret_access_key=settings.r2_secret_access_key.get_secret_value(),
            config=Config(
                signature_version="s3v4",
                connect_timeout=5,
                read_timeout=10,
                retries={"max_attempts": 1},
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
            ),
        )
        return R2Storage(client, settings.r2_bucket_name)
    except (BotoCoreError, ValueError):
        raise StorageUnavailable from None


Storage = Annotated[DocumentStorage, Depends(get_document_storage)]
