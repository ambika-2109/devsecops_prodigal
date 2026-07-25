import unittest

from server import get_response_for_path


class ServerSmokeTests(unittest.TestCase):
    def test_root_path_returns_ok(self):
        self.assertEqual(get_response_for_path("/"), "ok")

    def test_health_path_returns_healthy(self):
        self.assertEqual(get_response_for_path("/health"), "healthy")


if __name__ == "__main__":
    unittest.main()
