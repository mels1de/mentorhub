from app.integrations.ports import (
    CaptchaVerifier,
    EmailSender,
    EmbeddingClient,
    Geocoder,
    LLMClient,
    ObjectStorage,
)
from tests.fakes import (
    FakeCaptcha,
    FakeEmailSender,
    FakeEmbeddings,
    FakeGeocoder,
    FakeLLM,
    FakeStorage,
)

# Checked by mypy: a fake that drifts from its port fails type-checking here.
storage: ObjectStorage = FakeStorage()
email: EmailSender = FakeEmailSender()
captcha: CaptchaVerifier = FakeCaptcha()
geocoder: Geocoder = FakeGeocoder()
llm: LLMClient = FakeLLM()
embeddings: EmbeddingClient = FakeEmbeddings()
