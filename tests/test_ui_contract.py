import ast
from pathlib import Path
import unittest


ROOT = Path(__file__).parents[1]


class RanbooruUiContractTests(unittest.TestCase):
    def test_prompt_studio_bridge_uses_canonical_module_singleton(self):
        source = (ROOT / "scripts" / "ranbooru.py").read_text(encoding="utf-8")
        self.assertIn('importlib.import_module("prompt_studio_ui")', source)
        self.assertNotIn('spec_from_file_location("ranbooru_prompt_studio_bridge"', source)

    def test_ranbooru_has_no_collector_receiver(self):
        source = (ROOT / "scripts" / "ranbooru.py").read_text(encoding="utf-8")
        self.assertNotIn("_cache_import_payload", source)
        self.assertNotIn("ranbooru_prompt_batch_payload", source)
        self.assertNotIn("导入 Collector 批次", source)
        self.assertNotIn("此旧面板已停用", source)
        self.assertIn('gr.Tab("自然语言转换", id="natural", elem_id=f"ranbooru_tab_natural{view_suffix}", visible=True)', source)
        self.assertNotIn("Prompt RAG / Few-Shot", source)
        self.assertNotIn("服务地址兼容策略", source)
        self.assertNotIn("转换方式", source)

    def test_natural_language_cache_callbacks_are_live(self):
        source = ast.parse(
            (ROOT / "scripts" / "ranbooru.py").read_text(encoding="utf-8")
        )
        script_class = next(
            node for node in source.body
            if isinstance(node, ast.ClassDef) and node.name == "Script"
        )
        methods = {
            node.name: node
            for node in script_class.body
            if isinstance(node, ast.FunctionDef)
        }
        for method_name in (
            "_save_natural_language_settings",
            "_cache_preview_natural_conversion",
            "_cache_batch_convert_natural",
            "_cache_clear_natural_conversion",
        ):
            with self.subTest(method=method_name):
                first = methods[method_name].body[0]
                if isinstance(first, ast.Return):
                    self.assertNotIn(
                        "自然语言转换与 RAG 已移除",
                        ast.unparse(first.value) if first.value else "",
                    )

    def test_cache_workspace_exposes_task_tabs_and_stable_ids(self):
        source = (ROOT / "scripts" / "ranbooru.py").read_text(encoding="utf-8")

        self.assertIn('gr.Accordion(label="Ranbooru", open=False', source)
        self.assertIn('view_suffix = "_img2img" if is_img2img else ""', source)
        self.assertIn('elem_id=f"ranbooru_tag_prompt{view_suffix}"', source)
        self.assertNotIn('elem_id=f"ranbooru_prompt_batch_payload{view_suffix}"', source)
        self.assertNotIn("Ranbooru 在线生成设置", source)
        for label in ("缓存采集", "自然语言转换", "缓存管理", "导入导出"):
            self.assertIn(f'gr.Tab("{label}"', source)

        for elem_id in (
            "ranbooru_cache_tabs",
            "ranbooru_cache_status",
        ):
            self.assertIn(f'elem_id=f"{elem_id}{{view_suffix}}"', source)

        for removed in (
            "ranbooru_cache_delete_preview",
            "预览匹配记录",
            "预览范围",
            "预览全部记录",
            'gr.Accordion("批量删除"',
            'gr.Accordion("整理与恢复"',
            'gr.Accordion("清空缓存"',
        ):
            self.assertNotIn(removed, source)


    def test_cache_controls_are_nested_in_ranbooru_panel(self):
        source = ast.parse(
            (ROOT / "scripts" / "ranbooru.py").read_text(encoding="utf-8")
        )
        script = next(
            node for node in source.body
            if isinstance(node, ast.ClassDef) and node.name == "Script"
        )
        ui = next(
            node for node in script.body
            if isinstance(node, ast.FunctionDef) and node.name == "ui"
        )
        cache_panels = [
            node for node in ast.walk(ui)
            if isinstance(node, ast.With)
            and node.items
            and isinstance(node.items[0].context_expr, ast.Call)
            and isinstance(node.items[0].context_expr.func, ast.Attribute)
            and node.items[0].context_expr.func.attr == "Accordion"
            and any(
                keyword.arg == "label"
                and isinstance(keyword.value, ast.Constant)
                and keyword.value.value == "Ranbooru"
                for keyword in node.items[0].context_expr.keywords
            )
        ]
        self.assertEqual(len(cache_panels), 1)
        panel_text = ast.unparse(cache_panels[0])
        for control in (
            "cache_status_display",
            "ranbooru_cache_tabs",
            "缓存采集",
            "缓存管理",
        ):
            self.assertIn(control, panel_text)
        self.assertNotIn("本地缓存工作区", ast.unparse(ui))

    def test_each_cache_tab_owns_its_workflow_controls(self):
        source = ast.parse(
            (ROOT / "scripts" / "ranbooru.py").read_text(encoding="utf-8")
        )
        expected = {
            "缓存采集": {"cache_fetch_btn", "use_local_cache_gen", "use_local_cache_loop", "use_preconverted_cache_prompt"},
            "自然语言转换": {"cache_natural_language_convert_btn"},
            "缓存管理": {"cache_delete_btn"},
            "导入导出": {"cache_import_btn", "cache_export_btn", "cache_export_download"},
        }
        found = {}
        for node in ast.walk(source):
            if not (
                isinstance(node, ast.With)
                and node.items
                and isinstance(node.items[0].context_expr, ast.Call)
            ):
                continue
            call = node.items[0].context_expr
            if not (
                isinstance(call.func, ast.Attribute)
                and call.func.attr == "Tab"
                and call.args
                and isinstance(call.args[0], ast.Constant)
                and call.args[0].value in expected
            ):
                continue
            assigned = {
                target.id
                for child in ast.walk(node)
                if isinstance(child, ast.Assign)
                for target in child.targets
                if isinstance(target, ast.Name)
            }
            found[call.args[0].value] = assigned

        self.assertEqual(set(found), set(expected))
        for label, controls in expected.items():
            self.assertTrue(controls <= found[label], f"{label} 缺少 {controls - found[label]}")

    def test_extension_styles_cover_dense_rows_tables_and_mobile(self):
        css = (ROOT / "style.css").read_text(encoding="utf-8")

        self.assertIn(".ranbooru-cache-workspace", css)
        self.assertIn(".ranbooru-form-row", css)
        self.assertIn(".ranbooru-natural-panel", css)
        self.assertIn(".ranbooru-natural-config-grid", css)
        self.assertIn(".ranbooru-natural-task", css)
        self.assertIn(".ranbooru-workflow-panel", css)
        self.assertIn(".ranbooru-collect-filter-grid", css)
        self.assertIn(".ranbooru-manage-selection", css)
        self.assertIn(".ranbooru-transfer-grid", css)
        self.assertIn(".ranbooru-table", css)
        self.assertIn("@media (max-width: 900px)", css)

    def test_natural_language_panel_has_aligned_configuration_and_task_sections(self):
        source = (ROOT / "scripts" / "ranbooru.py").read_text(encoding="utf-8")

        self.assertIn('elem_classes=["ranbooru-natural-panel"]', source)
        self.assertIn('elem_classes=["ranbooru-natural-config-grid"]', source)
        self.assertIn('elem_classes=["ranbooru-natural-settings-row"]', source)
        self.assertIn('elem_classes=["ranbooru-natural-task"]', source)
        self.assertIn('gr.Markdown("### 连接与模型")', source)
        self.assertIn('gr.Markdown("### 转换任务")', source)

    def test_other_cache_tabs_share_clear_workflow_sections(self):
        source = (ROOT / "scripts" / "ranbooru.py").read_text(encoding="utf-8")

        for panel_class in (
            "ranbooru-collect-panel",
            "ranbooru-manage-panel",
            "ranbooru-transfer-panel",
        ):
            self.assertIn(panel_class, source)
        for section_title in (
            "采集设置",
            "生成使用方式",
            "查找记录",
            "维护工具",
            "导入缓存",
            "导出与备份",
        ):
            self.assertIn(f'gr.Markdown("### {section_title}")', source)

    def test_obsolete_handoff_and_collection_filter_controls_are_absent(self):
        source = ast.parse((ROOT / "scripts" / "ranbooru.py").read_text(encoding="utf-8"))
        script = next(node for node in source.body if isinstance(node, ast.ClassDef) and node.name == "Script")
        ui = next(node for node in script.body if isinstance(node, ast.FunctionDef) and node.name == "ui")
        text = ast.unparse(ui)
        for obsolete in ("浏览与联动", "采集条件", "文生图", "Txt2Img", "cache_send_prompt_studio_btn", "cache_process_prompt_studio_btn"):
            self.assertNotIn(obsolete, text)
        assignments = {target.id: node.value for node in ast.walk(ui) if isinstance(node, ast.Assign) for target in node.targets if isinstance(target, ast.Name)}
        for name in ("cache_keep_all_tags", "cache_keep_any_tags", "cache_exclude_tags"):
            self.assertEqual(assignments[name].func.attr, "Textbox")
        for name in ("use_local_cache_gen", "use_local_cache_loop", "use_preconverted_cache_prompt"):
            control = assignments[name]
            self.assertEqual(control.func.attr, "Checkbox")
            self.assertFalse(any(keyword.arg == "visible" and isinstance(keyword.value, ast.Constant) and keyword.value.value is False for keyword in control.keywords))

    def test_live_status_model_discovery_and_download_are_bound(self):
        source = ast.parse((ROOT / "scripts" / "ranbooru.py").read_text(encoding="utf-8"))
        script = next(node for node in source.body if isinstance(node, ast.ClassDef) and node.name == "Script")
        ui = next(node for node in script.body if isinstance(node, ast.FunctionDef) and node.name == "ui")
        assignments = {target.id: node.value for node in ast.walk(ui) if isinstance(node, ast.Assign) for target in node.targets if isinstance(target, ast.Name)}
        self.assertEqual(assignments["cache_natural_language_model"].func.attr, "Dropdown")
        self.assertEqual(assignments["cache_natural_language_proxy_mode"].func.attr, "Dropdown")
        self.assertEqual(assignments["cache_status_timer"].func.attr, "Timer")
        events = {node.func.value.id: {keyword.arg: keyword.value for keyword in node.keywords} for node in ast.walk(ui) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.attr in ("click", "tick")}
        timer = events["cache_status_timer"]
        self.assertIs(timer["queue"].value, False)
        self.assertEqual(timer["fn"].attr, "_poll_cache_live_status")
        self.assertEqual(
            {item.id for item in timer["inputs"].elts},
            {"cache_status_display", "cache_natural_language_status"},
        )
        self.assertIn("cache_status_display", [item.id for item in timer["outputs"].elts])
        detect = events["cache_natural_language_detect_btn"]
        self.assertEqual(detect["fn"].attr, "_detect_natural_language_models")
        self.assertIn("cache_natural_language_model", [item.id for item in detect["outputs"].elts])
        for event_name in ("cache_natural_language_detect_btn", "cache_natural_language_save_settings_btn", "cache_natural_language_convert_btn"):
            inputs = {item.id for item in events[event_name]["inputs"].elts if isinstance(item, ast.Name)}
            self.assertTrue({"cache_natural_language_model", "cache_natural_language_proxy_mode", "cache_natural_language_proxy_url"} <= inputs)
        export = events["cache_export_btn"]
        self.assertEqual(export["fn"].attr, "_cache_export_download")
        self.assertIn("cache_export_download", [item.id for item in export["outputs"].elts])
        self.assertEqual(assignments["cache_export_download"].func.attr, "File")

    def test_view_ids_are_unique_for_both_forge_views(self):
        source = ast.parse((ROOT / "scripts" / "ranbooru.py").read_text(encoding="utf-8"))
        script = next(node for node in source.body if isinstance(node, ast.ClassDef) and node.name == "Script")
        ui = next(node for node in script.body if isinstance(node, ast.FunctionDef) and node.name == "ui")
        ids = [keyword.value for node in ast.walk(ui) if isinstance(node, ast.Call) for keyword in node.keywords if keyword.arg == "elem_id"]
        rendered = []
        for suffix in ("", "_img2img"):
            for expression in ids:
                if not isinstance(expression, (ast.Constant, ast.JoinedStr)):
                    continue  # Host-managed self.elem_id() is outside Ranbooru static IDs.
                if isinstance(expression, ast.Constant):
                    value = expression.value
                else:
                    value = "".join(part.value if isinstance(part, ast.Constant) else suffix for part in expression.values)
                if value.startswith("ranbooru"):
                    rendered.append(value)
        self.assertTrue(rendered)
        self.assertEqual(len(rendered), len(set(rendered)))


if __name__ == "__main__":
    unittest.main()
