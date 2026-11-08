import json
import unittest

from scripts.natural_language import (
    ANIMA_SYSTEM_PROMPT,
    BACKEND_OPENAI,
    CachedTagNaturalLanguageConverter,
    KREA2_SYSTEM_PROMPT,
    NaturalLanguageConfig,
    PRESET_ANIMA,
    PRESET_CHOICES,
    PRESET_KREA2,
)


class _Response:
    status_code = 200
    headers = {}

    def __init__(self, content):
        self.body = json.dumps({"choices": [{"message": {"content": content}}]}).encode()

    def raise_for_status(self):
        return None

    def iter_content(self, chunk_size):
        yield self.body

    def close(self):
        return None


class _Session:
    def __init__(self):
        self.calls = []

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return _Response("converted prompt")


class NaturalLanguagePresetTests(unittest.TestCase):
    def test_anima_preset_is_available_and_has_model_specific_contract(self):
        self.assertEqual(PRESET_CHOICES, [PRESET_KREA2, PRESET_ANIMA])
        self.assertIn("Danbooru-first", ANIMA_SYSTEM_PROMPT)
        self.assertIn("Base or Turbo", ANIMA_SYSTEM_PROMPT)
        self.assertIn("Anima-Aesthetic", ANIMA_SYSTEM_PROMPT)
        self.assertIn("score tags", ANIMA_SYSTEM_PROMPT)

    def test_anima_preset_is_sent_to_openai_compatible_provider(self):
        session = _Session()
        converter = CachedTagNaturalLanguageConverter(session)
        converter.convert(
            "1girl, blue_hair, school_uniform",
            NaturalLanguageConfig(
                backend=BACKEND_OPENAI,
                endpoint="https://example.test/v1",
                model="anima-prompt-model",
                preset=PRESET_ANIMA,
            ),
        )
        system_prompt = session.calls[0][1]["json"]["messages"][0]["content"]
        self.assertEqual(system_prompt, ANIMA_SYSTEM_PROMPT)
        self.assertNotEqual(system_prompt, KREA2_SYSTEM_PROMPT)

    def test_unknown_preset_keeps_legacy_default(self):
        session = _Session()
        converter = CachedTagNaturalLanguageConverter(session)
        converter.convert(
            "1girl",
            NaturalLanguageConfig(
                backend=BACKEND_OPENAI,
                endpoint="https://example.test/v1",
                model="test-model",
                preset="removed preset",
            ),
        )
        self.assertEqual(
            session.calls[0][1]["json"]["messages"][0]["content"],
            KREA2_SYSTEM_PROMPT,
        )


if __name__ == "__main__":
    unittest.main()
