
import os
import pytest


@pytest.fixture
def user_a_token():
    token = os.getenv("TWIGGY_TEST_USER_A_TOKEN")
    if not token:
        pytest.fail("TWIGGY_TEST_USER_A_TOKEN environment variable is missing")
    return token


@pytest.fixture
def user_b_token():
    token = os.getenv("TWIGGY_TEST_USER_B_TOKEN")
    if not token:
        pytest.fail("TWIGGY_TEST_USER_B_TOKEN environment variable is missing")
    return token
