from core.registry import NodeRegistry
from nodes.base import NodeDefinition, PortDefinition, PortKind, PropertyDefinition

SCRIPT_API_DOCS = "https://learn.microsoft.com/en-us/minecraft/creator/scriptapi/minecraft/server/{}?view=minecraft-bedrock-stable"
SCRIPT_API_LATEST_CLASS_DOCS = (
    "https://jaylydev.github.io/scriptapi-docs/latest/classes/"
    "_minecraft_server.{}.html")


def _register_attribute_reader(
    registry: NodeRegistry,
    type_id: str,
    title: str,
    title_key: str,
    description: str,
    description_key: str,
    input_port: tuple[str, str, str] | None,
    attributes: tuple[tuple[str, str, str], ...],
    default_attribute: str | tuple[str, ...],
    api_reference: str = "",
    api_documentation: str = "",
) -> None:
    inputs = ()
    if input_port is not None:
        input_name, input_label, input_type = input_port
        inputs = (PortDefinition(input_name, input_label, "data", input_type),)
    outputs = tuple(
        PortDefinition(name, name, "data", data_type)
        for name, data_type, _ in attributes)
    defaults = ([default_attribute] if isinstance(default_attribute, str)
                else list(default_attribute))
    registry.register(NodeDefinition(
        type_id=type_id,
        title=title,
        category="Data",
        inputs=inputs,
        outputs=outputs,
        default_properties={"attributes": defaults},
        description=description,
        title_key=title_key,
        category_key="category.data",
        description_key=description_key,
        property_definitions=(PropertyDefinition(
            "attributes", "property.attributes", "multi_choice",
            list(defaults),
            tuple((name, label_key) for name, _, label_key in attributes)),),
        configurable_output_property="attributes",
        output_label_keys={
            name: label_key for name, _, label_key in attributes},
        api_reference=api_reference,
        api_documentation=api_documentation))


def _configure_event_outputs(registry: NodeRegistry) -> None:
    for definition in registry.all():
        if definition.category != "Events" or definition.configurable_output_property:
            continue
        data_outputs = tuple(port for port in definition.outputs if port.kind == "data")
        definition.default_properties["enabled_outputs"] = [
            port.name for port in data_outputs]
        definition.configurable_output_property = "enabled_outputs"
        definition.output_label_keys = {
            port.name: f"port.{definition.type_id}.{port.name}"
            for port in data_outputs}
        definition.property_definitions += (PropertyDefinition(
            "enabled_outputs", "property.event_outputs", "multi_choice",
            list(definition.default_properties["enabled_outputs"]),
            tuple((port.name, f"port.{definition.type_id}.{port.name}")
                  for port in data_outputs)),)


