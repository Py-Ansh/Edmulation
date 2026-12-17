"""Phase 4 tests: examples verification, retrieval, search provider, and visual playground."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from LLM.libraries import inject_security_and_libraries
from LLM.main import app
from LLM.research.search import (
    DuckDuckGoWikipediaSearchProvider,
    NoOpSearchProvider,
    get_search_provider,
)
from LLM.research.stage1 import run_stage1
from LLM.retrieval import load_examples, retrieve_closest_examples
from LLM.schemas import KnowledgeBrief, Stage2Output
from LLM.stage2 import run_stage2
from LLM.tests.test_phase1 import FakeLLMClient, _valid_brief_dict
from LLM.tests.test_phase2 import _valid_stage2_html
from LLM.validator import PlaywrightValidator


class Phase4Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.validator = PlaywrightValidator(wait_ms=500)

    def test_all_three_examples_validate_schemas_and_pass_playwright(self) -> None:
        examples = load_examples()
        self.assertEqual(len(examples), 3)
        filenames = {ex.filename for ex in examples}
        self.assertEqual(
            filenames,
            {"simple_pendulum.json", "projectile_motion.json", "acid_base_titration.json"},
        )

        # Confirm all 3 user-updated examples validate cleanly and pass Playwright.
        for ex in examples:
            KnowledgeBrief.model_validate(ex.brief)
            Stage2Output.model_validate(ex.output)
            final_html, chosen = inject_security_and_libraries(
                ex.output["html"], ex.output["libraries"]
            )
            res = self.validator.validate(final_html, chosen)
            self.assertTrue(
                res.ok,
                f"Example {ex.filename} failed Playwright validation: {res.errors}",
            )

    def test_retrieval_returns_two_closest_and_supports_drop_in_files(self) -> None:
        chem_hits = retrieve_closest_examples("acid base pH titration neutralization", k=2)
        self.assertEqual(len(chem_hits), 2)
        self.assertEqual(chem_hits[0].filename, "acid_base_titration.json")

        proj_hits = retrieve_closest_examples("projectile launch parabola bounce", k=2)
        self.assertEqual(len(proj_hits), 2)
        self.assertEqual(proj_hits[0].filename, "projectile_motion.json")

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            for src in Path(load_examples()[0].filename).parent.glob("*.json"):
                pass
            # Copy one existing example + drop in a brand new optics file.
            pendulum = load_examples()[2]
            (tmp / "pendulum.json").write_text(
                json.dumps(
                    {
                        "topic": pendulum.topic,
                        "keywords": list(pendulum.keywords),
                        "brief": pendulum.brief,
                        "output": pendulum.output,
                    }
                ),
                encoding="utf-8",
            )
            (tmp / "snells_law.json").write_text(
                json.dumps(
                    {
                        "topic": "Snell's Law Optics",
                        "keywords": ["optics", "refraction", "snell", "light", "prism"],
                        "brief": {"summary": "Light bending across refractive index boundary", "core_theory": "n1 sin(theta1) = n2 sin(theta2)"},
                        "output": {"libraries": ["katex"]},
                    }
                ),
                encoding="utf-8",
            )
            hits = retrieve_closest_examples("optics refraction snell", k=2, examples_dir=tmp)
            self.assertEqual(hits[0].filename, "snells_law.json")

    def test_stage1_and_stage2_prompt_flow_without_external_examples(self) -> None:
        fake = FakeLLMClient([json.dumps(_valid_brief_dict()), _valid_stage2_html()])
        s1 = run_stage1("pendulum oscillation", client=fake)
        self.assertIn("===BRIEF_JSON===", fake.calls[0]["system"])
        self.assertIn("===DETAILED_PROMPT===", fake.calls[0]["system"])

        run_stage2(brief=s1.brief, client=fake)
        stage2_prompt = fake.calls[1]["messages"][0]["content"]
        # Stage 2 consumes Stage 1's detailed_prompt directly with zero external example HTML.
        self.assertIn("# Build a Complete Simple Pendulum Simulator", stage2_prompt)
        self.assertNotIn("Projectile Motion Lab", stage2_prompt)
        self.assertNotIn("Acid-Base Titration Lab", stage2_prompt)

    def test_search_provider_disabled_by_default_and_pluggable(self) -> None:
        with patch.dict(os.environ, {"ENABLE_WEB_SEARCH": "false"}, clear=False):
            self.assertIsInstance(get_search_provider(), NoOpSearchProvider)

        with patch.dict(os.environ, {"ENABLE_WEB_SEARCH": "true"}, clear=False):
            provider = get_search_provider()
            self.assertIsInstance(provider, DuckDuckGoWikipediaSearchProvider)

        # Verify deduplication and resilient error handling.
        provider = DuckDuckGoWikipediaSearchProvider()
        with patch.object(
            provider,
            "_search_wikipedia",
            return_value=[
                type("R", (), {"title": "W", "url": "https://en.wikipedia.org/wiki/Pendulum", "snippet": "Wiki snippet"})()
            ],
        ), patch.object(
            provider,
            "_search_duckduckgo",
            return_value=[
                type("R", (), {"title": "W dup", "url": "https://en.wikipedia.org/wiki/Pendulum", "snippet": "Dup"})(),
                type("R", (), {"title": "DDG", "url": "https://example.org/pendulum", "snippet": "DDG snippet"})(),
            ],
        ):
            results = provider.search("pendulum", max_results=5)
            self.assertEqual(len(results), 2)
            self.assertEqual(results[0].title, "W")
            self.assertEqual(results[1].title, "DDG")

    def test_playground_page_served_with_safe_iframe_sandbox(self) -> None:
        client = TestClient(app)
        res = client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn("text/html", res.headers["content-type"])
        self.assertIn('sandbox="allow-scripts"', res.text)
        self.assertNotIn("allow-same-origin", res.text)
        self.assertIn("/research", res.text)
        self.assertIn("/generate", res.text)

    def test_gemma_client_retries_transient_503_and_falls_back(self) -> None:
        from LLM.client import GemmaClient

        calls: list[str] = []

        class FakeModels:
            def generate_content(self, *, model, contents, config):
                calls.append(model)
                if model == "gemma-4-31b-it":
                    raise RuntimeError("503 UNAVAILABLE: This model is currently experiencing high demand.")
                return type("Resp", (), {"text": '{"ok": true}'})()

        client = GemmaClient(
            api_key="test-key",
            model="gemma-4-31b-it",
            fallback_models=("gemma-4-26b-a4b-it",),
            max_retries=2,
        )
        client._client = type("FakeGenAI", (), {"models": FakeModels()})()

        with patch("LLM.client.time.sleep"):
            out = client.generate("sys", [{"role": "user", "content": "hi"}], temperature=0.3)

        self.assertEqual(out, '{"ok": true}')
        self.assertEqual(calls, ["gemma-4-31b-it", "gemma-4-31b-it", "gemma-4-26b-a4b-it"])

    def test_gemini_client_sets_high_thinking_config(self) -> None:
        from LLM.client import GemmaClient

        seen_configs = []

        class FakeModels:
            def generate_content(self, *, model, contents, config):
                seen_configs.append((model, getattr(config, "thinking_config", None)))
                return type("Resp", (), {"text": "ok"})()

        gemini_client = GemmaClient(
            api_key="test-key",
            model="gemini-3.5-flash-lite",
            fallback_models=(),
            thinking_level="HIGH",
        )
        gemini_client._client = type("FakeGenAI", (), {"models": FakeModels()})()
        gemini_client.generate("sys", [{"role": "user", "content": "hi"}], temperature=0.3)

        gemma_client = GemmaClient(
            api_key="test-key",
            model="gemma-4-31b-it",
            fallback_models=(),
            thinking_level="HIGH",
        )
        gemma_client._client = type("FakeGenAI", (), {"models": FakeModels()})()
        gemma_client.generate("sys", [{"role": "user", "content": "hi"}], temperature=0.3)

        self.assertEqual(seen_configs[0][0], "gemini-3.5-flash-lite")
        self.assertIsNotNone(seen_configs[0][1])
        self.assertEqual(str(seen_configs[0][1].thinking_level).split(".")[-1].upper(), "HIGH")
        self.assertEqual(seen_configs[1][0], "gemma-4-31b-it")
        self.assertIsNone(seen_configs[1][1])

    def test_config_loads_four_api_keys_and_good_models_first(self) -> None:
        from LLM.config import get_settings

        env = {
            "GEMINI_API_KEY": "key-alpha",
            "GEMINI_API_KEY_2": "key-beta",
            "GEMINI_API_KEY_3": "key-gamma",
            "GEMINI_API_KEY_4": "key-delta",
        }
        with patch.dict(os.environ, env, clear=True):
            settings = get_settings()

        self.assertEqual(
            settings.gemini_api_keys,
            ("key-alpha", "key-beta", "key-gamma", "key-delta"),
        )
        self.assertEqual(settings.model_name, "gemini-4-hydrogen")
        self.assertEqual(
            settings.fallback_models,
            ("gemini-3.6-flash", "gemini-3.8-flash", "gemini-3.5-flash-lite"),
        )

    def test_client_rotates_all_keys_on_good_model_before_falling_back_to_flash_lite(self) -> None:
        from LLM.client import GemmaClient

        attempts: list[tuple[str, str]] = []

        class MockModels:
            def __init__(self, key_label: str) -> None:
                self.key_label = key_label

            def generate_content(self, *, model, contents, config):
                attempts.append((model, self.key_label))
                if model == "gemini-4-hydrogen" and self.key_label == "k1":
                    raise RuntimeError("503 UNAVAILABLE: high demand")
                if model == "gemini-4-hydrogen" and self.key_label == "k2":
                    return type("Resp", (), {"text": "hydrogen-k2-ok"})()
                raise RuntimeError("unexpected model fallback")

        client = GemmaClient(
            api_keys=("k1", "k2", "k3", "k4"),
            model="gemini-4-hydrogen",
            fallback_models=("gemini-3.6-flash", "gemini-3.8-flash", "gemini-3.5-flash-lite"),
            max_retries=1,
        )
        client._clients_by_key = {
            k: type("MockGenAI", (), {"models": MockModels(k)})()
            for k in ("k1", "k2", "k3", "k4")
        }

        out = client.generate("sys", [{"role": "user", "content": "hi"}], temperature=0.3)
        self.assertEqual(out, "hydrogen-k2-ok")
        self.assertEqual(
            attempts,
            [("gemini-4-hydrogen", "k1"), ("gemini-4-hydrogen", "k2")],
        )

        # Also prove flash-lite runs ONLY after good models fail across all configured keys.
        full_trace: list[tuple[str, str]] = []

        class EscalatingModels:
            def __init__(self, key_label: str) -> None:
                self.key_label = key_label

            def generate_content(self, *, model, contents, config):
                full_trace.append((model, self.key_label))
                if model != "gemini-3.5-flash-lite":
                    raise RuntimeError("429 RESOURCE_EXHAUSTED: busy")
                return type("Resp", (), {"text": f"lite-{self.key_label}"})()

        client2 = GemmaClient(
            api_keys=("k1", "k2"),
            model="gemini-4-hydrogen",
            fallback_models=("gemini-3.6-flash", "gemini-3.8-flash", "gemini-3.5-flash-lite"),
            max_retries=1,
        )
        client2._clients_by_key = {
            k: type("MockGenAI", (), {"models": EscalatingModels(k)})()
            for k in ("k1", "k2")
        }
        out2 = client2.generate("sys", [{"role": "user", "content": "hi"}], temperature=0.3)
        self.assertEqual(out2, "lite-k1")
        self.assertEqual(
            full_trace,
            [
                ("gemini-4-hydrogen", "k1"),
                ("gemini-4-hydrogen", "k2"),
                ("gemini-3.6-flash", "k1"),
                ("gemini-3.6-flash", "k2"),
                ("gemini-3.8-flash", "k1"),
                ("gemini-3.8-flash", "k2"),
                ("gemini-3.5-flash-lite", "k1"),
            ],
        )


if __name__ == "__main__":
    unittest.main()

