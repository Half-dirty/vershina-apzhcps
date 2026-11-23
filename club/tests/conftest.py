import pytest

@pytest.fixture(autouse=True)
def fast_test_hasher(settings):
    # Only tests use this fast hasher; the application keeps Django defaults.
    settings.PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']