def register_basic_nodes(registry: NodeRegistry) -> None:
    registry.register(NodeDefinition(
        type_id="event.entity_spawn", title="On Entity Spawn", category="Events",
        outputs=(PortDefinition("then", "Then", "execution"),
                 PortDefinition("entity", "Entity", "data", "entity"),
                 PortDefinition("cause", "Cause", "data", "entity_initialization_cause")),
        context_values={"entity": "entity",
                        "cause": "entity_initialization_cause"},
        description="Triggered when an entity spawns.",
        title_key="node.event.entity_spawn", category_key="category.events",
        description_key="node.event.entity_spawn.description",
        api_reference="world.afterEvents.entitySpawn",
        api_signature="WorldAfterEvents.entitySpawn: EntitySpawnAfterEventSignal",
        api_documentation=SCRIPT_API_LATEST_CLASS_DOCS.format("EntitySpawnAfterEvent")))

    registry.register(NodeDefinition(
        type_id="event.item_use", title="On Item Use", category="Events",
        outputs=(PortDefinition("then", "Then", "execution"),
                 PortDefinition("item_stack", "Item Stack", "data", "item"),
                 PortDefinition("source", "Player", "data", "player")),
        context_values={"item_stack": "item", "source": "player"},
        description="Triggered when a player uses an item.",
        title_key="node.event.item_use", category_key="category.events",
        description_key="node.event.item_use.description",
        api_reference="world.afterEvents.itemUse",
        api_signature="WorldAfterEvents.itemUse: ItemUseAfterEventSignal",
        api_documentation=SCRIPT_API_LATEST_CLASS_DOCS.format("ItemUseAfterEvent")))

    registry.register(NodeDefinition(
        type_id="event.player_join", title="On Player Join", category="Events",
        outputs=(PortDefinition("then", "Then", "execution"),
                 PortDefinition("player_id", "Player ID", "data", "string"),
                 PortDefinition("player_name", "Player Name", "data", "string")),
        context_values={"player_id": "string", "player_name": "string"},
        description="Triggered when a player joins the world.",
        title_key="node.event.player_join", category_key="category.events",
        description_key="node.event.player_join.description",
        api_reference="world.afterEvents.playerJoin",
        api_signature="WorldAfterEvents.playerJoin: PlayerJoinAfterEventSignal",
        api_documentation=SCRIPT_API_LATEST_CLASS_DOCS.format("PlayerJoinAfterEvent")))

    registry.register(NodeDefinition(
        type_id="event.player_spawn", title="On Player Spawn", category="Events",
        outputs=(PortDefinition("then", "Then", "execution"),
                 PortDefinition("player", "Player", "data", "player"),
                 PortDefinition("initial_spawn", "Initial Spawn", "data", "boolean")),
        context_values={"player": "player", "initial_spawn": "boolean"},
        description="Triggered when a player spawns in the world.",
        title_key="node.event.player_spawn", category_key="category.events",
        description_key="node.event.player_spawn.description",
        api_reference="world.afterEvents.playerSpawn",
        api_signature="WorldAfterEvents.playerSpawn: PlayerSpawnAfterEventSignal",
        api_documentation=SCRIPT_API_LATEST_CLASS_DOCS.format("PlayerSpawnAfterEvent")))

    registry.register(NodeDefinition(
        type_id="event.entity_hurt", title="On Entity Hurt", category="Events",
        outputs=(PortDefinition("then", "Then", "execution"),
                 PortDefinition("hurt_entity", "Hurt Entity", "data", "entity"),
                 PortDefinition("damage_source", "Damage Source", "data", "entity_damage_source"),
                 PortDefinition("damage", "Damage", "data", "number")),
        context_values={"hurt_entity": "entity",
                        "damage_source": "entity_damage_source",
                        "damage": "number"},
        description="Triggered when an entity takes damage.",
        title_key="node.event.entity_hurt", category_key="category.events",
        description_key="node.event.entity_hurt.description",
        api_reference="world.afterEvents.entityHurt",
        api_signature="WorldAfterEvents.entityHurt: EntityHurtAfterEventSignal",
        api_documentation=SCRIPT_API_LATEST_CLASS_DOCS.format("EntityHurtAfterEvent")))

    registry.register(NodeDefinition(
        type_id="event.entity_die", title="On Entity Die", category="Events",
        outputs=(PortDefinition("then", "Then", "execution"),
                 PortDefinition("dead_entity", "Dead Entity", "data", "entity"),
                 PortDefinition("damage_source", "Damage Source", "data", "entity_damage_source")),
        context_values={"dead_entity": "entity",
                        "damage_source": "entity_damage_source"},
        description="Triggered when an entity dies.",
        title_key="node.event.entity_die", category_key="category.events",
        description_key="node.event.entity_die.description",
        api_reference="world.afterEvents.entityDie",
        api_signature="WorldAfterEvents.entityDie: EntityDieAfterEventSignal",
        api_documentation=SCRIPT_API_LATEST_CLASS_DOCS.format("EntityDieAfterEvent")))

    registry.register(NodeDefinition(
        type_id="event.player_leave", title="On Player Leave", category="Events",
        outputs=(PortDefinition("then", "Then", "execution"),
                 PortDefinition("player_id", "Player ID", "data", "string"),
                 PortDefinition("player_name", "Player Name", "data", "string")),
        context_values={"player_id": "string", "player_name": "string"},
        description="Triggered when a player leaves the world.",
        title_key="node.event.player_leave", category_key="category.events",
        description_key="node.event.player_leave.description",
        api_reference="world.afterEvents.playerLeave",
        api_signature="WorldAfterEvents.playerLeave: PlayerLeaveAfterEventSignal",
        api_documentation=SCRIPT_API_LATEST_CLASS_DOCS.format("PlayerLeaveAfterEvent")))

    registry.register(NodeDefinition(
        type_id="event.player_break_block", title="On Player Break Block", category="Events",
        outputs=(PortDefinition("then", "Then", "execution"),
                 PortDefinition("player", "Player", "data", "player"),
                 PortDefinition("block", "Block", "data", "block"),
                 PortDefinition("dimension", "Dimension", "data", "dimension"),
                 PortDefinition("broken_block_permutation", "Broken Block Permutation",
                                "data", "block_permutation"),
                 PortDefinition("item_stack_before_break", "Item Stack Before Break (Optional)",
                                "data", "item"),
                 PortDefinition("item_stack_after_break", "Item Stack After Break (Optional)",
                                "data", "item")),
        context_values={"player": "player", "block": "block",
                        "dimension": "dimension",
                        "broken_block_permutation": "block_permutation",
                        "item_stack_before_break": "item",
                        "item_stack_after_break": "item"},
        description="Triggered when a player breaks a block.",
        title_key="node.event.player_break_block", category_key="category.events",
        description_key="node.event.player_break_block.description",
        api_reference="world.afterEvents.playerBreakBlock",
        api_signature="WorldAfterEvents.playerBreakBlock: PlayerBreakBlockAfterEventSignal",
        api_documentation=SCRIPT_API_LATEST_CLASS_DOCS.format("PlayerBreakBlockAfterEvent")))

    registry.register(NodeDefinition(
        type_id="event.player_place_block", title="On Player Place Block", category="Events",
        outputs=(PortDefinition("then", "Then", "execution"),
                 PortDefinition("player", "Player", "data", "player"),
                 PortDefinition("block", "Block", "data", "block"),
                 PortDefinition("dimension", "Dimension", "data", "dimension")),
        context_values={"player": "player", "block": "block",
                        "dimension": "dimension"},
        description="Triggered when a player places a block.",
        title_key="node.event.player_place_block", category_key="category.events",
        description_key="node.event.player_place_block.description",
        api_reference="world.afterEvents.playerPlaceBlock",
        api_signature="WorldAfterEvents.playerPlaceBlock: PlayerPlaceBlockAfterEventSignal",
        api_documentation=SCRIPT_API_LATEST_CLASS_DOCS.format("PlayerPlaceBlockAfterEvent")))

    registry.register(NodeDefinition(
        type_id="flow.if", title="If", category="Flow",
        inputs=(PortDefinition("execute", "Execute", "execution"),
                PortDefinition("condition", "Condition", "data", "boolean")),
        outputs=(PortDefinition("then", "Then", "execution"),
                 PortDefinition("else", "Else", "execution")),
        description="Runs one execution path depending on a Boolean condition.",
        title_key="node.flow.if", category_key="category.flow",
        description_key="node.flow.if.description"))

    _register_attribute_reader(
        registry, "data.get_entity_attribute", "Get Entity Attribute",
        "node.data.entity_attribute",
        ("Select the documented Entity properties or no-argument methods to expose. "
         "Health values use minecraft:health."),
        "node.data.entity_attribute.description",
        ("entity", "Entity", "entity"),
        (("health", "number", "attribute.entity.health"),
         ("max_health", "number", "attribute.entity.max_health"),
         ("id", "string", "attribute.entity.id"),
         ("typeId", "string", "attribute.entity.type_id"),
         ("nameTag", "string", "attribute.entity.name_tag"),
         ("dimension", "dimension", "attribute.entity.dimension"),
         ("location", "vector3", "attribute.entity.location"),
         ("isOnGround", "boolean", "attribute.entity.is_on_ground"),
         ("isInWater", "boolean", "attribute.entity.is_in_water"),
         ("isSneaking", "boolean", "attribute.entity.is_sneaking"),
         ("isClimbing", "boolean", "attribute.entity.is_climbing"),
         ("isFalling", "boolean", "attribute.entity.is_falling"),
         ("isSleeping", "boolean", "attribute.entity.is_sleeping"),
         ("isSprinting", "boolean", "attribute.entity.is_sprinting"),
         ("isSwimming", "boolean", "attribute.entity.is_swimming"),
         ("isValid", "boolean", "attribute.entity.is_valid"),
         ("localizationKey", "string", "attribute.entity.localization_key"),
         ("getVelocity", "vector3", "attribute.entity.velocity"),
         ("getRotation", "vector2", "attribute.entity.rotation"),
         ("getViewDirection", "vector3", "attribute.entity.view_direction"),
         ("getHeadLocation", "vector3", "attribute.entity.head_location")),
        "health", "Entity properties / EntityHealthComponent",
        (SCRIPT_API_LATEST_CLASS_DOCS.format("Entity") + "\n"
         + SCRIPT_API_LATEST_CLASS_DOCS.format("EntityHealthComponent")))

    _register_attribute_reader(
        registry, "data.get_player_attribute", "Get Player Attribute",
        "node.data.player_attribute",
        "Select documented Player properties or no-argument methods to expose.",
        "node.data.player_attribute.description",
        ("player", "Player", "player"),
        (("name", "string", "attribute.player.name"),
         ("id", "string", "attribute.player.id"),
         ("typeId", "string", "attribute.player.type_id"),
         ("level", "number", "attribute.player.level"),
         ("xpEarnedAtCurrentLevel", "number", "attribute.player.xp_earned"),
         ("totalXpNeededForNextLevel", "number", "attribute.player.xp_needed"),
         ("getTotalXp", "number", "attribute.player.total_xp"),
         ("getGameMode", "game_mode", "attribute.player.game_mode"),
         ("location", "vector3", "attribute.entity.location"),
         ("dimension", "dimension", "attribute.entity.dimension"),
         ("isSneaking", "boolean", "attribute.entity.is_sneaking"),
         ("isClimbing", "boolean", "attribute.entity.is_climbing"),
         ("isFalling", "boolean", "attribute.entity.is_falling"),
         ("isSleeping", "boolean", "attribute.entity.is_sleeping"),
         ("isSprinting", "boolean", "attribute.entity.is_sprinting"),
         ("isSwimming", "boolean", "attribute.entity.is_swimming"),
         ("isValid", "boolean", "attribute.entity.is_valid"),
         ("localizationKey", "string", "attribute.entity.localization_key"),
         ("getVelocity", "vector3", "attribute.entity.velocity"),
         ("getRotation", "vector2", "attribute.entity.rotation"),
         ("getViewDirection", "vector3", "attribute.entity.view_direction"),
         ("getHeadLocation", "vector3", "attribute.entity.head_location")),
        "name", "Player properties and methods",
        SCRIPT_API_LATEST_CLASS_DOCS.format("Player"))

    _register_attribute_reader(
        registry, "data.get_entity_location", "Get Entity Location",
        "node.data.entity_location",
        "Reads Entity.location and exposes x, y, and z as separate numeric outputs.",
        "node.data.entity_location.description",
        ("entity", "Entity", "entity"),
        (("x", "number", "attribute.location.x"),
         ("y", "number", "attribute.location.y"),
         ("z", "number", "attribute.location.z")),
        ("x", "y", "z"), "Entity.location",
        SCRIPT_API_DOCS.format("entity") + "#location")

    _register_attribute_reader(
        registry, "data.get_item_attribute", "Get Item Attribute",
        "node.data.item_attribute",
        "Select documented ItemStack properties to expose.",
        "node.data.item_attribute.description",
        ("item", "Item", "item"),
        (("typeId", "string", "attribute.item.type_id"),
         ("amount", "number", "attribute.item.amount"),
         ("nameTag", "string", "attribute.item.name_tag"),
         ("isStackable", "boolean", "attribute.item.is_stackable"),
         ("maxAmount", "number", "attribute.item.max_amount"),
         ("keepOnDeath", "boolean", "attribute.item.keep_on_death"),
         ("weight", "number", "attribute.item.weight")),
        "typeId", "ItemStack properties",
        SCRIPT_API_LATEST_CLASS_DOCS.format("ItemStack"))

    _register_attribute_reader(
        registry, "data.get_block_attribute", "Get Block Attribute",
        "node.data.block_attribute",
        "Select documented Block properties to expose.",
        "node.data.block_attribute.description",
        ("block", "Block", "block"),
        (("typeId", "string", "attribute.block.type_id"),
         ("isAir", "boolean", "attribute.block.is_air"),
         ("isLiquid", "boolean", "attribute.block.is_liquid"),
         ("isWaterlogged", "boolean", "attribute.block.is_waterlogged"),
         ("x", "number", "attribute.block.x"),
         ("y", "number", "attribute.block.y"),
         ("z", "number", "attribute.block.z"),
         ("location", "vector3", "attribute.block.location"),
         ("isValid", "boolean", "attribute.block.is_valid")),
        "typeId", "Block properties",
        SCRIPT_API_LATEST_CLASS_DOCS.format("Block"))

    _register_attribute_reader(
        registry, "data.get_location_attribute", "Get Location Attribute",
        "node.data.location_attribute",
        "Select coordinates from the connected Vector3 location to expose.",
        "node.data.location_attribute.description",
        ("location", "Location", "vector3"),
        (("x", "number", "attribute.location.x"),
         ("y", "number", "attribute.location.y"),
         ("z", "number", "attribute.location.z")),
        ("x", "y", "z"))

    _register_attribute_reader(
        registry, "data.get_world_attribute", "Get World Attribute",
        "node.data.world_attribute",
        "Select documented World properties or no-argument methods to expose.",
        "node.data.world_attribute.description",
        None,
        (("seed", "string", "attribute.world.seed"),
         ("isHardcore", "boolean", "attribute.world.is_hardcore"),
         ("getTimeOfDay", "number", "attribute.world.time_of_day"),
         ("getAbsoluteTime", "number", "attribute.world.absolute_time"),
        ("getDay", "number", "attribute.world.day"),
        ("getDifficulty", "difficulty", "attribute.world.difficulty")),
        "seed", "World properties and methods",
        SCRIPT_API_LATEST_CLASS_DOCS.format("World"))

    registry.register(NodeDefinition(
        type_id="data.get_dimension", title="Get Dimension", category="Data",
        outputs=(PortDefinition("dimension", "Dimension", "data", "dimension"),),
        default_properties={"dimension_id": "overworld"},
        description="Gets one of the world's standard dimensions.",
        title_key="node.data.get_dimension", category_key="category.data",
        description_key="node.data.get_dimension.description",
        property_definitions=(PropertyDefinition(
            "dimension_id", "property.dimension_id", "choice", "overworld",
            (("overworld", "choice.dimension.overworld"),
             ("nether", "choice.dimension.nether"),
             ("the_end", "choice.dimension.the_end"))),),
        display_property="dimension_id",
        api_reference="World.getDimension",
        api_signature="getDimension(dimensionId: string): Dimension",
        api_documentation=SCRIPT_API_LATEST_CLASS_DOCS.format("World") + "#getdimension"))

    registry.register(NodeDefinition(
        type_id="data.get_block", title="Get Block", category="Data",
        inputs=(PortDefinition("dimension", "Dimension", "data", "dimension"),
                PortDefinition("location", "Location", "data", "vector3")),
        outputs=(PortDefinition("block", "Block", "data", "block"),),
        description="Gets the block at a location in a dimension.",
        title_key="node.data.get_block", category_key="category.data",
        description_key="node.data.get_block.description",
        api_reference="Dimension.getBlock",
        api_signature="getBlock(location: Vector3): Block | undefined",
        api_documentation=SCRIPT_API_DOCS.format("dimension") + "#getblock"))

    _register_attribute_reader(
        registry, "data.get_dimension_attribute", "Get Dimension Attribute",
        "node.data.dimension_attribute",
        "Select documented Dimension properties to expose.",
        "node.data.dimension_attribute.description",
        ("dimension", "Dimension", "dimension"),
        (("id", "string", "attribute.dimension.id"),
         ("localizationKey", "string", "attribute.dimension.localization_key")),
        "id", "Dimension properties",
        SCRIPT_API_LATEST_CLASS_DOCS.format("Dimension"))

    registry.register(NodeDefinition(
        type_id="data.number", title="Number", category="Data",
        outputs=(PortDefinition("value", "Value", "data", "number"),),
        default_properties={"value": 10},
        title_key="node.data.number", category_key="category.data",
        description_key="node.data.number.description",
        display_property="value",
        property_definitions=(PropertyDefinition("value", "property.value", "number", 10),)))

    registry.register(NodeDefinition(
        type_id="data.string", title="Text", category="Data",
        outputs=(PortDefinition("value", "Value", "data", "string"),),
        default_properties={"value": ""},
        title_key="node.data.string", category_key="category.data",
        description_key="node.data.string.description",
        display_property="value",
        property_definitions=(PropertyDefinition("value", "property.value", "text", ""),)))

    registry.register(NodeDefinition(
        type_id="data.boolean", title="Boolean", category="Data",
        outputs=(PortDefinition("value", "Value", "data", "boolean"),),
        default_properties={"value": True},
        title_key="node.data.boolean", category_key="category.data",
        description_key="node.data.boolean.description",
        display_property="value",
        property_definitions=(PropertyDefinition("value", "property.value", "boolean", True),)))

    registry.register(NodeDefinition(
        type_id="data.compare", title="Compare Numbers", category="Conditions",
        inputs=(PortDefinition("a", "A", "data", "number"),
                PortDefinition("b", "B", "data", "number")),
        outputs=(PortDefinition("result", "Boolean", "data", "boolean"),),
        default_properties={"operator": "greater"},
        title_key="node.data.compare", category_key="category.conditions",
        description_key="node.data.compare.description",
        display_property="operator",
        property_definitions=(PropertyDefinition(
            "operator", "property.operator", "choice", "greater",
            (("greater", "choice.greater"), ("greater_equal", "choice.greater_equal"),
             ("equal", "choice.equal"), ("less_equal", "choice.less_equal"), ("less", "choice.less"))),)))

    registry.register(NodeDefinition(
        type_id="data.compare_text", title="Compare Text", category="Conditions",
        inputs=(PortDefinition("a", "A", "data", "string"),
                PortDefinition("b", "B", "data", "string")),
        outputs=(PortDefinition("result", "Boolean", "data", "boolean"),),
        default_properties={"operator": "equal"},
        title_key="node.data.compare_text", category_key="category.conditions",
        description_key="node.data.compare_text.description",
        display_property="operator",
        property_definitions=(PropertyDefinition(
            "operator", "property.operator", "choice", "equal",
            (("equal", "choice.equal"), ("not_equal", "choice.not_equal"))),)))

    registry.register(NodeDefinition(
        type_id="data.boolean_and", title="Boolean AND", category="Conditions",
        inputs=(PortDefinition("a", "A", "data", "boolean"),
                PortDefinition("b", "B", "data", "boolean")),
        outputs=(PortDefinition("result", "Boolean", "data", "boolean"),),
        title_key="node.data.boolean_and", category_key="category.conditions",
        description_key="node.data.boolean_and.description"))

    registry.register(NodeDefinition(
        type_id="data.boolean_or", title="Boolean OR", category="Conditions",
        inputs=(PortDefinition("a", "A", "data", "boolean"),
                PortDefinition("b", "B", "data", "boolean")),
        outputs=(PortDefinition("result", "Boolean", "data", "boolean"),),
        title_key="node.data.boolean_or", category_key="category.conditions",
        description_key="node.data.boolean_or.description"))

    registry.register(NodeDefinition(
        type_id="data.boolean_not", title="Boolean NOT", category="Conditions",
        inputs=(PortDefinition("value", "Value", "data", "boolean"),),
        outputs=(PortDefinition("result", "Boolean", "data", "boolean"),),
        title_key="node.data.boolean_not", category_key="category.conditions",
        description_key="node.data.boolean_not.description"))

    registry.register(NodeDefinition(
        type_id="action.apply_effect", title="Apply Effect", category="Actions",
        inputs=(PortDefinition("execute", "Execute", "execution"),
                PortDefinition("entity", "Entity", "data", "entity")),
        outputs=(PortDefinition("then", "Then", "execution"),),
        default_properties={"effect": "speed", "duration": 10, "amplifier": 1, "show_particles": True},
        title_key="node.action.apply_effect", category_key="category.actions",
        description_key="node.action.apply_effect.description",
        display_property="effect",
        property_definitions=(
            PropertyDefinition("effect", "property.effect", "choice", "speed",
                               (("speed", "choice.speed"), ("strength", "choice.strength"),
                                ("resistance", "choice.resistance"), ("regeneration", "choice.regeneration"))),
            PropertyDefinition("duration", "property.duration", "integer", 10, minimum=1),
            PropertyDefinition("amplifier", "property.amplifier", "integer", 1, minimum=0, maximum=255),
            PropertyDefinition("show_particles", "property.show_particles", "boolean", True)),
        api_reference="Entity.addEffect",
        api_signature=("addEffect(effectType: EffectType | string, duration: number, "
                       "options?: EntityEffectOptions): Effect | undefined"),
        api_documentation=SCRIPT_API_DOCS.format("entity") + "#addeffect"))

    registry.register(NodeDefinition(
        type_id="action.teleport_entity", title="Teleport Entity", category="Actions",
        inputs=(PortDefinition("execute", "Execute", "execution"),
                PortDefinition("entity", "Entity", "data", "entity"),
                PortDefinition("location", "Location", "data", "vector3")),
        outputs=(PortDefinition("then", "Then", "execution"),),
        title_key="node.action.teleport_entity", category_key="category.actions",
        description_key="node.action.teleport_entity.description",
        api_reference="Entity.teleport",
        api_signature="teleport(location: Vector3, teleportOptions?: TeleportOptions): void",
        api_documentation=SCRIPT_API_DOCS.format("entity") + "#teleport"))

    registry.register(NodeDefinition(
        type_id="action.spawn_entity", title="Spawn Entity", category="Actions",
        inputs=(PortDefinition("execute", "Execute", "execution"),
                PortDefinition("dimension", "Dimension", "data", "dimension"),
                PortDefinition("type_id", "Type ID", "data", "string"),
                PortDefinition("location", "Location", "data", "vector3")),
        outputs=(PortDefinition("then", "Then", "execution"),
                 PortDefinition("entity", "Entity", "data", "entity")),
        title_key="node.action.spawn_entity", category_key="category.actions",
        description_key="node.action.spawn_entity.description",
        api_reference="Dimension.spawnEntity",
        api_signature=("spawnEntity(identifier: string, location: Vector3, "
                       "options?: SpawnEntityOptions): Entity"),
        api_documentation=SCRIPT_API_DOCS.format("dimension") + "#spawnentity"))

    registry.register(NodeDefinition(
        type_id="action.set_block_type", title="Set Block Type", category="Actions",
        inputs=(PortDefinition("execute", "Execute", "execution"),
                PortDefinition("block", "Block", "data", "block"),
                PortDefinition("type_id", "Type ID", "data", "string")),
        outputs=(PortDefinition("then", "Then", "execution"),),
        title_key="node.action.set_block_type", category_key="category.actions",
        description_key="node.action.set_block_type.description",
        api_reference="Block.setType",
        api_signature="setType(blockType: BlockType | string): void",
        api_documentation=SCRIPT_API_DOCS.format("block") + "#settype"))

    registry.register(NodeDefinition(
        type_id="action.run_command", title="Run Command", category="Actions",
        inputs=(PortDefinition("execute", "Execute", "execution"),
                PortDefinition("dimension", "Dimension", "data", "dimension"),
                PortDefinition("command", "Command", "data", "string")),
        outputs=(PortDefinition("then", "Then", "execution"),),
        title_key="node.action.run_command", category_key="category.actions",
        description_key="node.action.run_command.description",
        api_reference="Dimension.runCommand",
        api_signature="runCommand(commandString: string): CommandResult",
        api_documentation=SCRIPT_API_DOCS.format("dimension") + "#runcommand"))

    registry.register(NodeDefinition(
        type_id="action.play_sound", title="Play Sound", category="Actions",
        inputs=(PortDefinition("execute", "Execute", "execution"),
                PortDefinition("dimension", "Dimension", "data", "dimension"),
                PortDefinition("location", "Location", "data", "vector3"),
                PortDefinition("sound_id", "Sound ID", "data", "string")),
        outputs=(PortDefinition("then", "Then", "execution"),),
        title_key="node.action.play_sound", category_key="category.actions",
        description_key="node.action.play_sound.description",
        api_reference="Dimension.playSound",
        api_signature=("playSound(soundId: string, location: Vector3, "
                       "soundOptions?: WorldSoundOptions): void"),
        api_documentation=SCRIPT_API_DOCS.format("dimension") + "#playsound"))

    registry.register(NodeDefinition(
        type_id="action.damage_entity", title="Damage Entity", category="Actions",
        inputs=(PortDefinition("execute", "Execute", "execution"),
                PortDefinition("entity", "Entity", "data", "entity"),
                PortDefinition("amount", "Amount", "data", "number")),
        outputs=(PortDefinition("then", "Then", "execution"),
                 PortDefinition("applied", "Applied", "data", "boolean")),
        title_key="node.action.damage_entity", category_key="category.actions",
        description_key="node.action.damage_entity.description",
        api_reference="Entity.applyDamage",
        api_signature=("applyDamage(amount: number, options?: "
                       "EntityApplyDamageByProjectileOptions | EntityApplyDamageOptions): boolean"),
        api_documentation=SCRIPT_API_DOCS.format("entity") + "#applydamage"))

    registry.register(NodeDefinition(
        type_id="action.heal_entity", title="Heal Entity", category="Actions",
        inputs=(PortDefinition("execute", "Execute", "execution"),
                PortDefinition("entity", "Entity", "data", "entity"),
                PortDefinition("amount", "Amount", "data", "number")),
        outputs=(PortDefinition("then", "Then", "execution"),),
        title_key="node.action.heal_entity", category_key="category.actions",
        description_key="node.action.heal_entity.description"))

    registry.register(NodeDefinition(
        type_id="action.send_message", title="Send Message to Player", category="Actions",
        inputs=(PortDefinition("execute", "Execute", "execution"),
                PortDefinition("player", "Player", "data", "player"),
                PortDefinition("message", "Message", "data", "string")),
        outputs=(PortDefinition("then", "Then", "execution"),),
        title_key="node.action.send_message", category_key="category.actions",
        description_key="node.action.send_message.description",
        api_reference="Player.sendMessage",
        api_signature=("sendMessage(message: (RawMessage | string)[] | "
                       "RawMessage | string): void"),
        api_documentation=SCRIPT_API_DOCS.format("player") + "#sendmessage"))

    _register_script_api_nodes(registry)
    _register_event_nodes(registry)
    _register_function_nodes(registry)
    _configure_event_outputs(registry)


