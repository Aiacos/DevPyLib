# DevPyLib

[![Build Status](https://github.com/Aiacos/DevPyLib/actions/workflows/ci.yml/badge.svg)](https://github.com/Aiacos/DevPyLib/actions/workflows/ci.yml)
[![Coverage](https://codecov.io/gh/Aiacos/DevPyLib/branch/master/graph/badge.svg)](https://codecov.io/gh/Aiacos/DevPyLib)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0-blue)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11-blue)](https://www.python.org/)

**DevPyLib** is an open-source toolkit for rigging, character FX and pipeline work in DCC applications. It is built around **Autodesk Maya**, with early **Houdini** tools and a **Prism Pipeline** integration.

Most rigging and CFX tooling in VFX is proprietary and stays inside the studio that wrote it. DevPyLib is the opposite: a production toolset kept in the open under AGPL-3.0, so freelancers and small studios have a maintained reference they can read, use and extend.

## Status

| Package | DCC | State |
|---|---|---|
| `mayaLib` | Maya 2024–2026 | Main library, used in production. About 43k lines of Python. |
| `houdiniLib` | Houdini | Early. Three HDAs and a few Python utilities. |
| `prismLib` | Prism Pipeline | Small. Host detection, a pre-export hook, a USD export plugin. |
| `blenderLib` | Blender | Placeholder package, no tools yet. |

### Roadmap

- **Bifrost-based rigging system for Maya.** `bifrostLib` already holds the graph API and the compound library layout (`rigging/`, `simulation/`, `usd/`, `utilities/`); the rigging compounds are the next step.
- **Houdini tools.** Grow `houdiniLib` beyond the current HDAs with rigging, CFX and pipeline tools.
- **USD integration for Blender.** Tools to move assets between Maya, Houdini and Blender through USD.

## What's inside

### mayaLib

| Module | What it does |
|---|---|
| `rigLib` | Modular rigging: `Base`/`Module` scaffolding, `Limb`, `Spine`, `Neck`, `IKChain`, `Face`, and `HumanoidRig` assembly. About 30 utility modules: controls and control shapes, IK/FK switching, foot roll, stretchy IK, space switching, pole vectors, flexiplane, scapula, skinning, deformers, proxy geometry, HumanIK mapping, MetaHuman cleanup, Unreal skeleton conversion. |
| `rigLib.math` | Vector, matrix, RBF and collision helpers, as node networks and through OpenMaya 2.0. |
| `rigLib.Ziva` | Ziva VFX helpers: tissues, bones, cloth, attachments, fibers, line of action, mirroring. |
| `rigLib.cloth` | nCloth setup, including cloth-driven muscle setups. |
| `rigLib.face` | Curve-based facial rigging: edge detection, curve projection, skin I/O, Qt widgets. |
| `ariseLib` | Extensions for the Arise rig system: matrix-based IK/FK blending, FK tentacles, and custom nodes (`Hexapod_Leg`, `Spring_Chain`, `Adv_Face`). |
| `lunaLib` | Bridge to the Luna node-based rigging framework (optional git submodule). |
| `bifrostLib` | Python API for building Bifrost graphs (nodes, ports, connections, compounds), a USD character stage builder, and compounds: tension map, paint proximity, remesh from volume, muscle intersection solver. |
| `usdLib` | Helpers to tag Maya groups with USD type, kind and purpose. |
| `fluidLib` | Maya Fluids presets built on a shared container + emitter base: `WispySmoke`, `ThickSmoke`, `Fire`, `FireSmoke`, `Explosion`. |
| `modelLib` | Mesh issue detection and fixes, automatic UV layout and transfer, an interactive quad patcher. |
| `shaderLib` | Builds shaders from texture folders for Arnold, RenderMan and 3Delight, plus USD Preview Surface; shader conversion. |
| `lookdevLib` | HDRI exposure compensation. |
| `animationLib` | BVH motion-capture importer. |
| `pipelineLib` | Naming conventions, workspace and scene-unit management, a path-validating file opener, library installer. |
| `plugin` | Maya Python API plugins: `tensionMap` (stretch/compression as vertex colours), a mesh collision deformer with bulge, and `springChainSolver`. |
| `guiLib` | The DevPyLib menu and `FunctionUI`, which builds a Qt panel from any Python function signature. |

### houdiniLib

- **HDAs**: Intersection Solver, Otis Muscle Sim, Tension Map (`houdiniLib/HDAs/`).
- **`node_serializer`**: saves a node network to JSON and rebuilds it, including parameters, expressions, keyframes and connections.
- **`build_tension_map`**: builds the tension map SOP network from Python.

### Other

- **`prismLib`**: hooks and plugins for Prism Pipeline, including a USD export setting that converts units to metres.
- **`tools/`**: standalone texture tools (gamma and colourspace conversion, channel splitting, format conversion).

## Requirements

- **Maya 2024, 2025 or 2026** (Python 3.10 / 3.11)
- **Git**
- Python packages: `numpy`, `pymel`, `GitPython` (optional)

> **Maya 2026**: PyMEL 1.5.0 from PyPI does not support it. Install [pymel 1.6.0rc2](https://github.com/iamsleepy/pymel/releases/tag/1.6.0rc2) instead.

Some modules need third-party software that is not included: Ziva VFX, Arise, Bifrost, and the Arnold, RenderMan or 3Delight renderers.

## Installation (Maya)

### 1. Clone

The default configuration expects the repository at `Documents/workspace/DevPyLib` (Windows) or `~/workspace/DevPyLib` (Linux, macOS). Any other location works if you change `DEVPYLIB_PATH` in step 3.

```bash
git clone https://github.com/Aiacos/DevPyLib.git
cd DevPyLib
git submodule update --init --recursive   # Luna and pyfrost, optional
```

### 2. Run the installer

```batch
install.bat
```

```bash
./install.sh            # copy files
./install.sh --symlink  # or symlink userSetup.py, so git pull updates it
```

For each Maya version it finds, the installer copies `mayaLib/Maya.env` to `maya/<version>/Maya.env`, and `mayaLib/userSetup.py` to `maya/scripts/`. It asks before replacing an existing `userSetup.py`. **It overwrites an existing `Maya.env`**, so back yours up first.

### 3. Check `Maya.env`

`Maya.env` ships with the Windows block active.

- **Linux / macOS**: comment out the Windows block and uncomment the block for your system.
- **Custom clone location**: set `DEVPYLIB_PATH` to your path.

| Variable | Purpose |
|---|---|
| `DEVPYLIB_PATH` | Repository root. `userSetup.py` reads it at startup. |
| `PYTHONPATH` | Set to `DEVPYLIB_PATH`. |
| `BIFROST_LIB_CONFIG_FILES` | Registers the Bifrost compound libraries in `mayaLib/bifrostLib`. |
| `DEVPYLIB_DISABLE_LUNA` | `1` (default) keeps Luna from loading. Set to `0` to use it. |

The file also contains example `MAYA_MODULE_PATH` and `MAYA_PLUG_IN_PATH` lines for unrelated plugins. Remove them or point them at your own.

### 4. Launch Maya

The **DevPyLib** menu appears, with tools grouped by discipline: Modelling, Rigging, Animation, Vfx, Lookdev.

At startup `userSetup.py` also does two things you should know about:

- It runs `pip install -r requirements.txt` in the background if a dependency is missing.
- It opens a Maya **command port on `4434`** for external tools. Remove that block from `userSetup.py` if you don't want it.

## Installation (Houdini)

Add the HDAs and the library to your Houdini environment, in a package file or in `houdini.env` (see `houdiniLib/houdini.env` for a template):

```
HOUDINI_OTLSCAN_PATH = /path/to/DevPyLib/houdiniLib/HDAs;&
PYTHONPATH = /path/to/DevPyLib;&
```

## Usage

### Rig scaffolding

```python
from mayaLib.rigLib.base.module import Base, Module

rig = Base(character_name="Hero", scale=1.0)      # top groups and global controls
arm = Module(prefix="l_arm", base_obj=rig)        # per-module groups under the rig
```

### A UI from any function

```python
from mayaLib.guiLib.base.base_ui import FunctionUI
from mayaLib.rigLib.utils.spaces import create_space_switch

FunctionUI(create_space_switch).show()   # one field per argument, tooltips from the docstring
```

This is how the DevPyLib menu is built: every public function with a docstring becomes a menu entry with its own panel.

### Bifrost graph from Python

```python
from mayaLib.bifrostLib import bifrost_api

graph = bifrost_api.create_bifrost_graph(name="myGraph")
stage = bifrost_api.get_maya_usd_stage()
```

### Fluids

```python
from mayaLib.fluidLib.smoke import WispySmoke

smoke = WispySmoke(fluid_name="chimney", base_res=64, emit_obj="emitter_GEO")
```

### Houdini: save and rebuild a network

```python
from houdiniLib.utility.node_serializer import serialize_network, deserialize_network

serialize_network("/tmp/network.json", node_path="/obj/geo1")
deserialize_network("/tmp/network.json", "/obj/geo1_copy")
```

## Design notes

- **Lazy loading.** Every package resolves its submodules on first access through `__getattr__`, so `import mayaLib` stays cheap and Ziva, Bifrost or Luna are only imported when used. `mayaLib/test/benchmark_startup.py` measures it.
- **PyMEL first.** `pymel.core` is the standard Maya interface; OpenMaya 2.0 is used where speed matters.
- **Docstrings drive the UI.** Google-style docstrings are required because the menu and tooltips are generated from them.
- **Cross-platform.** Paths go through `pathlib`; the library runs on Windows, Linux and macOS.

## Development

```bash
pip install -e ".[dev]"
pre-commit install
```

- **Lint and format**: Ruff, run by pre-commit on every commit (line length 100).
- **Types**: basedpyright in basic mode.
- **Tests**:

```bash
pytest -m "unit or not maya"      # tests that don't need a DCC; this is what CI runs
./scripts/test_with_maya.sh       # the same suite under mayapy
```

CI runs on Python 3.10 and 3.11. Tests that need a live Maya session are in `mayaLib/test/`; see [RUN_IN_MAYA.md](mayaLib/test/RUN_IN_MAYA.md).

### Contributing

1. Branch from `master`: `git checkout -b feature/my-change`
2. Follow the naming suffixes used across the rigs: `_GRP`, `_CTRL`, `_LOC`, `_JNT`
3. Write a docstring for every public function
4. Open a pull request

More in [wiki/Contributing.md](wiki/Contributing.md).

## Documentation

| | |
|---|---|
| [Wiki home](wiki/Home.md) | Overview and navigation |
| [Architecture](wiki/Architecture.md) | Design patterns and structure |
| [API reference](wiki/API-Reference.md) | Quick reference |
| [Getting started](wiki/MayaLib/Getting-Started.md) | Maya setup guide |
| [Cross-platform](wiki/Cross-Platform.md) | Platform notes |

Per-module pages: [RigLib](wiki/MayaLib/RigLib.md) · [AriseLib](wiki/MayaLib/AriseLib.md) · [LunaLib](wiki/MayaLib/LunaLib.md) · [BifrostLib](wiki/MayaLib/BifrostLib.md) · [FluidLib](wiki/MayaLib/FluidLib.md) · [ModelLib](wiki/MayaLib/ModelLib.md) · [ShaderLib](wiki/MayaLib/ShaderLib.md) · [AnimationLib](wiki/MayaLib/AnimationLib.md) · [PipelineLib](wiki/MayaLib/PipelineLib.md) · [GuiLib](wiki/MayaLib/GuiLib.md) · [HoudiniLib](wiki/HoudiniLib/Home.md) · [Houdini HDAs](wiki/HoudiniLib/HDAs.md)

Also: [CHANGELOG.md](CHANGELOG.md) · [SECURITY.md](SECURITY.md) · [scripts/README.md](scripts/README.md)

## Troubleshooting

**The menu doesn't appear.** Check the Script Editor at startup. `Warning: DEVPYLIB_PATH not set in Maya.env` means step 3 was skipped. To build the menu by hand:

```python
import mayaLib.guiLib.main_menu as mm
mm.MainMenu("/path/to/DevPyLib")
```

**Missing dependencies.**

```bash
mayapy -m pip install -r /path/to/DevPyLib/requirements.txt
```

**`GitPython not available`.** Harmless. GitPython is only needed for the optional auto-update on startup.

## License

[GNU AGPL-3.0](LICENSE)

## Author

**Lorenzo Argentieri** — Rigging, CFX and Pipeline TD · [Issues](https://github.com/Aiacos/DevPyLib/issues)
