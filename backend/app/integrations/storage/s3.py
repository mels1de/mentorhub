import asyncio
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import timedelta
from threading import Lock
from typing import TYPE_CHECKING

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import Settings
from app.integrations.exceptions import IntegrationError, IntegrationUnavailableError
from app.integrations.ports import ObjectPreview, PresignedUpload

if TYPE_CHECKING:
    from types_boto3_s3 import S3Client

CONNECT_TIMEOUT_SECONDS = 3
READ_TIMEOUT_SECONDS = 10
# Every copy gets a fresh key, so its content never changes.
CACHE_CONTROL = "private, max-age=31536000, immutable"


class S3ObjectStorage:
    """ObjectStorage over the S3 API. boto3 is synchronous, so calls run in a thread."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.bucket = settings.s3_bucket
        self._clients: dict[str, S3Client] = {}
        self._lock = Lock()

    async def presign_upload(
        self, key: str, *, content_type: str, content_length: int, expires_in: timedelta
    ) -> PresignedUpload:
        def presign() -> str:
            return self._public.generate_presigned_url(
                "put_object",
                Params={
                    "Bucket": self.bucket,
                    "Key": key,
                    "ContentType": content_type,
                    # Signed too, so storage rejects a body of any other size.
                    "ContentLength": content_length,
                },
                ExpiresIn=int(expires_in.total_seconds()),
            )

        url = await self._run(presign)
        return PresignedUpload(url=url, headers={"Content-Type": content_type})

    async def presign_download(self, key: str, *, expires_in: timedelta) -> str:
        def presign() -> str:
            return self._public.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.bucket, "Key": key},
                ExpiresIn=int(expires_in.total_seconds()),
            )

        return await self._run(presign)

    async def put(self, key: str, data: bytes, *, content_type: str) -> None:
        def put() -> None:
            self._internal.put_object(
                Bucket=self.bucket, Key=key, Body=data, ContentType=content_type
            )

        await self._run(put)

    async def preview(self, key: str, *, length: int) -> ObjectPreview | None:
        def preview() -> ObjectPreview | None:
            try:
                response = self._internal.get_object(
                    Bucket=self.bucket, Key=key, Range=f"bytes=0-{length - 1}"
                )
            except ClientError as exc:
                if _status(exc) == 404:
                    return None
                raise
            # "bytes 0-31/12345": the part after the slash is the full size.
            size = int(response["ContentRange"].rpartition("/")[2])
            with response["Body"] as body:
                return ObjectPreview(size=size, etag=response["ETag"], head=body.read())

        return await self._run(preview)

    async def copy(self, source: str, target: str, *, etag: str, content_type: str) -> bool:
        def copy() -> bool:
            try:
                self._internal.copy_object(
                    Bucket=self.bucket,
                    Key=target,
                    CopySource={"Bucket": self.bucket, "Key": source},
                    CopySourceIfMatch=etag,
                    MetadataDirective="REPLACE",
                    ContentType=content_type,
                    CacheControl=CACHE_CONTROL,
                )
            except ClientError as exc:
                if _status(exc) in (404, 412):
                    return False
                raise
            return True

        return await self._run(copy)

    async def delete(self, key: str) -> None:
        def delete() -> None:
            self._internal.delete_object(Bucket=self.bucket, Key=key)

        await self._run(delete)

    @property
    def _internal(self) -> S3Client:
        return self._client(self.settings.s3_endpoint_url)

    @property
    def _public(self) -> S3Client:
        # The signature covers the host, so URLs must be signed for the one browsers use.
        return self._client(self.settings.s3_public_endpoint_url or self.settings.s3_endpoint_url)

    def _client(self, endpoint_url: str) -> S3Client:
        # Clients are thread-safe and slow to create; creating them is not thread-safe.
        with self._lock:
            if endpoint_url not in self._clients:
                self._clients[endpoint_url] = boto3.session.Session().client(
                    "s3",
                    endpoint_url=endpoint_url,
                    aws_access_key_id=self.settings.s3_access_key,
                    aws_secret_access_key=self.settings.s3_secret_key.get_secret_value(),
                    region_name=self.settings.s3_region,
                    config=Config(
                        signature_version="s3v4",
                        s3={"addressing_style": "path"},
                        connect_timeout=CONNECT_TIMEOUT_SECONDS,
                        read_timeout=READ_TIMEOUT_SECONDS,
                        retries={"mode": "standard", "total_max_attempts": 2},
                        request_checksum_calculation="when_required",
                    ),
                )
            return self._clients[endpoint_url]

    @staticmethod
    async def _run[T](call: Callable[[], T]) -> T:
        with _translate_errors():
            return await asyncio.to_thread(call)


def _status(exc: ClientError) -> int:
    return exc.response["ResponseMetadata"]["HTTPStatusCode"]


@contextmanager
def _translate_errors() -> Iterator[None]:
    try:
        yield
    except ClientError as exc:
        if _status(exc) >= 500 or _status(exc) == 429:
            raise IntegrationUnavailableError("File storage is unavailable.") from exc
        raise IntegrationError("File storage rejected the request.") from exc
    except BotoCoreError as exc:
        raise IntegrationUnavailableError("File storage is unavailable.") from exc