def _register_script_api_nodes(registry: NodeRegistry) -> None:
    """Register a prioritized, data-driven set of documented Script API nodes."""
    execution: PortKind = "execution"
    catalog = (
        ("data.dimension_light_level", "node.api.dimension_light_level",
         (("dimension", "dimension"), ("location", "vector3")),
         (("light_level", "number"),),
         "Dimension.getLightLevel",
         "getLightLevel(location: Vector3): number", "dimension#getlightlevel"),
        ("data.dimension_sky_light_level", "node.api.dimension_sky_light_level",
         (("dimension", "dimension"), ("location", "vector3")),
         (("light_level", "number"),),
         "Dimension.getSkyLightLevel",
         "getSkyLightLevel(location: Vector3): number", "dimension#getskylightlevel"),
        ("data.dimension_get_block_above", "node.api.dimension_get_block_above",
         (("dimension", "dimension"), ("location", "vector3")), (("block", "block"),),
         "Dimension.getBlockAbove",
         "getBlockAbove(location: Vector3, options?: BlockSearchOptions): Block | undefined",
         "dimension#getblockabove"),
        ("data.dimension_get_block_below", "node.api.dimension_get_block_below",
         (("dimension", "dimension"), ("location", "vector3")), (("block", "block"),),
         "Dimension.getBlockBelow",
         "getBlockBelow(location: Vector3, options?: BlockSearchOptions): Block | undefined",
         "dimension#getblockbelow"),
        ("data.block_has_tag", "node.api.block_has_tag",
         (("block", "block"), ("tag", "string")), (("matches", "boolean"),),
         "Block.hasTag", "hasTag(tag: string): boolean", "block#hastag"),
        ("data.block_matches", "node.api.block_matches",
         (("block", "block"), ("block_name", "string")), (("matches", "boolean"),),
         "Block.matches",
         "matches(blockName: string, states?: Record<string, boolean | number | string>): boolean",
         "block#matches"),
        ("data.block_get_light_level", "node.api.block_get_light_level",
         (("block", "block"),), (("light_level", "number"),),
         "Block.getLightLevel", "getLightLevel(): number", "block#getlightlevel"),
        ("data.block_get_sky_light_level", "node.api.block_get_sky_light_level",
         (("block", "block"),), (("light_level", "number"),),
         "Block.getSkyLightLevel", "getSkyLightLevel(): number", "block#getskylightlevel"),
        ("data.block_get_redstone_power", "node.api.block_get_redstone_power",
         (("block", "block"),), (("power", "number"),),
         "Block.getRedstonePower", "getRedstonePower(): number | undefined",
         "block#getredstonepower"),
        ("data.block_get_item_stack", "node.api.block_get_item_stack",
         (("block", "block"),), (("item", "item"),),
         "Block.getItemStack",
         "getItemStack(amount?: number, withData?: boolean): ItemStack | undefined",
         "block#getitemstack"),
        ("data.item_has_tag", "node.api.item_has_tag",
         (("item", "item"), ("tag", "string")), (("matches", "boolean"),),
         "ItemStack.hasTag", "hasTag(tag: string): boolean", "itemstack#hastag"),
        ("data.item_is_stackable_with", "node.api.item_is_stackable_with",
         (("item", "item"), ("other_item", "item")), (("matches", "boolean"),),
         "ItemStack.isStackableWith",
         "isStackableWith(itemStack: ItemStack): boolean", "itemstack#isstackablewith"),
        ("data.item_clone", "node.api.item_clone",
         (("item", "item"),), (("clone", "item"),),
         "ItemStack.clone", "clone(): ItemStack", "itemstack#clone"),
        ("data.entity_has_tag", "node.api.entity_has_tag",
         (("entity", "entity"), ("tag", "string")), (("matches", "boolean"),),
         "Entity.hasTag", "hasTag(tag: string): boolean", "entity#hastag"),
        ("data.entity_has_component", "node.api.entity_has_component",
         (("entity", "entity"), ("component_id", "string")), (("matches", "boolean"),),
         "Entity.hasComponent", "hasComponent(componentId: string): boolean",
         "entity#hascomponent"),
        ("data.entity_get_dynamic_property", "node.api.entity_get_dynamic_property",
         (("entity", "entity"), ("identifier", "string")),
         (("value", "dynamic_property_value"),),
         "Entity.getDynamicProperty",
         "getDynamicProperty(identifier: string): boolean | number | string | Vector3 | undefined",
         "entity#getdynamicproperty"),
        ("data.entity_get_property", "node.api.entity_get_property",
         (("entity", "entity"), ("identifier", "string")), (("value", "scalar"),),
         "Entity.getProperty",
         "getProperty(identifier: string): boolean | number | string | undefined",
         "entity#getproperty"),
        ("data.world_get_dynamic_property", "node.api.world_get_dynamic_property",
         (("identifier", "string"),), (("value", "dynamic_property_value"),),
         "World.getDynamicProperty",
         "getDynamicProperty(identifier: string): boolean | number | string | Vector3 | undefined",
         "world#getdynamicproperty"),
        ("data.system_current_tick", "node.api.system_current_tick",
         (), (("tick", "number"),),
         "System.currentTick", "currentTick: number", "system#currenttick"),
        ("action.entity_apply_impulse", "node.api.entity_apply_impulse",
         (("entity", "entity"), ("impulse", "vector3")), (("then", execution),),
         "Entity.applyImpulse", "applyImpulse(vector: Vector3): void", "entity#applyimpulse"),
        ("action.entity_add_tag", "node.api.entity_add_tag",
         (("entity", "entity"), ("tag", "string")),
         (("then", execution), ("added", "boolean")),
         "Entity.addTag", "addTag(tag: string): boolean", "entity#addtag"),
        ("action.entity_remove_tag", "node.api.entity_remove_tag",
         (("entity", "entity"), ("tag", "string")),
         (("then", execution), ("removed", "boolean")),
         "Entity.removeTag", "removeTag(tag: string): boolean", "entity#removetag"),
        ("action.entity_kill", "node.api.entity_kill",
         (("entity", "entity"),), (("then", execution), ("killed", "boolean")),
         "Entity.kill", "kill(): boolean", "entity#kill"),
        ("action.entity_try_teleport", "node.api.entity_try_teleport",
         (("entity", "entity"), ("location", "vector3")),
         (("then", execution), ("succeeded", "boolean")),
         "Entity.tryTeleport",
         "tryTeleport(location: Vector3, teleportOptions?: TeleportOptions): boolean",
         "entity#tryteleport"),
        ("action.entity_extinguish_fire", "node.api.entity_extinguish_fire",
         (("entity", "entity"),), (("then", execution), ("was_on_fire", "boolean")),
         "Entity.extinguishFire", "extinguishFire(useEffects?: boolean): boolean",
         "entity#extinguishfire"),
        ("action.entity_set_on_fire", "node.api.entity_set_on_fire",
         (("entity", "entity"), ("seconds", "number")), (("then", execution), ("set", "boolean")),
         "Entity.setOnFire",
         "setOnFire(seconds: number, useEffects?: boolean): boolean",
         "entity#setonfire"),
        ("action.entity_look_at", "node.api.entity_look_at",
         (("entity", "entity"), ("location", "vector3")), (("then", execution),),
         "Entity.lookAt", "lookAt(targetLocation: Vector3): void", "entity#lookat"),
        ("action.entity_clear_velocity", "node.api.entity_clear_velocity",
         (("entity", "entity"),), (("then", execution),),
         "Entity.clearVelocity", "clearVelocity(): void", "entity#clearvelocity"),
        ("action.entity_set_rotation", "node.api.entity_set_rotation",
         (("entity", "entity"), ("rotation", "vector2")), (("then", execution),),
         "Entity.setRotation", "setRotation(rotation: Vector2): void",
         "entity#setrotation"),
        ("action.entity_remove_effect", "node.api.entity_remove_effect",
         (("entity", "entity"), ("effect_type", "string")),
         (("then", execution), ("removed", "boolean")),
         "Entity.removeEffect", "removeEffect(effectType: EffectType | string): boolean",
         "entity#removeeffect"),
        ("action.entity_set_property", "node.api.entity_set_property",
         (("entity", "entity"), ("identifier", "string"), ("value", "scalar")),
         (("then", execution),),
         "Entity.setProperty",
         "setProperty(identifier: string, value: boolean | number | string): void",
         "entity#setproperty"),
        ("action.entity_set_dynamic_property", "node.api.entity_set_dynamic_property",
         (("entity", "entity"), ("identifier", "string"),
          ("value", "dynamic_property_value")),
         (("then", execution),),
         "Entity.setDynamicProperty",
         "setDynamicProperty(identifier: string, value?: boolean | number | string | Vector3): void",
         "entity#setdynamicproperty"),
        ("action.entity_remove", "node.api.entity_remove",
         (("entity", "entity"),), (("then", execution),),
         "Entity.remove", "remove(): void", "entity#remove"),
        ("action.player_add_experience", "node.api.player_add_experience",
         (("player", "player"), ("amount", "number")),
         (("then", execution), ("experience", "number")),
         "Player.addExperience", "addExperience(amount: number): number",
         "player#addexperience"),
        ("action.player_reset_level", "node.api.player_reset_level",
         (("player", "player"),), (("then", execution),),
         "Player.resetLevel", "resetLevel(): void", "player#resetlevel"),
        ("action.player_start_item_cooldown", "node.api.player_start_item_cooldown",
         (("player", "player"), ("cooldown_category", "string"), ("tick_duration", "number")),
         (("then", execution),),
         "Player.startItemCooldown",
         "startItemCooldown(cooldownCategory: string, tickDuration: number): void",
         "player#startitemcooldown"),
        ("action.player_set_game_mode", "node.api.player_set_game_mode",
         (("player", "player"), ("game_mode", "game_mode")), (("then", execution),),
         "Player.setGameMode", "setGameMode(gameMode?: GameMode): void",
         "player#setgamemode"),
        ("action.player_stop_music", "node.api.player_stop_music",
         (("player", "player"),), (("then", execution),),
         "Player.stopMusic", "stopMusic(): void", "player#stopmusic"),
        ("action.player_play_sound", "node.api.player_play_sound",
         (("player", "player"), ("sound_id", "string")), (("then", execution),),
         "Player.playSound",
         "playSound(soundId: SoundDefinition | string, soundOptions?: PlayerSoundOptions): SoundInstance",
         "player#playsound"),
        ("action.block_set_waterlogged", "node.api.block_set_waterlogged",
         (("block", "block"), ("waterlogged", "boolean")), (("then", execution),),
         "Block.setWaterlogged", "setWaterlogged(isWaterlogged: boolean): void",
         "block#setwaterlogged"),
        ("action.dimension_create_explosion", "node.api.dimension_create_explosion",
         (("dimension", "dimension"), ("location", "vector3"), ("radius", "number")),
         (("then", execution), ("created", "boolean")),
         "Dimension.createExplosion",
         "createExplosion(location: Vector3, radius: number, explosionOptions?: ExplosionOptions): boolean",
         "dimension#createexplosion"),
        ("action.dimension_spawn_particle", "node.api.dimension_spawn_particle",
         (("dimension", "dimension"), ("effect_name", "string"), ("location", "vector3")),
         (("then", execution),),
         "Dimension.spawnParticle",
         "spawnParticle(effectName: string, location: Vector3, molangVariables?: MolangVariableMap): void",
         "dimension#spawnparticle"),
        ("action.dimension_spawn_item", "node.api.dimension_spawn_item",
         (("dimension", "dimension"), ("item", "item"), ("location", "vector3")),
         (("then", execution), ("entity", "entity")),
         "Dimension.spawnItem", "spawnItem(itemStack: ItemStack, location: Vector3): Entity",
         "dimension#spawnitem"),
        ("action.world_set_time", "node.api.world_set_time",
         (("time", "number"),), (("then", execution),),
         "World.setTimeOfDay", "setTimeOfDay(timeOfDay: number | TimeOfDay): void",
         "world#settimeofday"),
        ("action.world_set_absolute_time", "node.api.world_set_absolute_time",
         (("time", "number"),), (("then", execution),),
         "World.setAbsoluteTime", "setAbsoluteTime(absoluteTime: number): void",
         "world#setabsolutetime"),
        ("action.world_set_default_spawn_location", "node.api.world_set_default_spawn_location",
         (("location", "vector3"),), (("then", execution),),
         "World.setDefaultSpawnLocation", "setDefaultSpawnLocation(spawnLocation: Vector3): void",
         "world#setdefaultspawnlocation"),
        ("action.world_set_difficulty", "node.api.world_set_difficulty",
         (("difficulty", "difficulty"),), (("then", execution),),
         "World.setDifficulty", "setDifficulty(difficulty: Difficulty): void",
         "world#setdifficulty"),
        ("action.world_play_music", "node.api.world_play_music",
         (("track_id", "string"),), (("then", execution),),
         "World.playMusic", "playMusic(trackId: string, musicOptions?: MusicOptions): void",
         "world#playmusic"),
        ("action.world_queue_music", "node.api.world_queue_music",
         (("track_id", "string"),), (("then", execution),),
         "World.queueMusic", "queueMusic(trackId: string, musicOptions?: MusicOptions): void",
         "world#queuemusic"),
        ("action.world_stop_music", "node.api.world_stop_music",
         (), (("then", execution),),
         "World.stopMusic", "stopMusic(): void", "world#stopmusic"),
        ("action.world_set_dynamic_property", "node.api.world_set_dynamic_property",
         (("identifier", "string"), ("value", "dynamic_property_value")),
         (("then", execution),),
         "World.setDynamicProperty",
         "setDynamicProperty(identifier: string, value?: boolean | number | string | Vector3): void",
         "world#setdynamicproperty"),
        ("action.world_send_message", "node.api.world_send_message",
         (("message", "string"),), (("then", execution),),
         "World.sendMessage",
         "sendMessage(message: (RawMessage | string)[] | RawMessage | string): void",
         "world#sendmessage"),
    )
    labels = {
        "entity": "Entity", "player": "Player", "world": "World",
        "dimension": "Dimension", "location": "Location", "velocity": "Velocity",
        "rotation": "Rotation", "level": "Level", "experience": "Experience",
        "time": "Time of Day", "light_level": "Light Level", "block": "Block",
        "tag": "Tag", "matches": "Matches", "impulse": "Impulse", "then": "Then",
        "execute": "Execute", "succeeded": "Succeeded",
        "added": "Added", "removed": "Removed", "killed": "Killed",
        "was_on_fire": "Was on Fire",
        "seconds": "Seconds", "set": "Set",
        "radius": "Radius", "created": "Created", "effect_name": "Effect Name",
        "amount": "Amount", "component_id": "Component ID",
        "identifier": "Identifier", "value": "Value", "power": "Power",
        "item": "Item Stack", "other_item": "Other Item Stack", "clone": "Clone",
        "block_name": "Block Name", "effect_type": "Effect Type",
        "cooldown_category": "Cooldown Category", "tick_duration": "Tick Duration",
        "game_mode": "Game Mode", "difficulty": "Difficulty",
        "target_location": "Target Location", "track_id": "Track ID",
        "tick": "Current Tick", "entity_return": "Item Entity",
        "sound_id": "Sound ID", "message": "Message", "waterlogged": "Waterlogged",
    }
    categories = {
        "data": ("Data", "category.data"),
        "action": ("Actions", "category.actions"),
    }
    for type_id, title_key, inputs, outputs, symbol, signature, doc_anchor in catalog:
        category = type_id.split(".", 1)[0]
        category_title, category_key = categories[category]
        ports_in = tuple(
            PortDefinition(name, labels[name], "data", value_type)
            for name, value_type in inputs)
        if category == "action":
            ports_in = (PortDefinition("execute", "Execute", "execution"),) + ports_in
        ports_out = tuple(
            PortDefinition(name, labels[name],
                           execution if value_type == execution else "data",
                           "any" if value_type == execution else value_type)
            for name, value_type in outputs)
        documentation_class = symbol.split(".", 1)[0].lower()
        doc_url = SCRIPT_API_DOCS.format(documentation_class) + "#" + doc_anchor.split("#", 1)[1]
        registry.register(NodeDefinition(
            type_id=type_id,
            title=title_key.rsplit(".", 1)[-1].replace("_", " ").title(),
            category=category_title,
            inputs=ports_in,
            outputs=ports_out,
            title_key=title_key,
            category_key=category_key,
            description_key="node.api.prototype.description",
            api_reference=symbol,
            api_signature=signature,
            api_documentation=doc_url))

    registry.register(NodeDefinition(
        type_id="data.game_mode", title="Game Mode", category="Data",
        outputs=(PortDefinition("value", "Value", "data", "game_mode"),),
        default_properties={"mode": "Survival"},
        title_key="node.api.game_mode_value", category_key="category.data",
        description_key="node.api.game_mode_value.description",
        property_definitions=(PropertyDefinition(
            "mode", "property.game_mode", "choice", "Survival",
            (("Survival", "choice.game_mode.survival"),
             ("Creative", "choice.game_mode.creative"),
             ("Adventure", "choice.game_mode.adventure"),
             ("Spectator", "choice.game_mode.spectator"))),),
        display_property="mode",
        output_label_keys={"value": "port.data.game_mode.value"},
        api_reference="GameMode",
        api_signature="GameMode: Adventure | Creative | Spectator | Survival",
        api_documentation=SCRIPT_API_DOCS.format("gamemode")))

    registry.register(NodeDefinition(
        type_id="data.difficulty", title="Difficulty", category="Data",
        outputs=(PortDefinition("value", "Value", "data", "difficulty"),),
        default_properties={"difficulty": "Normal"},
        title_key="node.api.difficulty_value", category_key="category.data",
        description_key="node.api.difficulty_value.description",
        property_definitions=(PropertyDefinition(
            "difficulty", "property.difficulty", "choice", "Normal",
            (("Peaceful", "choice.difficulty.peaceful"),
             ("Easy", "choice.difficulty.easy"),
             ("Normal", "choice.difficulty.normal"),
             ("Hard", "choice.difficulty.hard"))),),
        display_property="difficulty",
        output_label_keys={"value": "port.data.difficulty.value"},
        api_reference="Difficulty",
        api_signature="Difficulty: Easy | Hard | Normal | Peaceful",
        api_documentation=SCRIPT_API_DOCS.format("difficulty")))


