import base64
import json

import pytest

from app.services.identity import parse_service_account

SERVICE_ACCOUNT = {"type": "service_account", "project_id": "prayerpath", "private_key": "x"}


def test_parse_service_account_accepts_raw_json():
    assert parse_service_account(json.dumps(SERVICE_ACCOUNT)) == SERVICE_ACCOUNT


def test_parse_service_account_accepts_base64_encoded_json():
    encoded = base64.b64encode(json.dumps(SERVICE_ACCOUNT).encode()).decode()
    assert parse_service_account(encoded) == SERVICE_ACCOUNT


def test_parse_service_account_rejects_garbage():
    with pytest.raises(ValueError):
        parse_service_account("not json and not base64 !!!")
