import unittest
from pathlib import Path
import json
import shutil
import zipfile
from core.project import Project
from core.compiler import GraphCompiler
from core.registry import NodeRegistry
from nodes.builtin.basic import register_basic_nodes
from generators.behaviour_pack import BehaviorPackGenerator

class TestCodeGenerationVerticalSlice(unittest.TestCase):
    def setUp(self):
        self.registry = NodeRegistry()
        register_basic_nodes(self.registry)
        self.project = Project("TestProject")
        self.project.add_script_file("scripts/main")
        
        # Setup starter graph as described in requirements
        event = self.project.graph.add_node(self.registry, "event.player_spawn", 0, 0)
        condition = self.project.graph.add_node(self.registry, "flow.if", 200, 0)
        message = self.project.graph.add_node(self.registry, "action.send_message", 400, 0)
        text = self.project.graph.add_node(self.registry, "data.string", 200, 200)
        text.properties["value"] = "Hello, Welcome to this world!"
        
        self.project.graph.connect(self.registry, event.id, "then", condition.id, "execute")
        self.project.graph.connect(self.registry, event.id, "initial_spawn", condition.id, "condition")
        self.project.graph.connect(self.registry, condition.id, "then", message.id, "execute")
        self.project.graph.connect(self.registry, event.id, "player", message.id, "player")
        self.project.graph.connect(self.registry, text.id, "value", message.id, "message")

    def test_minimal_pack_generation(self):
        output_dir = Path("test_output")
        if output_dir.exists():
            shutil.rmtree(output_dir)
        output_dir.mkdir()
        
        try:
            # 1. Test Compiler IR Generation
            compiler = GraphCompiler(self.registry)
            result = compiler.compile(self.project)
            self.assertTrue(result.success, f"Compilation failed: {result.errors}")
            
            # 2. Test Behavior Pack Manifest Generation
            bp_gen = BehaviorPackGenerator(self.project)
            pack_path = bp_gen.generate(output_dir)
            
            self.assertTrue(pack_path.exists())
            self.assertTrue((pack_path / "manifest.json").exists())
            
            with open(pack_path / "manifest.json", "r") as f:
                manifest = json.load(f)
                self.assertEqual(manifest["header"]["name"], "TestProject Behavior Pack")
                self.assertEqual(manifest["modules"][0]["type"], "data")
                self.assertEqual(manifest["modules"][1]["type"], "script")
                self.assertEqual(
                    manifest["modules"][1]["entry"], "scripts/main.js")
                self.assertEqual(
                    manifest["dependencies"][0]["module_name"], "@minecraft/server")

            script = (pack_path / "scripts" / "main.js").read_text(
                encoding="utf-8")
            self.assertIn("world.afterEvents.playerSpawn.subscribe", script)
            self.assertIn("event.initialSpawn", script)
            self.assertIn("event.player.sendMessage", script)
            self.assertIn("Hello, Welcome to this world!", script)
            mcaddon = pack_path.parent / f"{pack_path.name}.mcaddon"
            self.assertTrue(mcaddon.exists())
            with zipfile.ZipFile(mcaddon, "r") as archive:
                names = set(archive.namelist())
                self.assertIn(
                    f"{pack_path.name}/manifest.json", names)
                self.assertIn(
                    f"{pack_path.name}/scripts/main.js", names)
        finally:
            if output_dir.exists():
                shutil.rmtree(output_dir)

    def test_unsupported_node_fails_actionably(self):
        unsupported = self.project.graph.add_node(
            self.registry, "action.apply_effect")
        result = BehaviorPackGenerator(
            self.project, self.registry).build(Path("test_output"))
        self.assertFalse(result.success)
        self.assertTrue(any(
            "action.apply_effect" in error for error in result.errors))

    def test_cross_file_function_is_lowered_and_called(self):
        helper_path = self.project.add_script_file("scripts/helpers")
        helper_graph = self.project.graph_for_script(helper_path)
        entry = helper_graph.add_node(self.registry, "function.entry")
        entry.properties["name"] = "send_welcome"
        text = helper_graph.add_node(self.registry, "data.string")
        text.properties["value"] = "Welcome from helper!"
        message = helper_graph.add_node(self.registry, "action.send_message")
        helper_graph.connect(
            self.registry, entry.id, "then", message.id, "execute")
        helper_graph.connect(
            self.registry, entry.id, "player", message.id, "player")
        helper_graph.connect(
            self.registry, text.id, "value", message.id, "message")

        call = self.project.graph.add_node(self.registry, "function.call")
        call.properties["function_name"] = "send_welcome"
        event = next(
            node for node in self.project.graph.nodes.values()
            if node.type_id == "event.player_spawn")
        self.project.graph.connect(
            self.registry, event.id, "then", call.id, "execute")

        result = BehaviorPackGenerator(
            self.project, self.registry).build(Path("test_output"))
        self.assertTrue(result.success, result.errors)
        script = (result.pack_path / "scripts" / "main.js").read_text(
            encoding="utf-8")
        self.assertIn("function send_welcome(player)", script)
        self.assertIn("player.sendMessage(\"Welcome from helper!\")", script)
        self.assertIn("send_welcome(event.player)", script)

if __name__ == "__main__":
    unittest.main()
