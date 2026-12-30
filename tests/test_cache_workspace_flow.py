"""Exercise the real callbacks with temporary databases, without loading Forge models."""

import ast
from contextlib import contextmanager
import json
import logging
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest import mock
import uuid

from scripts.cache_db import TagCacheManager
from scripts import natural_language as nl


ROOT = Path(__file__).parents[1]


def load_workspace(directory, gr=None):
    if gr is None:
        gr = SimpleNamespace(
            SelectData=object, skip=lambda: {"__type__": "update"},
            update=lambda **kwargs: {"__type__": "update", **kwargs},
        )
    tree = ast.parse((ROOT / "scripts/ranbooru.py").read_text(encoding="utf-8"))
    definitions = [node for node in tree.body if isinstance(node, ast.ClassDef)
                   and node.name in {"CredentialReadError", "CredentialsManager", "Script"}]

    class ForgeScript:
        def elem_id(self, name):
            return f"test_{id(self)}_{name}"

    namespace = dict(
        os=os, json=json, threading=threading, re=re, gr=gr, uuid=uuid, sqlite3=sqlite3,
        scripts=SimpleNamespace(Script=ForgeScript), __version__="test",
        NATURAL_LANGUAGE_OPENAI=nl.BACKEND_OPENAI, NATURAL_LANGUAGE_OFF=nl.BACKEND_OFF,
        NATURAL_LANGUAGE_ENDPOINT_UNRESTRICTED=nl.ENDPOINT_POLICY_UNRESTRICTED,
        NATURAL_LANGUAGE_PRESETS=nl.PRESET_CHOICES, PRESET_KREA2=nl.PRESET_KREA2,
        NATURAL_LANGUAGE_CONVERTER_VERSION=nl.CONVERTER_VERSION,
        NaturalLanguageConfig=nl.NaturalLanguageConfig,
        NaturalLanguageBatchCancelled=nl.NaturalLanguageBatchCancelled,
        CachedTagNaturalLanguageConverter=nl.CachedTagNaturalLanguageConverter,
        iter_cached_tag_conversions=nl.iter_cached_tag_conversions,
        is_timeout_conversion_error=nl.is_timeout_conversion_error,
        is_retryable_conversion_error=nl.is_retryable_conversion_error,
        logger=logging.getLogger("test"), log_event=lambda *args: None,
        redact_sensitive=lambda error: str(error),
        has_deepbooru=lambda: False, get_available_ratings=lambda b: gr.update(),
        show_fringe_benefits=lambda b: gr.update(), RATINGS={"safebooru": {"All": "All"}},
        user_search_dir=directory, user_remove_dir=directory,
        _cache_status_snapshot=None, _cache_status_lock=threading.Lock(),
    )
    if hasattr(gr, "Accordion"):
        @contextmanager
        def input_accordion(value, **kwargs):
            with gr.Accordion(**kwargs, open=False):
                yield gr.Checkbox(value=value, visible=False)

        namespace["InputAccordion"] = input_accordion
    exec(  # noqa: S102 - isolates real Forge-dependent callbacks for offline tests
        compile(ast.Module(body=definitions, type_ignores=[]), "ranbooru.py", "exec"), namespace,
    )
    namespace["credentials_manager"] = namespace["CredentialsManager"](directory)
    namespace["tag_cache_manager"] = TagCacheManager(directory)
    return namespace


class CacheWorkspaceFlowTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.ns = load_workspace(self.directory.name)
        self.script = self.ns["Script"]
        self.manager = self.ns["tag_cache_manager"]

    def test_unreadable_llm_settings_report_failure_and_keep_file(self):
        path = Path(self.ns["credentials_manager"].credentials_file)
        for corrupt in (b"{", b"\xff"):
            with self.subTest(corrupt=corrupt):
                path.write_bytes(corrupt)
                self.assertEqual(self.ns["credentials_manager"].get_natural_language_settings(), {})
                args = (nl.PRESET_KREA2, "https://example.test/v1", "model", "", 80)
                self.assertIn("保存失败", self.script._save_natural_language_settings(*args))
                cleared = self.script._clear_natural_language_settings()
                self.assertEqual(cleared[:-1], ({"__type__": "update"},) * 7)
                self.assertIn("清除失败", cleared[-1])
                result = list(self.script._cache_batch_convert_natural_unlocked("1", True, *args, threading.Event()))
                self.assertIn("批量转换未开始", result[0][0])
                self.assertEqual(path.read_bytes(), corrupt)

    def test_save_reopen_model_and_proxy_preserves_key_for_same_service(self):
        save = self.script._save_natural_language_settings
        save(nl.PRESET_KREA2, "https://example.test/v1", "alpha", "secret", 80, "custom", "http://localhost:7890")
        save(nl.PRESET_KREA2, "https://example.test/v1", "beta", "", 90, "direct", "")
        reopened = self.ns["CredentialsManager"](self.directory.name).get_natural_language_settings()
        self.assertEqual((reopened["model"], reopened["api_key"], reopened["proxy_mode"]), ("beta", "secret", "direct"))
        save(nl.PRESET_KREA2, "https://other.test/v1", "beta", "", 90)
        self.assertEqual(self.ns["credentials_manager"].get_natural_language_settings()["api_key"], "")

    def test_discovery_uses_saved_key_and_keeps_custom_model(self):
        self.script._save_natural_language_settings(nl.PRESET_KREA2, "https://example.test/v1", "custom-id", "secret", 80)
        converter = mock.MagicMock()
        converter.__enter__.return_value = converter
        converter.discover_models.return_value = ["alpha", "beta"]
        with mock.patch.dict(self.ns, CachedTagNaturalLanguageConverter=lambda: converter):
            update, status = self.script._detect_natural_language_models(
                "https://example.test/v1", "", 80, "custom-id", "custom", "http://localhost:7890",
            )
        config = converter.discover_models.call_args.args[0]
        self.assertEqual((config.api_key, config.proxy_mode), ("secret", "custom"))
        self.assertEqual(update["value"], "custom-id")
        self.assertEqual(update["choices"], ["custom-id", "alpha", "beta"])
        self.assertIn("2", status)

    def test_failed_model_detection_preserves_selection(self):
        converter = mock.MagicMock()
        converter.__enter__.return_value = converter
        converter.discover_models.side_effect = RuntimeError("unavailable")
        with mock.patch.dict(self.ns, CachedTagNaturalLanguageConverter=lambda: converter):
            update, status = self.script._detect_natural_language_models("", "", 80, "saved")
        self.assertNotIn("value", update)
        self.assertIn("检测失败", status)

    def test_auto_status_tracks_other_connection_and_cursor_without_repeated_scan(self):
        _, _, signature = self.script._cache_live_status(None)
        with mock.patch.object(self.manager, "get_natural_prompt_status", side_effect=AssertionError("unchanged DB scanned")):
            status, natural, unchanged = self.script._cache_live_status(signature)
        self.assertEqual(unchanged, signature)
        self.assertEqual(natural, unchanged["natural"])
        self.assertEqual(status, unchanged["status"])
        other = TagCacheManager(self.directory.name)
        other.append_records([{"booru": "test", "post_id": "1", "tags_prompt": "one,two"}])
        status, natural, signature = self.script._cache_live_status(signature)
        self.assertIn("1", status)
        self.assertIn("待转换 1", natural)
        other.get_next_tags_batch_from_pool(1, loop=True)
        status, _, _ = self.script._cache_live_status(signature)
        self.assertIn("已读 1", status)

    def test_selection_uses_stable_id_and_converted_preference(self):
        self.manager.append_records([{"booru": "test", "post_id": "1", "tags_prompt": "one,two"}])
        rows = self.manager.search_cache("")
        record_id = rows[0][-1]
        self.manager.update_natural_prompts([{"id": record_id, "source_tags_prompt": "one,two", "natural_prompt": "Converted scene."}])
        selected, prompt = self.script._cache_select_result(rows, True, SimpleNamespace(index=(0, 2)))
        self.assertEqual(selected, record_id)
        self.assertEqual(prompt, "Converted scene.")

    def test_range_delete_uses_visible_positions_and_preserves_cursor_and_undo(self):
        self.manager.append_records({"tags_prompt": tag} for tag in ("one", "two", "three", "four", "five"))
        self.assertIn("已删除内部 ID 2", self.script._cache_delete_by_id(2)[0])
        self.manager.jump_to_position(4)

        message, status = self.script._cache_delete_by_position_range("3-2, 2, 99")

        self.assertEqual(message, "已请求 2 个序号，删除 2 条缓存")
        self.assertEqual(status, self.manager.get_status())
        self.assertEqual(self.manager.get_next_preview()["tags_prompt"], "five")
        self.assertEqual([row[-1] for row in self.manager.search_cache()], [1, 5])
        self.assertEqual(len(list(Path(self.directory.name, "backups").glob("*_delete_ids.db"))), 2)
        message, _ = self.script._cache_restore_last_deleted()
        self.assertIn("恢复写入 2 条", message)
        self.assertCountEqual((row[5] for row in self.manager.search_cache()), ["one", "three", "four", "five"])

    def test_range_delete_without_matching_positions_leaves_cache_untouched(self):
        self.manager.append_records([{"tags_prompt": "one"}])
        self.assertIn("请输入", self.script._cache_delete_by_position_range(" ")[0])
        self.assertEqual(self.script._cache_delete_by_position_range("invalid, 99")[0], "已请求 0 个序号，删除 0 条缓存")
        self.assertEqual(self.manager.get_by_position(1), "one")
        self.assertFalse(Path(self.directory.name, "backups").exists())
        self.assertFalse(Path(self.directory.name, "last_deleted.json").exists())

    def test_range_delete_reports_backup_failure_without_mutating_cache(self):
        self.manager.append_records([{"tags_prompt": "one"}])
        status_before = self.manager.get_status()
        with mock.patch.object(self.manager, "backup_db", side_effect=OSError("backup unavailable")):
            message, status = self.script._cache_delete_by_position_range("1")

        self.assertIn("删除失败", message)
        self.assertIn("backup unavailable", message)
        self.assertEqual(status, status_before)
        self.assertEqual(self.manager.get_by_position(1), "one")
        self.assertFalse(Path(self.directory.name, "last_deleted.json").exists())

    def test_collection_forwards_restored_filters_and_start_page(self):
        fetch = mock.Mock(return_value=([], {"complete": True}))
        with mock.patch.dict(self.ns, batch_fetch_tags=fetch):
            self.script._cache_batch_fetch(
                "safebooru", "solo", 5, 12, False, True, "watermark", False,
                False, 1.0, 100, "All", "", "", False, False, "", True,
                ["general"], True, True, 25, "1girl", "blue_eyes,red_eyes", "text,comic",
            )
        self.assertEqual(fetch.call_args.args[-6:], (True, 25, 12, "1girl", "blue_eyes,red_eyes", "text,comic"))

    def test_status_poll_skips_unchanged_fields_but_repairs_a_stale_view(self):
        canonical = self.script._cache_live_status(None)
        self.ns["_cache_status_snapshot"] = canonical[2]
        status, natural = self.script._poll_cache_live_status(canonical[0], canonical[1])
        self.assertEqual(status, {"__type__": "update"})
        self.assertEqual(natural, {"__type__": "update"})
        repaired, untouched = self.script._poll_cache_live_status("old result", canonical[1])
        self.assertEqual(repaired, canonical[0])
        self.assertEqual(untouched, {"__type__": "update"})

    def test_export_returns_a_downloadable_file(self):
        self.manager.append_records([{"booru": "test", "post_id": "1", "tags_prompt": "one,two"}])
        status, download = self.script._cache_export_download("json")
        self.assertTrue(Path(download["value"]).is_file())
        self.assertTrue(download["visible"])
        self.assertIn("1 条", status)

    def test_clear_settings_also_clears_discovered_model_choices(self):
        self.script._save_natural_language_settings(nl.PRESET_KREA2, "", "alpha", "key", 80)
        outputs = self.script._clear_natural_language_settings()
        self.assertEqual(outputs[2]["choices"], [])
        self.assertIsNone(outputs[2]["value"])
        self.assertEqual(self.ns["credentials_manager"].get_natural_language_settings(), {})

    def test_conversion_uses_selected_model_and_proxy_and_keeps_original_tags(self):
        self.manager.append_records([{"booru": "test", "post_id": "1", "tags_prompt": "one,two"}])
        converter = mock.Mock()
        converter.convert.return_value = "A converted scene."
        with mock.patch.dict(self.ns, CachedTagNaturalLanguageConverter=lambda: converter):
            results = list(self.script._cache_batch_convert_natural_unlocked(
                "1", True, nl.PRESET_KREA2, "https://example.test/v1", "beta", "key", 80,
                threading.Event(), "custom", "http://localhost:7890",
            ))
        self.assertGreater(len(results), 1)
        config = converter.convert.call_args.args[1]
        self.assertEqual((config.model, config.proxy_mode, config.proxy_url), ("beta", "custom", "http://localhost:7890"))
        record = self.manager.get_record_by_id(1)
        self.assertEqual(record["tags_prompt"], "one,two")
        self.assertEqual(record["natural_prompt"], "A converted scene.")
        self.assertEqual(record["natural_model"], "beta")
        self.assertIn("beta", self.script._saved_natural_language_status())


