import pytest


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def draft() -> dict[str, str]:
    return {
        "name": "delivery_update",
        "category": "UTILITY",
        "language": "en_US",
        "body": "Hello {{1}}, your order {{2}} is on its way.",
    }
