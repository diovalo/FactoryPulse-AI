"""Exercise the staged-file guard without touching real credentials."""

import unittest

from quality import SECRET, forbidden


class TestGuard(unittest.TestCase):
    def test_paths(self):
        for path in [
            "nested/.env.production",
            "secrets/db",
            "data/raw/archive",
            "key.pem",
            "frontend/.npmrc",
        ]:
            self.assertTrue(forbidden(path))
        self.assertFalse(forbidden(".env.example"))

    def test_patterns(self):
        for prefix in [b"APP_PASSWORD=", b"ghp_", b"postgresql+psycopg://user:"]:
            self.assertTrue(SECRET.search(prefix + b"x" * 40 + b"@localhost"))
        self.assertIsNone(SECRET.search(b"APP_PASSWORD=${APP_PASSWORD}"))


if __name__ == "__main__":
    unittest.main()