class GradioWorkspaceConstructionTests(unittest.TestCase):
    def test_range_delete_reaches_the_cache_through_gradio(self):
        try:
            import gradio as gr
        except ImportError:
            self.skipTest("Run with the Forge Python environment for real Gradio validation")
        from fastapi.testclient import TestClient
        from gradio.routes import App

        with tempfile.TemporaryDirectory() as directory:
            ns = load_workspace(directory, gr)
            manager = ns["tag_cache_manager"]
            manager.append_records({"tags_prompt": tag} for tag in ("one", "two", "three", "four"))
            with gr.Blocks(analytics_enabled=False) as demo:
                script = ns["Script"]()
                script.prompt_area[0] = gr.Textbox()
                script.ui(False)
            event = next(fn for fn in demo.fns.values() if getattr(fn.fn, "__name__", "") == "_cache_delete_by_position_range")
            with TestClient(App.create_app(demo)) as client:
                response = client.post(f"/gradio_api/run/{event.api_name}", json={"data": ["2 - 4"]})

            self.assertEqual(response.status_code, 200)
            self.assertIn("删除 3 条缓存", response.json()["data"][0])
            self.assertEqual(manager.get_by_position(1), "one")
            self.assertEqual(manager.get_active_total(), 1)

    def test_search_resets_selection_and_file_refresh_clears_missing_choices(self):
        try:
            import gradio as gr
        except ImportError:
            self.skipTest("Run with a compatible Gradio environment")
        from fastapi.testclient import TestClient
        from gradio.routes import App

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "selected.txt")
            path.touch()
            ns = load_workspace(directory, gr)
            ns["tag_cache_manager"].append_records(["one", "two"])
            with gr.Blocks(analytics_enabled=False) as demo:
                ns["Script"]().ui(False)
            events = {getattr(fn.fn, "__name__", ""): fn.api_name for fn in demo.fns.values()}
            table_id = next(block._id for block in demo.blocks.values() if isinstance(block, gr.Dataframe))

            with TestClient(App.create_app(demo)) as client:
                search_url = f"/gradio_api/run/{events['_cache_search']}"
                initial = client.post(search_url, json={"data": ["one"]})
                self.assertEqual(initial.status_code, 200)
                selection = client.post(
                    f"/gradio_api/run/{events['_cache_select_result']}",
                    json={
                        "data": [initial.json()["data"][0], False],
                        "event_data": {"index": [0, 5], "value": "one"},
                        "trigger_id": table_id,
                    },
                )
                self.assertEqual(selection.status_code, 200)
                self.assertEqual(selection.json()["data"], [1, "one"])

                search = client.post(search_url, json={"data": ["two"]})
                self.assertEqual(search.status_code, 200)
                rows, selected, prompt = search.json()["data"]
                self.assertEqual(rows["data"][0][5], "two")
                self.assertIsNone(selected)
                self.assertEqual(prompt, "")

                for callback in ("refresh_ser", "refresh_rem"):
                    with self.subTest(callback=callback):
                        path.touch()
                        url = f"/gradio_api/run/{events[callback]}"
                        retained = client.post(url, json={"data": [path.name]})
                        self.assertEqual(retained.status_code, 200)
                        self.assertEqual(retained.json()["data"][0]["value"], path.name)
                        path.unlink()
                        removed = client.post(url, json={"data": [path.name]})
                        self.assertEqual(removed.status_code, 200)
                        self.assertIsNone(removed.json()["data"][0]["value"])

    def test_both_views_build_with_unique_ids_and_reload_saved_model(self):
        try:
            import gradio as gr
        except ImportError:
            self.skipTest("Run with the Forge Python environment for real Gradio validation")
        with tempfile.TemporaryDirectory() as directory:
            ns = load_workspace(directory, gr)
            with gr.Blocks(analytics_enabled=False) as demo:
                for is_img2img in (False, True):
                    script = ns["Script"]()
                    script.prompt_area[int(is_img2img)] = gr.Textbox()
                    controls = script.ui(is_img2img)
                    self.assertEqual(len(controls), 50)
                    self.assertTrue(controls[-1].visible)
            config = demo.get_config_file()
            functions = list(demo.fns.values()) if isinstance(demo.fns, dict) else demo.fns
            for name in ("_cache_batch_fetch",):
                callbacks = [fn for fn in functions if getattr(fn.fn, "__name__", "") == name]
                self.assertEqual(len(callbacks), 2, f"{name} must be bound in both views")
            removed_callbacks = {
                "_cache_preview_next", "_cache_get_next", "_cache_get_next_and_set",
                "_cache_fill_by_position", "_cache_fill_position_to_tag_prompt",
                "_cache_jump_to_position", "_cache_jump_take", "_cache_jump_take_and_set",
                "_cache_refresh_status",
            }
            bound_names = {getattr(fn.fn, "__name__", "") for fn in functions}
            self.assertTrue(removed_callbacks.isdisjoint(bound_names))
            labels = {
                str(component.get("props", {}).get("label", ""))
                for component in config["components"]
            }
            self.assertNotIn("缓存取词与定位", str(config))
            self.assertTrue({
                "手动取词循环读取", "下一条预览（不推进读取位置）", "缓存序号",
                "跳转到第几条", "取词 / 定位结果", "当前缓存 Prompt",
            }.isdisjoint(labels))
            ids = [component["props"].get("elem_id") for component in config["components"]]
            ids = [value for value in ids if value]
            self.assertEqual(len(ids), len(set(ids)))
            ns["Script"]._save_natural_language_settings(nl.PRESET_KREA2, "", "new-model", "secret", 90)
            models = [block for block in demo.blocks.values() if getattr(block, "label", "") == "模型"]
            self.assertEqual(len(models), 2)
            for model in models:
                self.assertTrue(model.do_not_save_to_config)
                self.assertEqual(model.load_event_to_attach[0](), "new-model")
            keys = [block for block in demo.blocks.values() if str(getattr(block, "label", "")).startswith("API Key（")]
            for key in keys:
                self.assertEqual(key.value, "")
                self.assertTrue(key.do_not_save_to_config)


if __name__ == "__main__":
    unittest.main()
