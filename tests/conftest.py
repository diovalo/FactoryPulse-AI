"""Require complete test coverage in the fully bootstrapped Compose job."""

import os


def pytest_sessionfinish(session, exitstatus):
    reporter = session.config.pluginmanager.getplugin("terminalreporter")
    if os.getenv("FACTORYPULSE_REQUIRE_ALL") == "1" and reporter and reporter.stats.get("skipped"):
        session.exitstatus = 1
