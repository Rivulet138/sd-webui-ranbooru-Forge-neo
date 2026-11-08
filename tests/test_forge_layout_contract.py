import ast
from pathlib import Path
import unittest


FORGE_ROOT = Path(__file__).resolve().parents[3]


class ForgeLayoutContractTests(unittest.TestCase):
    """Guards the "whole web UI stuck on the loading screen" regression.

    ``Api.init_default_script_args`` used to call ``script.ui()`` a second time inside a throwaway
    ``with gr.Blocks()`` root. A script whose ``ui()`` re-enters containers from the real UI (the
    Ranbooru cached-prompt rows) then appended a duplicate layout subtree to the real Blocks while
    its components were registered in the throwaway one. ``/config`` therefore shipped a layout
    whose ids had no matching component, and the Gradio frontend threw while walking that layout,
    which left the page permanently unresponsive.
    """

    def setUp(self):
        api_source = FORGE_ROOT / "modules" / "api" / "api.py"
        gradio_source = FORGE_ROOT / "modules" / "gradio_extensions.py"
        self.assertTrue(api_source.is_file(), f"missing {api_source}")
        self.assertTrue(gradio_source.is_file(), f"missing {gradio_source}")
        self.api_source = api_source.read_text(encoding="utf-8")
        self.gradio_source = gradio_source.read_text(encoding="utf-8")

    def _init_default_script_args(self):
        tree = ast.parse(self.api_source)
        api_class = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "Api"
        )
        return next(
            node for node in api_class.body
            if isinstance(node, ast.FunctionDef) and node.name == "init_default_script_args"
        )

    def test_default_script_args_does_not_rebuild_script_ui(self):
        method = self._init_default_script_args()
        ui_calls = [
            node for node in ast.walk(method)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "ui"
        ]
        self.assertEqual(
            ui_calls, [],
            "init_default_script_args must reuse the UI components instead of calling script.ui() again",
        )

    def test_default_script_args_does_not_open_a_throwaway_blocks_root(self):
        method = self._init_default_script_args()
        self.assertEqual(
            [node for node in ast.walk(method) if isinstance(node, ast.With)], [],
            "init_default_script_args must not open a throwaway gr.Blocks() root",
        )

    def test_default_script_args_reads_defaults_from_existing_controls(self):
        self.assertIn("controls", ast.unparse(self._init_default_script_args()))

    def test_config_prunes_layout_entries_without_components(self):
        self.assertIn("def prune_unknown_layout_blocks", self.gradio_source)
        self.assertIn("return prune_unknown_layout_blocks(config)", self.gradio_source)

    def test_config_prunes_stale_dependency_references(self):
        self.assertIn('config.get("dependencies")', self.gradio_source)
        for field in ("targets", "inputs", "outputs"):
            self.assertIn(f'"{field}"', self.gradio_source)


if __name__ == "__main__":
    unittest.main()
