import uuid
from collections.abc import AsyncIterator
from datetime import timedelta
from urllib.parse import urlsplit

import httpx
import pytest
from botocore.exceptions import EndpointConnectionError

from app.core.config import Settings
from app.integrations.exceptions import IntegrationError, IntegrationUnavailableError
from app.integrations.ports import ObjectStorage
from app.integrations.storage.s3 import S3ObjectStorage
from tests.conftest import skip_unless_ci

TEST_BUCKET = "mentorhub-test"
MINUTE = timedelta(minutes=1)


@pytest.fixture
async def s3(settings: Settings) -> S3ObjectStorage:
    storage = S3ObjectStorage(settings.model_copy(update={"s3_bucket": TEST_BUCKET}))
    client = storage._internal
    try:
        if TEST_BUCKET not in {b["Name"] for b in client.list_buckets()["Buckets"]}:
            client.create_bucket(Bucket=TEST_BUCKET)
    except EndpointConnectionError as exc:
        skip_unless_ci(f"storage unavailable: {exc}")
    return storage


@pytest.fixture
async def key(s3: S3ObjectStorage) -> AsyncIterator[str]:
    key = f"tests/{uuid.uuid4()}"
    yield key
    await s3.delete(key)
    await s3.delete(f"{key}-copy")


def test_adapter_matches_the_port(settings: Settings) -> None:
    storage: ObjectStorage = S3ObjectStorage(settings)
    assert storage


async def test_urls_are_signed_for_the_public_host(settings: Settings) -> None:
    public = settings.model_copy(update={"s3_public_endpoint_url": "https://files.example.com"})

    url = await S3ObjectStorage(public).presign_download("a/b", expires_in=MINUTE)

    assert urlsplit(url).netloc == "files.example.com"
    assert "X-Amz-Expires=60" in url


async def test_unreachable_storage_is_unavailable(settings: Settings) -> None:
    down = settings.model_copy(update={"s3_endpoint_url": "http://localhost:1"})

    with pytest.raises(IntegrationUnavailableError):
        await S3ObjectStorage(down).put("a", b"x", content_type="text/plain")


@pytest.mark.integration
async def test_presigned_upload_accepts_only_the_signed_size_and_type(
    s3: S3ObjectStorage, key: str
) -> None:
    upload = await s3.presign_upload(
        key, content_type="image/png", content_length=4, expires_in=MINUTE
    )

    async with httpx.AsyncClient() as http:
        too_big = await http.put(upload.url, content=b"12345", headers=upload.headers)
        html = await http.put(upload.url, content=b"1234", headers={"Content-Type": "text/html"})
        ok = await http.put(upload.url, content=b"1234", headers=upload.headers)
        download = await http.get(await s3.presign_download(key, expires_in=MINUTE))

    assert (too_big.status_code, html.status_code, ok.status_code) == (403, 403, 200)
    assert download.content == b"1234"
    assert download.headers["content-type"] == "image/png"


@pytest.mark.integration
async def test_preview_and_copy_of_the_previewed_version(s3: S3ObjectStorage, key: str) -> None:
    await s3.put(key, b"0123456789", content_type="text/plain")
    preview = await s3.preview(key, length=4)

    assert preview is not None
    assert (preview.size, preview.head) == (10, b"0123")
    assert await s3.copy(key, f"{key}-copy", etag=preview.etag, content_type="image/png")

    await s3.put(key, b"changed", content_type="text/plain")
    assert not await s3.copy(key, f"{key}-copy", etag=preview.etag, content_type="image/png")


@pytest.mark.integration
async def test_missing_object(s3: S3ObjectStorage, key: str) -> None:
    assert await s3.preview(key, length=4) is None
    assert not await s3.copy(key, f"{key}-copy", etag='"x"', content_type="image/png")


@pytest.mark.integration
async def test_wrong_credentials_are_an_integration_error(
    s3: S3ObjectStorage, settings: Settings
) -> None:
    wrong = S3ObjectStorage(settings.model_copy(update={"s3_access_key": "nobody"}))

    with pytest.raises(IntegrationError) as error:
        await wrong.preview("a", length=1)
    assert not isinstance(error.value, IntegrationUnavailableError)
