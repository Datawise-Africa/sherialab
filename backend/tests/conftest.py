import importlib.util
import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.testing")


if importlib.util.find_spec("pytest_django") is None:
    import django
    from django.test.runner import DiscoverRunner
    from django.test.utils import setup_test_environment, teardown_test_environment

    _runner = None
    _db_config = None

    def pytest_configure():
        global _runner, _db_config

        django.setup()
        setup_test_environment()
        _runner = DiscoverRunner(verbosity=0, interactive=False)
        _db_config = _runner.setup_databases()

    def pytest_unconfigure(config):
        if _runner is not None and _db_config is not None:
            _runner.teardown_databases(_db_config)
        teardown_test_environment()
