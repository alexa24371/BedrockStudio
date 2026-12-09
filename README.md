# Bedrock Studio

Bedrock Studio is a Windows desktop visual editor for designing Minecraft Bedrock add-on logic as node graphs. It is an early-stage development project built with Python and PySide6.

## Run the application

Requirements: Python 3.11 or newer.

```powershell
python -m pip install -r requirements.txt
python main.py
```

## Project status

The editor and project model are usable for authoring and saving visual graphs. The compiler currently validates graphs and emits an intermediate representation (IR); **it does not yet generate executable JavaScript, Bedrock JSON, or a distributable `.mcaddon`**. The Script API catalog is broadening but remains partial. API references and types are documentation-informed; generated output has not been validated in Minecraft.

### Implemented

- **Visual graph editing:** draggable nodes and typed execution/data wires; multi-select, duplicate, delete, reconnect wire endpoints, zoom-to-fit, and undo/redo for graph edits.
- **Projects and graph files:** create virtual folders and named graph files in the Project Manager. Each graph opens in its own tab and is saved with the `.bsp` project. The default graph file is `scripts/main` (no extension).
- **Reusable graph functions:** function entry, call, and return nodes; the IR resolves function calls across graph files and reports missing, duplicate, or invalid names. Function nodes do not yet execute as generated code.
- **Starter graph:** `On Player Spawn` flows through an `If` conditioned on `initial_spawn`; the true path sends the exact text `Hello, Welcome to this world!` to that player.
- **Graph data and flow:** constants, comparisons, Boolean operations, conditional branches, and class-specific attribute readers with selectable, typed output ports. Output visibility is configurable in the Inspector; hiding a connected port removes its wire and is undoable.
- **Bedrock-oriented nodes:** documented event listeners and data/action nodes covering common Entity, Player, Block, ItemStack, Dimension, World, and System operations. Definitions include API signatures and documentation links where available. Attribute readers consolidate related properties rather than creating a separate node for every property.
- **Project and workspace settings:** `.bsp` save/load, window geometry and dock-layout persistence, reset-layout action, and View-menu actions to reopen the Node Library, Project Manager, or Inspector.
- **Localization:** English and Traditional Chinese, English fallback for missing locale entries, and a persisted in-app language selector.
- **Editor usability:** node descriptions and API details in the Inspector; inline previews for suitable node properties; a scrollable Inspector; and a small placement offset for nodes added at the same position.
- **Intermediate output:** graph validation and JSON IR export, including event context, connection kinds, function targets, and documented API metadata.

### API coverage notes

Some current documented examples include Entity tag/component and property operations, teleport/impulse/fire/effect/rotation actions, Player experience/cooldown/game-mode/music/sound actions, Block matching/light/tag/item-stack operations, Dimension block/light/entity spawning operations, World time/difficulty/music/message/dynamic-property operations, and System tick access. Event listeners include player spawn/join/leave, entity spawn/hurt/death/load/heal/health changes/sneaking/hits, item use/charge events, block interactions, button pushes, and player dimension/game-mode/hotbar changes.

This is a prioritized subset, not an exhaustive catalogue. Complex APIs may not yet have suitable node representations. The World singleton is exposed through **Get World Attribute** (with no World input); World-wide actions do not request a World object. Event output ports reflect their event payloads, and only events that actually provide a dimension expose one.

## Development checks

Run the unit tests and Python compile check from the project directory:

```powershell
python -m unittest discover -v
python -m compileall -q core nodes ui app tests
```

Run an offscreen startup smoke test in PowerShell:

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
python -c "from app.application import create_application; app, window = create_application(); app.processEvents(); assert window.isVisible(); window.close(); app.processEvents()"
```

At the latest recorded verification, all 56 unit tests passed, the compile check passed, and the offscreen startup smoke test passed. Automated tests do not replace interactive visual QA or in-game validation.

## Roadmap

The sequence below is intended to move from a reliable graph model to validated, distributable add-ons. Keep each milestone scoped, tested, and explicit about unsupported nodes.

### P0 — Define and implement a code-generation vertical slice

- [ ] Specify the first supported Bedrock target/runtime version and the generated pack structure.
- [ ] Define a node-lowering contract from validated graph IR to generated source, including explicit diagnostics for unsupported nodes and invalid execution paths.
- [ ] Generate a minimal script pack for a small supported subset: player-spawn listener, `initial_spawn` condition, and player message.
- [ ] Add golden tests for generated files and verify that unsupported graph nodes fail with actionable errors rather than silently producing incomplete output.

**Done when:** a saved starter project generates deterministic pack files, and an automated test verifies the emitted listener, condition, message, and manifest/dependency metadata.

### P1 — Make reusable functions executable

- [ ] Define function inputs, outputs/return behavior, and call semantics in the graph model.
- [ ] Lower calls across graph files to valid generated functions; handle recursion/cycles deliberately.
- [ ] Validate entry/return structure and report errors in the Inspector or application status UI.

**Done when:** a function defined in one graph file can be called from another, and a generated-code test confirms its parameters and result flow.

### P1 — Verify and extend the Script API catalog

- [ ] Audit every registered API signature, parameter type, optional argument, return type, and event payload against current Microsoft Learn stable documentation.
- [ ] Prioritize frequently used APIs and common event listeners; track experimental APIs separately and label them clearly.
- [ ] Add focused tests for each new node's signature, port types, event context, and documentation reference.
- [ ] Do not advertise complete API coverage or compatibility based only on documentation metadata.

**Done when:** catalog entries have traceable documentation and tests, and unverified or unsupported operations are clearly identified.

### P2 — Expand graph-language capabilities

- [ ] Add iteration and collection nodes needed for common Bedrock patterns, with explicit execution and data semantics.
- [ ] Add a practical way to query/filter players, entities, and blocks without inventing undocumented API behavior.
- [ ] Design node versioning/migration only when a real project-format or generator need appears.

**Done when:** representative collection workflows can be authored, validated, and covered by IR and generation tests.

### P2 — Support Bedrock data and add-on packaging

- [ ] Define version-aware schemas and validation for entity, item, block, and other supported pack JSON.
- [ ] Generate the selected pack contents and assemble a `.mcaddon` with a clear build report.
- [ ] Keep component/API support explicit; reject unknown or invalid fields rather than implying full Bedrock coverage.

**Done when:** a sample project builds a structurally valid pack, reports its target version, and passes automated schema/package checks.

### P3 — Validate with Minecraft and improve authoring feedback

- [ ] Create a small set of test worlds/packs for generated features and record manual in-game test steps.
- [ ] Add editor diagnostics that connect compile errors to the relevant graph, node, or port.
- [ ] Perform interactive Windows QA for localization, dock restoration, large graphs, and project save/load.

**Done when:** each supported generated feature has a repeatable in-game validation result and useful editor-side failure reporting.

## Documentation references

- [Microsoft Learn: stable `@minecraft/server` Script API](https://learn.microsoft.com/en-us/minecraft/creator/scriptapi/minecraft/server/world?view=minecraft-bedrock-stable)
- [Jayly generated Script API v26.60 reference](https://jaylydev.github.io/scriptapi-docs/latest/classes/_minecraft_server.PlayerSpawnAfterEvent.html) (useful cross-reference; generated scripts and runtime behavior still require validation)
