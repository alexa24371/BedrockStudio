import tempfile
import unittest
from pathlib import Path

from core.registry import NodeRegistry
from core.project import Project, ProjectManager
from core.graph import Graph
from core.compiler import GraphCompiler
from core.localization import Translator
from nodes.builtin.basic import register_basic_nodes
from nodes.components import create_default_component_registry

class BedrockStudioCoreTests(unittest.TestCase):
    def setUp(self):
        self.registry = NodeRegistry()
        register_basic_nodes(self.registry)
        self.project = Project("Test")

    def test_typed_graph_and_if_else(self):
        event = self.project.graph.add_node(self.registry, "event.entity_spawn")
        number = self.project.graph.add_node(self.registry, "data.number")
        compare = self.project.graph.add_node(self.registry, "data.compare")
        branch = self.project.graph.add_node(self.registry, "flow.if")
        self.project.graph.connect(self.registry, number.id, "value", compare.id, "a")
        self.project.graph.connect(self.registry, compare.id, "result", branch.id, "condition")
        self.project.graph.connect(self.registry, event.id, "then", branch.id, "execute")
        self.assertEqual(self.project.graph.validate(self.registry), [])
        self.assertEqual(self.registry.get("flow.if").outputs[1].name, "else")

    def test_rejects_wrong_data_type(self):
        number = self.project.graph.add_node(self.registry, "data.number")
        branch = self.project.graph.add_node(self.registry, "flow.if")
        with self.assertRaisesRegex(ValueError, "graph.error.data_type"):
            self.project.graph.connect(self.registry, number.id, "value", branch.id, "condition")

    def test_player_outputs_connect_to_entity_inputs_but_not_the_reverse(self):
        player_event = self.project.graph.add_node(self.registry, "event.player_spawn")
        entity_reader = self.project.graph.add_node(
            self.registry, "data.get_entity_attribute")
        self.project.graph.connect(
            self.registry, player_event.id, "player", entity_reader.id, "entity")
        self.assertEqual(self.project.graph.validate(self.registry), [])

        entity_event = self.project.graph.add_node(self.registry, "event.entity_spawn")
        player_reader = self.project.graph.add_node(
            self.registry, "data.get_player_attribute")
        with self.assertRaisesRegex(ValueError, "graph.error.data_type"):
            self.project.graph.connect(
                self.registry, entity_event.id, "entity", player_reader.id, "player")

    def test_entity_location_exposes_three_numeric_coordinates(self):
        location = self.registry.get("data.get_entity_location")
        self.assertEqual(
            [(port.name, port.data_type) for port in location.outputs],
            [("x", "number"), ("y", "number"), ("z", "number")])
        location_node = self.project.graph.add_node(
            self.registry, "data.get_entity_location")
        self.assertEqual(
            [port.name for port in
             location.outputs_for(location_node.properties)],
            ["x", "y", "z"])
        player_event = self.project.graph.add_node(self.registry, "event.player_spawn")
        self.project.graph.connect(
            self.registry, player_event.id, "player", location_node.id, "entity")
        self.assertEqual(self.project.graph.validate(self.registry), [])

    def test_reconnect_is_atomic_and_preserves_connection_id(self):
        source_a = self.project.graph.add_node(self.registry, "event.entity_spawn")
        source_b = self.project.graph.add_node(self.registry, "event.entity_spawn")
        target_a = self.project.graph.add_node(self.registry, "data.get_entity_attribute")
        target_b = self.project.graph.add_node(self.registry, "data.get_entity_attribute")
        branch = self.project.graph.add_node(self.registry, "flow.if")
        connection = self.project.graph.connect(
            self.registry, source_a.id, "entity", target_a.id, "entity")
        occupied = self.project.graph.connect(
            self.registry, source_b.id, "entity", target_b.id, "entity")

        updated = self.project.graph.reconnect(
            self.registry, connection.id, source_b.id, "entity", target_a.id, "entity")
        self.assertIs(updated, connection)
        self.assertEqual(connection.id, updated.id)
        original_endpoints = (connection.source_node, connection.target_node)

        with self.assertRaisesRegex(ValueError, "graph.error.data_type"):
            self.project.graph.reconnect(
                self.registry, connection.id, source_a.id, "entity", branch.id, "condition")
        with self.assertRaisesRegex(ValueError, "graph.error.input_occupied"):
            self.project.graph.reconnect(
                self.registry, connection.id, source_a.id, "entity", target_b.id, "entity")

        self.assertEqual((connection.source_node, connection.target_node), original_endpoints)
        self.assertIn(occupied, self.project.graph.connections)

    def test_validation_reports_unknown_node_types_and_duplicate_connection_ids(self):
        unknown = self.project.graph.add_node(self.registry, "event.entity_spawn")
        unknown.type_id = "node.not_registered"
        self.assertIn("graph.error.unknown_node_type",
                      self.project.graph.validate(self.registry))

        graph = Project("Duplicate IDs").graph
        source_a = graph.add_node(self.registry, "event.entity_spawn")
        source_b = graph.add_node(self.registry, "event.entity_spawn")
        target_a = graph.add_node(self.registry, "data.get_entity_attribute")
        target_b = graph.add_node(self.registry, "data.get_entity_attribute")
        first = graph.connect(self.registry, source_a.id, "entity", target_a.id, "entity")
        second = graph.connect(self.registry, source_b.id, "entity", target_b.id, "entity")
        second.id = first.id
        self.assertIn("graph.error.duplicate_connection_id", graph.validate(self.registry))

    def test_builtin_node_labels_have_translations(self):
        translator = Translator()
        data_types = set()
        for definition in self.registry.all():
            self.assertNotEqual(
                translator.text(definition.title_key), definition.title_key,
                definition.type_id)
            self.assertNotEqual(
                translator.text(definition.category_key), definition.category_key,
                definition.type_id)
            if definition.description_key:
                self.assertNotEqual(
                    translator.text(definition.description_key), definition.description_key,
                    definition.type_id)
            self.assertTrue(definition.description_key, definition.type_id)
            for port in definition.inputs + definition.outputs:
                key = (definition.output_label_keys.get(port.name)
                       if port in definition.outputs else None)
                key = key or f"port.{definition.type_id}.{port.name}"
                self.assertNotEqual(translator.text(key), key, key)
                if port.kind == "data":
                    data_types.add(port.data_type)
            for prop in definition.property_definitions:
                self.assertNotEqual(translator.text(prop.label_key), prop.label_key, prop.label_key)
                for _, choice_key in prop.choices:
                    self.assertNotEqual(
                        translator.text(choice_key), choice_key, choice_key)
            if definition.configurable_output_property:
                configured = next(
                    prop for prop in definition.property_definitions
                    if prop.name == definition.configurable_output_property)
                self.assertEqual(configured.editor, "multi_choice")
        self.assertNotEqual(translator.text("port.kind.execution"), "port.kind.execution")
        for data_type in data_types:
            key = f"port.type.{data_type}"
            self.assertNotEqual(translator.text(key), key, key)
        self.assertFalse(any("\\n" in value for value in translator.translations.values()))

    def test_traditional_chinese_covers_every_english_translation_key(self):
        english = Translator("en_US")
        traditional_chinese = Translator("zh_TW")

        self.assertEqual(
            set(traditional_chinese.translations), set(english.translations))
        self.assertEqual(traditional_chinese.text("menu.view"), "檢視")
        self.assertEqual(
            traditional_chinese.text("attribute.entity.health"), "目前生命值")

    def test_non_english_locale_falls_back_to_english(self):
        with tempfile.TemporaryDirectory() as directory:
            translations = Path(directory)
            (translations / "en_US.lang").write_text(
                "fallback.example=English fallback\n", encoding="utf-8")
            translator = Translator("zh_TW", translations)

        self.assertEqual(translator.text("fallback.example"), "English fallback")

    def test_context_nodes_feed_typed_data_and_condition_nodes(self):
        spawn_definition = self.registry.get("event.entity_spawn")
        effect_definition = self.registry.get("action.apply_effect")
        self.assertEqual(
            [port.name for port in spawn_definition.outputs],
            ["then", "entity", "cause"])
        self.assertEqual(
            [port.name for port in effect_definition.inputs], ["execute", "entity"])

        item_event = self.project.graph.add_node(self.registry, "event.item_use")
        get_item_type = self.project.graph.add_node(self.registry, "data.get_item_attribute")
        expected = self.project.graph.add_node(self.registry, "data.string")
        compare = self.project.graph.add_node(self.registry, "data.compare_text")
        condition = self.project.graph.add_node(self.registry, "flow.if")
        self.project.graph.connect(
            self.registry, item_event.id, "item_stack", get_item_type.id, "item")
        self.project.graph.connect(
            self.registry, get_item_type.id, "typeId", compare.id, "a")
        self.project.graph.connect(self.registry, expected.id, "value", compare.id, "b")
        self.project.graph.connect(self.registry, compare.id, "result", condition.id, "condition")
        self.project.graph.connect(self.registry, item_event.id, "then", condition.id, "execute")
        self.assertEqual(self.project.graph.validate(self.registry), [])
        result = GraphCompiler(self.registry).compile(self.project)
        event_context = next(
            node["event_context"] for node in result.output["nodes"]
            if node["id"] == item_event.id)
        self.assertEqual(event_context["item_stack"], "item")
        self.assertEqual(event_context["source"], "player")

    def test_attribute_reader_output_type_tracks_selected_attribute(self):
        event = self.project.graph.add_node(self.registry, "event.entity_spawn")
        reader = self.project.graph.add_node(self.registry, "data.get_entity_attribute")
        number_compare = self.project.graph.add_node(self.registry, "data.compare")
        text_compare = self.project.graph.add_node(self.registry, "data.compare_text")
        self.project.graph.connect(self.registry, event.id, "entity", reader.id, "entity")
        health = next(
            port for port in self.registry.get(reader.type_id).outputs_for(
                reader.properties) if port.name == "health")
        self.assertEqual(health.data_type, "number")
        reader.properties["attributes"] = ["typeId"]
        self.assertIsNone(self.project.graph.get_port(
            self.registry, reader.id, "health", "output"))
        type_id = next(
            port for port in self.registry.get(reader.type_id).outputs_for(
                reader.properties) if port.name == "typeId")
        self.assertEqual(type_id.data_type, "string")
        self.project.graph.connect(
            self.registry, reader.id, "typeId", text_compare.id, "a")
        reader.properties["attributes"] = ["unknown"]
        self.assertIn("graph.error.invalid_choice", self.project.graph.validate(self.registry))
        with self.assertRaisesRegex(ValueError, "graph.error.invalid_port"):
            self.project.graph.connect(
                self.registry, reader.id, "unknown", text_compare.id, "b")

    def test_legacy_attribute_getters_migrate_to_class_readers(self):
        getters = [
            ("entity_health", "data.get_health", "data.get_entity_attribute",
             "health", "health", "numbers", "a"),
            ("entity_max_health", "data.get_max_health", "data.get_entity_attribute",
             "max_health", "max_health", "numbers", "b"),
            ("entity_type", "data.get_entity_type", "data.get_entity_attribute",
             "typeId", "type_id", "strings", "a"),
            ("item_type", "data.get_item_type", "data.get_item_attribute",
             "typeId", "type_id", "strings", "b"),
            ("player_name", "data.get_player_name", "data.get_player_attribute",
             "name", "name", "more_strings", "a"),
        ]
        nodes = [
            {"id": node_id, "type_id": old_type}
            for node_id, old_type, _, _, _, _, _ in getters
        ] + [
            {"id": "numbers", "type_id": "data.compare"},
            {"id": "strings", "type_id": "data.compare_text"},
            {"id": "more_strings", "type_id": "data.compare_text"},
        ]
        connections = [
            {"id": f"link-{node_id}", "source_node": node_id,
             "source_port": old_output, "target_node": target_id,
             "target_port": target_port}
            for node_id, _, _, _, old_output, target_id, target_port in getters
        ]
        project = Project.from_dict({
            "format": "bedrock-studio",
            "version": 2,
            "name": "Legacy",
            "graph": {
                "nodes": nodes,
                "connections": connections,
            },
            "elements": [],
        })

        for node_id, _, new_type, attribute, _, _, _ in getters:
            getter = project.graph.nodes[node_id]
            self.assertEqual(getter.type_id, new_type)
            self.assertEqual(getter.properties["attributes"], [attribute])
        self.assertTrue(all(connection.source_port in {
            "health", "max_health", "typeId", "name"}
                            for connection in project.graph.connections))
        self.assertEqual(project.graph.validate(self.registry), [])

    def test_component_and_project_round_trip(self):
        components = create_default_component_registry()
        block = self.project.elements.create("block", "Test Block")
        self.project.elements.add_component(block.id, "minecraft:destructible_by_mining", components)
        with tempfile.TemporaryDirectory() as directory:
            path = ProjectManager.save(self.project, Path(directory) / "test")
            loaded = ProjectManager.load(path)
        self.assertEqual(loaded.elements.elements[block.id].components["minecraft:destructible_by_mining"]["seconds_to_destroy"], 1.5)

    def test_project_files_and_directories_round_trip_and_remove(self):
        self.project.add_directory("scripts/helpers")
        self.project.add_file("scripts/main.js", "world.sendMessage('hello');")
        self.project.add_file("scripts/helpers/player.js", "export function greet() {}")
        with tempfile.TemporaryDirectory() as directory:
            path = ProjectManager.save(self.project, Path(directory) / "scripts")
            loaded = ProjectManager.load(path)

        self.assertIn("scripts/helpers", loaded.directories)
        self.assertEqual(loaded.files["scripts/main.js"], "world.sendMessage('hello');")
        self.assertEqual(loaded.files["scripts/helpers/player.js"],
                         "export function greet() {}")
        loaded.remove_path("scripts/helpers")
        self.assertNotIn("scripts/helpers/player.js", loaded.files)
        self.assertNotIn("scripts/helpers", loaded.directories)
        self.assertIn("scripts", loaded.directories)

    def test_script_graphs_round_trip_with_files(self):
        main_path = self.project.add_script_file("scripts/main.js")
        helper_path = self.project.add_script_file("scripts/helpers/utility.js")
        self.project.graph.add_node(self.registry, "event.player_spawn")
        self.project.graph_for_script(helper_path).add_node(
            self.registry, "event.entity_load")

        with tempfile.TemporaryDirectory() as directory:
            path = ProjectManager.save(
                self.project, Path(directory) / "visual-scripts.bsp")
            loaded = ProjectManager.load(path)

        self.assertEqual(loaded.main_script_path, main_path)
        self.assertEqual(
            [node.type_id for node in loaded.graph_for_script(main_path).nodes.values()],
            ["event.player_spawn"])
        self.assertEqual(
            [node.type_id for node in
             loaded.graph_for_script(helper_path).nodes.values()],
            ["event.entity_load"])

    def test_configured_output_selections_round_trip(self):
        event = self.project.graph.add_node(self.registry, "event.player_spawn")
        entity = self.project.graph.add_node(
            self.registry, "data.get_entity_attribute")
        event.properties["enabled_outputs"] = ["initial_spawn"]
        entity.properties["attributes"] = ["typeId", "isSneaking"]

        restored = Project.from_dict(self.project.to_dict())
        event_copy = next(
            node for node in restored.graph.nodes.values()
            if node.type_id == "event.player_spawn")
        entity_copy = next(
            node for node in restored.graph.nodes.values()
            if node.type_id == "data.get_entity_attribute")

        self.assertEqual(
            [port.name for port in
             self.registry.get(event_copy.type_id).outputs_for(event_copy.properties)],
            ["then", "initial_spawn"])
        self.assertEqual(
            [port.name for port in
             self.registry.get(entity_copy.type_id).outputs_for(entity_copy.properties)],
            ["typeId", "isSneaking"])
        self.assertEqual(restored.graph.validate(self.registry), [])

    def test_removed_scalar_getters_migrate_to_class_attribute_readers(self):
        project = Project.from_dict({
            "format": "bedrock-studio",
            "version": 4,
            "name": "Older getters",
            "graph": {
                "nodes": [
                    {"id": "velocity", "type_id": "data.entity_velocity"},
                    {"id": "level", "type_id": "data.player_level"},
                    {"id": "time", "type_id": "data.world_time"},
                ],
                "connections": [],
            },
            "elements": [],
        })

        self.assertEqual(
            [(node.type_id, node.properties["attributes"][0])
             for node in project.graph.nodes.values()],
            [("data.get_entity_attribute", "getVelocity"),
             ("data.get_player_attribute", "level"),
             ("data.get_world_attribute", "getTimeOfDay")])
        self.assertEqual(project.graph.validate(self.registry), [])

    def test_old_get_dimension_inputs_migrate_to_the_inspector_choice(self):
        project = Project.from_dict({
            "format": "bedrock-studio",
            "version": 4,
            "name": "Old dimension input",
            "graph": {
                "nodes": [
                    {"id": "world", "type_id": "data.world"},
                    {"id": "id", "type_id": "data.string",
                     "properties": {"value": "minecraft:the_end"}},
                    {"id": "dimension", "type_id": "data.get_dimension"},
                ],
                "connections": [
                    {"id": "world-link", "source_node": "world",
                     "source_port": "world", "target_node": "dimension",
                     "target_port": "world"},
                    {"id": "id-link", "source_node": "id",
                     "source_port": "value", "target_node": "dimension",
                     "target_port": "dimension_id"},
                ],
            },
            "elements": [],
        })

        self.assertEqual(
            project.graph.nodes["dimension"].properties["dimension_id"], "the_end")
        self.assertEqual(project.graph.connections, [])
        self.assertEqual(project.graph.validate(self.registry), [])

    def test_removed_world_node_and_reader_input_migrate_cleanly(self):
        project = Project.from_dict({
            "format": "bedrock-studio",
            "version": 4,
            "name": "Old world node",
            "graph": {
                "nodes": [
                    {"id": "world", "type_id": "data.world"},
                    {"id": "reader", "type_id": "data.get_world_attribute"},
                ],
                "connections": [
                    {"id": "world-reader", "source_node": "world",
                     "source_port": "world", "target_node": "reader",
                     "target_port": "world"},
                ],
            },
            "elements": [],
        })

        self.assertEqual(
            [node.type_id for node in project.graph.nodes.values()],
            ["data.get_world_attribute"])
        self.assertEqual(project.graph.connections, [])
        self.assertEqual(self.registry.get("data.get_world_attribute").inputs, ())
        self.assertEqual(project.graph.validate(self.registry), [])

    def test_compiler_resolves_function_calls_across_script_files(self):
        self.project.add_script_file("scripts/main.js")
        helper_path = self.project.add_script_file("scripts/helpers.js")
        call = self.project.graph.add_node(self.registry, "function.call")
        call.properties["function_name"] = "send_welcome"
        definition = self.project.graph_for_script(helper_path).add_node(
            self.registry, "function.entry")
        definition.properties["name"] = "send_welcome"

        result = GraphCompiler(self.registry).compile(self.project)

        self.assertTrue(result.success)
        compiled_call = next(
            node for node in result.output["nodes"] if node["id"] == call.id)
        self.assertEqual(
            compiled_call["function_target"],
            {"script": helper_path, "node_id": definition.id})
        helper_script = next(
            script for script in result.output["scripts"]
            if script["path"] == helper_path)
        self.assertEqual(helper_script["nodes"][0]["type"], "function.entry")

    def test_compiler_reports_unresolved_and_duplicate_functions(self):
        self.project.add_script_file("scripts/main.js")
        call = self.project.graph.add_node(self.registry, "function.call")
        call.properties["function_name"] = "missing"
        self.assertIn(
            "function.error.missing_definition",
            GraphCompiler(self.registry).compile(self.project).errors)

        call.properties["function_name"] = "helper"
        first = self.project.graph.add_node(self.registry, "function.entry")
        first.properties["name"] = "helper"
        duplicate = self.project.graph.add_node(self.registry, "function.entry")
        duplicate.properties["name"] = "helper"
        self.assertIn(
            "function.error.duplicate_name",
            GraphCompiler(self.registry).compile(self.project).errors)

    def test_compiler_reports_recursive_functions(self):
        first_path = self.project.add_script_file("scripts/first")
        first_graph = self.project.graph_for_script(first_path)
        first_entry = first_graph.add_node(self.registry, "function.entry")
        first_entry.properties["name"] = "first"
        first_call = first_graph.add_node(self.registry, "function.call")
        first_call.properties["function_name"] = "second"
        first_graph.connect(
            self.registry, first_entry.id, "then", first_call.id, "execute")

        second_path = self.project.add_script_file("scripts/second")
        second_graph = self.project.graph_for_script(second_path)
        second_entry = second_graph.add_node(self.registry, "function.entry")
        second_entry.properties["name"] = "second"
        second_call = second_graph.add_node(self.registry, "function.call")
        second_call.properties["function_name"] = "first"
        second_graph.connect(
            self.registry, second_entry.id, "then", second_call.id, "execute")

        result = GraphCompiler(self.registry).compile(self.project)
        self.assertFalse(result.success)
        self.assertIn("function.error.recursive_call", result.errors)

    def test_project_file_paths_reject_traversal_and_file_directory_conflicts(self):
        self.project.add_file("scripts.js", "")
        for path in ("../outside.js", "C:/outside.js", "scripts.js/child.js"):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    self.project.add_file(path)
        with self.assertRaisesRegex(ValueError, "project.error.invalid_path"):
            self.project.add_directory("scripts.js/child")

    def test_player_spawn_node_exposes_translated_player_context(self):
        event = self.project.graph.add_node(self.registry, "event.player_spawn")
        definition = self.registry.get(event.type_id)
        self.assertIn(("player", "player"), definition.context_values.items())
        self.assertEqual(self.project.graph.validate(self.registry), [])

    def test_additional_script_api_events_have_documented_typed_context(self):
        expected = {
            "event.player_interact_with_block": (
                "world.afterEvents.playerInteractWithBlock",
            {"player": "player", "block": "block", "block_face": "direction",
             "face_location": "vector3", "is_first_event": "boolean",
             "before_item_stack": "item", "item_stack": "item"}),
            "event.player_interact_with_entity": (
                "world.afterEvents.playerInteractWithEntity",
            {"player": "player", "target": "entity",
             "before_item_stack": "item", "item_stack": "item"}),
            "event.entity_health_changed": (
                "world.afterEvents.entityHealthChanged",
                {"entity": "entity", "old_value": "number", "new_value": "number"}),
            "event.entity_heal": (
                "world.afterEvents.entityHeal",
                {"healed_entity": "entity", "healing": "number",
                 "heal_source": "entity_heal_source"}),
            "event.item_release_use": (
                "world.afterEvents.itemReleaseUse",
                {"source": "player", "item_stack": "item", "use_duration": "number"}),
            "event.item_start_use": (
                "world.afterEvents.itemStartUse",
                {"source": "player", "item_stack": "item", "use_duration": "number"}),
            "event.button_push": (
                "world.afterEvents.buttonPush",
                {"block": "block", "dimension": "dimension", "source": "entity"}),
            "event.player_dimension_change": (
                "world.afterEvents.playerDimensionChange",
                {"player": "player", "from_dimension": "dimension",
                 "from_location": "vector3", "to_dimension": "dimension",
                 "to_location": "vector3"}),
            "event.player_game_mode_change": (
                "world.afterEvents.playerGameModeChange",
                {"player": "player", "from_game_mode": "game_mode",
                 "to_game_mode": "game_mode"}),
            "event.player_hotbar_selected_slot_change": (
                "world.afterEvents.playerHotbarSelectedSlotChange",
                {"player": "player", "new_slot_selected": "number",
                 "previous_slot_selected": "number", "item_stack": "item"}),
        }
        for type_id, (reference, context) in expected.items():
            with self.subTest(type_id=type_id):
                definition = self.registry.get(type_id)
                self.assertEqual(definition.api_reference, reference)
                self.assertTrue(definition.api_signature)
                self.assertTrue(definition.api_documentation)
                self.assertEqual(definition.context_values, context)

    def test_event_ports_match_documented_payloads_without_invented_context(self):
        expected = {
            "event.entity_spawn": ["entity", "cause"],
            "event.item_use": ["item_stack", "source"],
            "event.player_join": ["player_id", "player_name"],
            "event.player_spawn": ["player", "initial_spawn"],
            "event.entity_hurt": ["hurt_entity", "damage_source", "damage"],
            "event.entity_die": ["dead_entity", "damage_source"],
            "event.player_leave": ["player_id", "player_name"],
            "event.player_break_block": [
                "player", "block", "dimension", "broken_block_permutation",
                "item_stack_before_break", "item_stack_after_break"],
            "event.player_place_block": ["player", "block", "dimension"],
            "event.entity_load": ["entity"],
            "event.entity_start_sneaking": ["entity"],
            "event.entity_stop_sneaking": ["entity"],
            "event.entity_hit_entity": ["damaging_entity", "hit_entity"],
            "event.item_complete_use": ["source", "item_stack", "use_duration"],
            "event.player_interact_with_block": [
                "player", "block", "block_face", "face_location", "is_first_event",
                "before_item_stack", "item_stack"],
            "event.player_interact_with_entity": [
                "player", "target", "before_item_stack", "item_stack"],
            "event.entity_health_changed": ["entity", "old_value", "new_value"],
            "event.entity_heal": ["healed_entity", "healing", "heal_source"],
            "event.item_release_use": ["source", "item_stack", "use_duration"],
            "event.item_start_use": ["source", "item_stack", "use_duration"],
            "event.button_push": ["block", "dimension", "source"],
            "event.player_dimension_change": [
                "player", "from_dimension", "from_location", "to_dimension", "to_location"],
            "event.player_game_mode_change": [
                "player", "from_game_mode", "to_game_mode"],
            "event.player_hotbar_selected_slot_change": [
                "player", "new_slot_selected", "previous_slot_selected", "item_stack"],
        }
        event_definitions = {
            definition.type_id: definition for definition in self.registry.all()
            if definition.type_id.startswith("event.")
        }
        self.assertEqual(set(event_definitions), set(expected))
        for type_id, payload in expected.items():
            with self.subTest(type_id=type_id):
                definition = event_definitions[type_id]
                self.assertEqual(
                    [port.name for port in definition.outputs if port.kind == "data"],
                    payload)
                self.assertEqual(
                    definition.configurable_output_property, "enabled_outputs")
                self.assertEqual(
                    [port.name for port in definition.outputs_for({})],
                    ["then"] + payload)
                self.assertNotIn("world", [port.name for port in definition.outputs])
                self.assertTrue(definition.api_reference)
                self.assertTrue(definition.api_signature)
                self.assertIn("_minecraft_server.", definition.api_documentation)
        self.assertEqual(
            [port.name for port in event_definitions["event.player_break_block"].outputs
             if port.data_type == "dimension"],
            ["dimension"])
        self.assertEqual(
            [port.name for port in event_definitions["event.player_place_block"].outputs
             if port.data_type == "dimension"],
            ["dimension"])

    def test_world_and_dimension_nodes_use_singleton_and_documented_choices(self):
        world_reader = self.registry.get("data.get_world_attribute")
        dimension = self.registry.get("data.get_dimension")
        send_message = self.registry.get("action.world_send_message")
        set_time = self.registry.get("action.world_set_time")
        entity_data_ids = {
            "data.entity_location", "data.entity_velocity", "data.entity_rotation",
            "data.player_level", "data.player_total_xp", "data.world_time",
        }
        registered_ids = {definition.type_id for definition in self.registry.all()}

        with self.assertRaises(KeyError):
            self.registry.get("data.world")
        self.assertEqual([port.name for port in world_reader.inputs], [])
        self.assertEqual([port.name for port in dimension.inputs], [])
        dimension_property = dimension.property_definitions[0]
        self.assertEqual(
            [value for value, _ in dimension_property.choices],
            ["overworld", "nether", "the_end"])
        world_property = world_reader.property_definitions[0]
        self.assertEqual(
            [value for value, _ in world_property.choices],
            ["seed", "isHardcore", "getTimeOfDay", "getAbsoluteTime", "getDay",
             "getDifficulty"])
        self.assertEqual(dimension.default_properties["dimension_id"], "overworld")
        self.assertEqual(
            [port.name for port in send_message.inputs], ["execute", "message"])
        self.assertEqual(
            [port.name for port in set_time.inputs], ["execute", "time"])
        self.assertEqual(
            dimension.api_signature, "getDimension(dimensionId: string): Dimension")
        self.assertTrue(entity_data_ids.isdisjoint(registered_ids))

    def test_choice_properties_reject_values_not_in_the_documented_dropdown(self):
        dimension = self.project.graph.add_node(self.registry, "data.get_dimension")
        dimension.properties["dimension_id"] = "custom_dimension"

        self.assertIn(
            "graph.error.invalid_choice",
            self.project.graph.validate(self.registry))
        result = GraphCompiler(self.registry).compile(self.project)
        self.assertFalse(result.success)
        self.assertIn("graph.error.invalid_choice", result.errors)

    def test_script_api_nodes_export_their_documented_references(self):
        event = self.project.graph.add_node(self.registry, "event.player_spawn")
        dimension = self.project.graph.add_node(self.registry, "data.get_dimension")
        action = self.project.graph.add_node(self.registry, "action.teleport_entity")
        result = GraphCompiler(self.registry).compile(self.project)

        self.assertTrue(result.success)
        compiled_nodes = {node["type"]: node for node in result.output["nodes"]}
        self.assertEqual(
            compiled_nodes[event.type_id]["api_reference"],
            "world.afterEvents.playerSpawn")
        self.assertEqual(
            compiled_nodes[dimension.type_id]["api_reference"],
            "World.getDimension")
        self.assertEqual(
            compiled_nodes[action.type_id]["api_reference"],
            "Entity.teleport")

    def test_script_api_catalog_has_typed_signatures_and_pending_compiler_status(self):
        definitions = [
            definition for definition in self.registry.all()
            if definition.api_signature
        ]
        self.assertGreaterEqual(len(definitions), 40)
        self.assertTrue(all(definition.api_documentation for definition in definitions))
        self.assertTrue(all(definition.api_documentation for definition in self.registry.all()
                            if definition.api_reference))
        explosion = self.registry.get("action.dimension_create_explosion")
        self.assertEqual(
            [(port.name, port.data_type) for port in explosion.inputs],
            [("execute", "any"), ("dimension", "dimension"),
             ("location", "vector3"), ("radius", "number")])
        self.assertEqual(explosion.outputs[-1].data_type, "boolean")
        self.assertIn("ExplosionOptions", explosion.api_signature)
        entity_has_tag = self.registry.get("data.entity_has_tag")
        self.assertEqual(entity_has_tag.api_signature, "hasTag(tag: string): boolean")
        entity_teleport = self.registry.get("action.entity_try_teleport")
        self.assertEqual(
            entity_teleport.api_signature,
            "tryTeleport(location: Vector3, teleportOptions?: TeleportOptions): boolean")
        self.assertEqual(
            [(port.name, port.data_type) for port in entity_teleport.inputs[1:]],
            [("entity", "entity"), ("location", "vector3")])
        set_on_fire = self.registry.get("action.entity_set_on_fire")
        self.assertEqual(
            set_on_fire.api_signature,
            "setOnFire(seconds: number, useEffects?: boolean): boolean")
        self.assertEqual(
            [(port.name, port.data_type) for port in set_on_fire.inputs[1:]],
            [("entity", "entity"), ("seconds", "number")])
        set_property = self.registry.get("action.entity_set_property")
        self.assertEqual(
            set_property.api_signature,
            "setProperty(identifier: string, value: boolean | number | string): void")
        self.assertEqual(set_property.inputs[-1].data_type, "scalar")
        set_dynamic_property = self.registry.get("action.entity_set_dynamic_property")
        self.assertEqual(
            set_dynamic_property.inputs[-1].data_type, "dynamic_property_value")
        set_game_mode = self.registry.get("action.player_set_game_mode")
        self.assertEqual(set_game_mode.inputs[-1].data_type, "game_mode")
        set_difficulty = self.registry.get("action.world_set_difficulty")
        self.assertEqual(set_difficulty.inputs[-1].data_type, "difficulty")
        self.assertEqual(
            self.registry.get("data.item_is_stackable_with").api_signature,
            "isStackableWith(itemStack: ItemStack): boolean")
        self.assertEqual(
            self.registry.get("data.dimension_get_block_above").api_reference,
            "Dimension.getBlockAbove")
        location = self.registry.get("data.get_entity_location")
        self.assertEqual(location.api_reference, "Entity.location")
        self.assertEqual(
            [(port.name, port.data_type) for port in location.outputs],
            [("x", "number"), ("y", "number"), ("z", "number")])
        result = GraphCompiler(self.registry).compile(self.project)
        self.assertTrue(result.success)
        self.assertEqual(result.output["generation_status"], "intermediate_only")
        player_message = self.project.graph.add_node(
            self.registry, "action.world_send_message")
        result = GraphCompiler(self.registry).compile(self.project)
        compiled = next(node for node in result.output["nodes"]
                        if node["id"] == player_message.id)
        self.assertEqual(compiled["script_api_status"], "compiler_pending")
        self.assertIn("RawMessage", compiled["api_signature"])

    def test_api_union_ports_accept_only_the_documented_value_families(self):
        graph = Graph()
        number = graph.add_node(self.registry, "data.number")
        text = graph.add_node(self.registry, "data.string")
        entity_property = graph.add_node(self.registry, "action.entity_set_property")
        dynamic_property = graph.add_node(
            self.registry, "action.entity_set_dynamic_property")
        vector_property = graph.add_node(
            self.registry, "action.entity_set_dynamic_property")
        player_event = graph.add_node(self.registry, "event.player_spawn")
        player_attribute = graph.add_node(
            self.registry, "data.get_player_attribute")
        player_attribute.properties["attributes"] = ["location"]

        graph.connect(self.registry, number.id, "value",
                      entity_property.id, "value")
        graph.connect(self.registry, text.id, "value",
                      dynamic_property.id, "value")
        graph.connect(self.registry, player_event.id, "player",
                      player_attribute.id, "player")
        graph.connect(self.registry, player_attribute.id, "location",
                      vector_property.id, "value")
        self.assertEqual(graph.validate(self.registry), [])

    def test_compiler_emits_event_context_and_connection_kind(self):
        event = self.project.graph.add_node(self.registry, "event.entity_spawn")
        target = self.project.graph.add_node(self.registry, "flow.if")
        self.project.graph.connect(self.registry, event.id, "then", target.id, "execute")
        result = GraphCompiler(self.registry).compile(self.project)
        self.assertTrue(result.success)
        self.assertEqual(result.output["nodes"][0]["event_context"]["entity"], "entity")
        self.assertEqual(result.output["connections"][0]["kind"], "execution")

if __name__ == "__main__":
    unittest.main()