def _register_event_nodes(registry: NodeRegistry) -> None:
    events = (
        ("entity_load", "Entity Load", "entityLoad",
         "Entity loaded into a ticking world.",
         (("entity", "Entity", "entity"),),
         {"entity": "entity"}, "EntityLoadAfterEventSignal"),
        ("entity_start_sneaking", "Entity Start Sneaking", "entityStartSneaking",
         "An entity begins sneaking.",
         (("entity", "Entity", "entity"),),
         {"entity": "entity"}, "EntityStartSneakingAfterEventSignal"),
        ("entity_stop_sneaking", "Entity Stop Sneaking", "entityStopSneaking",
         "An entity stops sneaking.",
         (("entity", "Entity", "entity"),),
         {"entity": "entity"}, "EntityStopSneakingAfterEventSignal"),
        ("entity_hit_entity", "Entity Hit Entity", "entityHitEntity",
         "An entity hits another entity with a melee attack.",
         (("damaging_entity", "Attacking Entity", "entity"),
          ("hit_entity", "Hit Entity", "entity")),
         {"damaging_entity": "entity", "hit_entity": "entity"},
         "EntityHitEntityAfterEventSignal"),
        ("item_complete_use", "Item Complete Use", "itemCompleteUse",
         "A player completes using a chargeable item.",
         (("source", "Player", "player"), ("item_stack", "Item Stack", "item"),
          ("use_duration", "Use Duration", "number")),
         {"source": "player", "item_stack": "item", "use_duration": "number"},
         "ItemCompleteUseAfterEventSignal"),
        ("player_interact_with_block", "Player Interact With Block",
         "playerInteractWithBlock",
         "A player successfully interacts with a block.",
         (("player", "Player", "player"), ("block", "Block", "block"),
          ("block_face", "Block Face", "direction"),
          ("face_location", "Face Location", "vector3"),
          ("is_first_event", "First Event", "boolean"),
          ("before_item_stack", "Before Item Stack (Optional)", "item"),
          ("item_stack", "Item Stack (Optional)", "item")),
         {"player": "player", "block": "block", "block_face": "direction",
          "face_location": "vector3", "is_first_event": "boolean",
          "before_item_stack": "item", "item_stack": "item"},
         "PlayerInteractWithBlockAfterEventSignal"),
        ("player_interact_with_entity", "Player Interact With Entity",
         "playerInteractWithEntity",
         "A player successfully interacts with an entity.",
         (("player", "Player", "player"), ("target", "Target Entity", "entity"),
          ("before_item_stack", "Before Item Stack (Optional)", "item"),
          ("item_stack", "Item Stack (Optional)", "item")),
         {"player": "player", "target": "entity",
          "before_item_stack": "item", "item_stack": "item"},
         "PlayerInteractWithEntityAfterEventSignal"),
        ("entity_health_changed", "Entity Health Changed", "entityHealthChanged",
         "An entity's health changed. Do not modify its health from this listener.",
         (("entity", "Entity", "entity"), ("old_value", "Old Health", "number"),
          ("new_value", "New Health", "number")),
         {"entity": "entity", "old_value": "number", "new_value": "number"},
         "EntityHealthChangedAfterEventSignal"),
        ("entity_heal", "Entity Heal", "entityHeal",
         "An entity has been healed.",
         (("healed_entity", "Healed Entity", "entity"),
          ("healing", "Healing", "number"),
          ("heal_source", "Heal Source", "entity_heal_source")),
         {"healed_entity": "entity", "healing": "number",
          "heal_source": "entity_heal_source"},
         "EntityHealAfterEventSignal"),
        ("item_release_use", "Item Release Use", "itemReleaseUse",
         "A player releases a chargeable item.",
         (("source", "Player", "player"), ("item_stack", "Item Stack (Optional)", "item"),
          ("use_duration", "Use Duration", "number")),
         {"source": "player", "item_stack": "item", "use_duration": "number"},
         "ItemReleaseUseAfterEventSignal"),
        ("item_start_use", "Item Start Use", "itemStartUse",
         "A player starts charging a chargeable item.",
         (("source", "Player", "player"), ("item_stack", "Item Stack", "item"),
          ("use_duration", "Use Duration", "number")),
         {"source": "player", "item_stack": "item", "use_duration": "number"},
         "ItemStartUseAfterEventSignal"),
        ("button_push", "Button Push", "buttonPush",
         "A button is pushed. The block and dimension come from BlockEvent.",
         (("block", "Block", "block"), ("dimension", "Dimension", "dimension"),
          ("source", "Source Entity (Optional)", "entity")),
         {"block": "block", "dimension": "dimension", "source": "entity"},
         "ButtonPushAfterEventSignal"),
        ("player_dimension_change", "Player Dimension Change", "playerDimensionChange",
         "A player changes dimension.",
         (("player", "Player", "player"),
          ("from_dimension", "From Dimension", "dimension"),
          ("from_location", "From Location", "vector3"),
          ("to_dimension", "To Dimension", "dimension"),
          ("to_location", "To Location", "vector3")),
         {"player": "player", "from_dimension": "dimension",
          "from_location": "vector3", "to_dimension": "dimension",
          "to_location": "vector3"},
         "PlayerDimensionChangeAfterEventSignal"),
        ("player_game_mode_change", "Player Game Mode Change", "playerGameModeChange",
         "A player's game mode changes.",
         (("player", "Player", "player"),
          ("from_game_mode", "Previous Game Mode", "game_mode"),
          ("to_game_mode", "New Game Mode", "game_mode")),
         {"player": "player", "from_game_mode": "game_mode",
          "to_game_mode": "game_mode"},
         "PlayerGameModeChangeAfterEventSignal"),
        ("player_hotbar_selected_slot_change", "Player Hotbar Slot Change",
         "playerHotbarSelectedSlotChange",
         "A player selects a different hotbar slot.",
         (("player", "Player", "player"),
          ("new_slot_selected", "New Slot", "number"),
          ("previous_slot_selected", "Previous Slot", "number"),
          ("item_stack", "New Slot Item (Optional)", "item")),
         {"player": "player", "new_slot_selected": "number",
          "previous_slot_selected": "number", "item_stack": "item"},
         "PlayerHotbarSelectedSlotChangeAfterEventSignal"),
    )
    for event_id, title, type_name, description, values, context, signal_type in events:
        type_id = f"event.{event_id}"
        event_class = "".join(part.title() for part in event_id.split("_")) + "AfterEvent"
        outputs = (PortDefinition("then", "Then", "execution"),) + tuple(
            PortDefinition(name, label, "data", data_type)
            for name, label, data_type in values)
        registry.register(NodeDefinition(
            type_id=type_id,
            title=title,
            category="Events",
            outputs=outputs,
            context_values=context,
            description=description,
            title_key=f"node.{type_id}",
            category_key="category.events",
            description_key=f"node.{type_id}.description",
            api_reference=f"world.afterEvents.{type_name}",
            api_signature=f"WorldAfterEvents.{type_name}: {signal_type}",
            api_documentation=SCRIPT_API_LATEST_CLASS_DOCS.format(event_class)))


