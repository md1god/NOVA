import unittest

from nova.web_services import DbAdapter, HttpRoute, ServiceSpec, WebSocketEndpoint


class WebServicesTests(unittest.TestCase):
    def test_validate_service(self):
        s = ServiceSpec(
            name="demo",
            routes=(HttpRoute("GET", "/health", "health"),),
            websockets=(WebSocketEndpoint("/ws", "events"),),
            databases=(DbAdapter("main", "sqlite"),),
        )
        s.validate()

    def test_invalid(self):
        with self.assertRaises(ValueError):
            ServiceSpec("x", routes=(HttpRoute("NOPE", "/", "h"),)).validate()


if __name__ == "__main__":
    unittest.main()
