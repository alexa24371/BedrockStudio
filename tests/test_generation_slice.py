import unittest
from pathlib import Path
import json
import shutil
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
                
        finally:
            if output_dir.exists():
                shutil.rmtree(output_dir)

if __name__ == "__main__":
    unittest.main()