def _register_function_nodes(registry: NodeRegistry) -> None:
    registry.register(NodeDefinition(
        type_id="function.entry",
        title="Function Definition",
        category="Functions",
        outputs=(PortDefinition("then", "Then", "execution"),
                 PortDefinition("player", "Player", "data", "player")),
        default_properties={"name": "helper"},
        display_property="name",
        title_key="node.function.entry",
        category_key="category.functions",
        description_key="node.function.entry.description",
        property_definitions=(PropertyDefinition(
            "name", "property.function_name", "text", "helper"),)))
    registry.register(NodeDefinition(
        type_id="function.call",
        title="Call Function",
        category="Functions",
        inputs=(PortDefinition("execute", "Execute", "execution"),),
        outputs=(PortDefinition("then", "Then", "execution"),),
        default_properties={"function_name": "helper"},
        display_property="function_name",
        title_key="node.function.call",
        category_key="category.functions",
        description_key="node.function.call.description",
        property_definitions=(PropertyDefinition(
            "function_name", "property.function_name", "text", "helper"),)))
    registry.register(NodeDefinition(
        type_id="function.return",
        title="Return from Function",
        category="Functions",
        inputs=(PortDefinition("execute", "Execute", "execution"),),
        title_key="node.function.return",
        category_key="category.functions",
        description_key="node.function.return.description"))
