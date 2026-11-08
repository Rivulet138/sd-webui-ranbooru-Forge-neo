import json
import os
import socket
import unittest
from dataclasses import replace
from unittest import mock

import requests

from scripts.natural_language import (
    BACKEND_OLLAMA,
    BACKEND_OPENAI,
    ENDPOINT_POLICY_PUBLIC_ONLY,
    CachedTagNaturalLanguageConverter,
    NaturalLanguageConfig,
    NaturalLanguageConversionError,
    _PinnedAddressAdapter,
    discover_models,
)


class Response:
    status_code = 200
    headers = {}

    def __init__(self, payload):
        self.payload = payload
        self.closed = False

    def iter_content(self, chunk_size):
        yield json.dumps(self.payload).encode()

    def raise_for_status(self):
        return None

    def close(self):
        self.closed = True


class Session(requests.Session):
    def __init__(self):
        super().__init__()
        self.calls = []
        self.response = Response({"data": [{"id": "alpha"}, {"id": "beta"}, {"id": "alpha"}]})

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.response

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return Response({"choices": [{"message": {"content": "Converted."}}]})


class NaturalLanguageTransportTests(unittest.TestCase):
    def setUp(self):
        self.session = Session()
        self.converter = CachedTagNaturalLanguageConverter(self.session)
        self.config = NaturalLanguageConfig(
            backend=BACKEND_OPENAI, endpoint="https://example.test/v1",
            model="alpha", proxy_mode="direct",
        )

    def test_openai_model_endpoints_and_response_cleanup(self):
        for suffix in ("", "/", "/chat/completions", "/responses", "/models"):
            with self.subTest(suffix=suffix):
                self.assertEqual(self.converter.discover_models(replace(
                    self.config, endpoint=self.config.endpoint + suffix,
                )), ["alpha", "beta"])
                url, kwargs = self.session.calls[-1]
                self.assertEqual(url, "https://example.test/v1/models")
                self.assertFalse(kwargs["allow_redirects"])
                self.assertTrue(kwargs["stream"])
                self.assertTrue(self.session.response.closed)

    def test_ollama_model_endpoints(self):
        self.session.response = Response({"models": [{"name": "llama:latest"}, {"model": "qwen:7b"}]})
        for suffix in ("", "/api", "/api/chat", "/api/generate", "/api/tags"):
            config = replace(self.config, backend=BACKEND_OLLAMA, endpoint="http://localhost:11434" + suffix)
            self.assertEqual(self.converter.discover_models(config), ["llama:latest", "qwen:7b"])
            self.assertEqual(self.session.calls[-1][0], "http://localhost:11434/api/tags")

    def test_proxy_policy_is_shared_by_conversion_and_discovery(self):
        for mode, expected in (("system", {"https": "http://system.test:8080"}), ("direct", {}),
                               ("custom", {"http": "http://custom.test:8080", "https": "http://custom.test:8080"})):
            with self.subTest(mode=mode), mock.patch(
                "requests.utils.get_environ_proxies", return_value={"https": "http://system.test:8080"}
            ):
                config = replace(self.config, proxy_mode=mode, proxy_url="http://custom.test:8080")
                self.converter.discover_models(config)
                self.converter.convert("1girl", config)
                for _, kwargs in self.session.calls[-2:]:
                    self.assertEqual(kwargs["proxies"], expected)
                self.assertFalse(self.session.trust_env)

    def test_system_proxy_bypasses_local_endpoints(self):
        with mock.patch("requests.utils.get_environ_proxies") as environ:
            for host in ("localhost", "127.0.0.1", "[::1]", "192.168.1.2"):
                self.converter.discover_models(replace(self.config, endpoint=f"http://{host}:8000/v1", proxy_mode="system"))
                self.assertEqual(self.session.calls[-1][1]["proxies"], {})
            environ.assert_not_called()

    def test_system_proxy_respects_environment_no_proxy(self):
        with mock.patch.dict(os.environ, {
            "HTTPS_PROXY": "http://proxy.test:7890", "NO_PROXY": "example.test",
        }, clear=True):
            self.converter.discover_models(replace(self.config, proxy_mode="system"))
            self.assertEqual(self.session.calls[-1][1]["proxies"], {})

    def test_direct_mode_clears_inherited_session_proxy(self):
        self.session.proxies = {"https": "http://stale.test:7890"}
        self.converter.discover_models(self.config)
        self.assertEqual(self.session.proxies, {})
        self.assertEqual(self.session.calls[-1][1]["proxies"], {})

    def test_custom_proxy_must_be_valid_and_never_falls_back(self):
        for proxy in ("", "localhost:7890", "ftp://proxy.test", "http://proxy.test:bad", "http://proxy.test/path"):
            with self.subTest(proxy=proxy), self.assertRaises(NaturalLanguageConversionError):
                self.converter.discover_models(replace(self.config, proxy_mode="custom", proxy_url=proxy))
        self.assertEqual(self.session.calls, [])

    def test_strict_policy_rejects_proxy_and_metadata(self):
        self.converter.resolver = lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443))]
        config = replace(self.config, endpoint_policy=ENDPOINT_POLICY_PUBLIC_ONLY, proxy_mode="custom", proxy_url="http://localhost:7890")
        with self.assertRaisesRegex(NaturalLanguageConversionError, "固定目标 IP"):
            self.converter.discover_models(config)
        with self.assertRaisesRegex(NaturalLanguageConversionError, "blocked"):
            self.converter.discover_models(replace(config, endpoint="http://169.254.169.254", proxy_mode="direct"))
        self.assertEqual(self.session.calls, [])

    def test_pinned_adapter_is_removed_when_policy_changes(self):
        with mock.patch("scripts.natural_language.requests.Session", return_value=self.session):
            converter = CachedTagNaturalLanguageConverter(resolver=lambda *a, **k: [
                (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443))
            ])
        converter.discover_models(replace(self.config, endpoint_policy=ENDPOINT_POLICY_PUBLIC_ONLY))
        self.assertIsInstance(self.session.get_adapter(self.config.endpoint), _PinnedAddressAdapter)
        converter.discover_models(self.config)
        self.assertNotIsInstance(self.session.get_adapter(self.config.endpoint), _PinnedAddressAdapter)

    def test_request_errors_do_not_expose_proxy_or_api_credentials(self):
        config = replace(self.config, api_key="secret-key", proxy_mode="custom", proxy_url="http://alice:password123@proxy.test:7890")
        for method, action in (("get", lambda: self.converter.discover_models(config)),
                               ("post", lambda: self.converter.convert("1girl", config))):
            with mock.patch.object(self.session, method, side_effect=requests.exceptions.ProxyError(
                f"Could not connect to {config.proxy_url}; key {config.api_key}"
            )):
                with self.assertRaises(NaturalLanguageConversionError) as caught:
                    action()
                self.assertNotIn("password123", str(caught.exception))
                self.assertNotIn("secret-key", str(caught.exception))

    def test_discovery_rejects_redirects_and_malformed_payload(self):
        self.session.response.status_code = 302
        with self.assertRaisesRegex(NaturalLanguageConversionError, "重定向"):
            self.converter.discover_models(self.config)
        self.assertTrue(self.session.response.closed)
        self.session.response = Response({"data": "bad"})
        with self.assertRaisesRegex(NaturalLanguageConversionError, "格式无效"):
            self.converter.discover_models(self.config)

    def test_public_discovery_helper_closes_owned_session(self):
        with mock.patch("scripts.natural_language.requests.Session", return_value=self.session), mock.patch.object(self.session, "close") as close:
            self.assertEqual(discover_models(self.config), ["alpha", "beta"])
            close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
