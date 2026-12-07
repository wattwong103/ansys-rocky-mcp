"""Guards against using Rocky API methods the real API does not have.

A mock backend that implements a method the real API lacks makes an invalid
call look valid, so the defect only shows up against a real Ansys Rocky
installation. These tests pin the server to the upstream Rocky API surface
using the committed index in ``data/rocky_api_methods.json``, which is
generated from the ``ansys/pyrocky`` type stubs and needs no network access.

Refresh the index with::

    python scripts/audit_api_calls.py --write-index
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from ansys_rocky_mcp.backends import mock_backend, mock_entities

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "data" / "rocky_api_methods.json"
SRC = ROOT / "src" / "ansys_rocky_mcp"

CALL = re.compile(
    r"\.(Get|Set|Create|Import|Start|Stop|Is|Has|Add|Remove|Enable|Disable|Reset|Refresh|"
    r"Delete|Update|Open|Save|Close|Exit|Extend|Apply|Iter|Playback|Export)[A-Za-z0-9_]*\s*\("
)

#: Mock class -> the upstream Rocky class (or classes) it stands for.
MOCK_MIRRORS: dict[str, tuple[str, ...]] = {
    "MockRockyApplication": ("RockyApiApplication",),
    "MockProject": ("RAProject",),
    "MockStudy": ("RAStudy",),
    "MockParticle": ("RAParticle",),
    "MockParticleInlet": ("RAParticleInlet",),
    "MockParticleInletProperties": ("RAParticleInletProperties",),
    "MockOutlet": ("RAOutlet",),
    "MockSurface": ("RACircularSurface", "RARectangularSurface"),
    "MockWall": ("RAWall",),
    "MockDomainSettings": ("RADomainSettings",),
    "MockSimulatorRun": ("RASimulatorRun",),
    "MockMotionFrame": ("RAMotionFrame",),
    "MockMotionFrameSource": ("RAMotionFrameSource",),
    "MockUserProcessCollection": ("RAUserProcessCollection",),
    "MockSelectionProcess": ("RACylinderProcess", "RACubeProcess"),
    "MockCylinderProcess": ("RACylinderProcess",),
    "MockCubeProcess": ("RACubeProcess",),
    "MockParticlesProcess": ("RAGridProcessElementItem", "RAProcessElementItem"),
    "MockExportToolkit": ("RAExportToolkit",),
    "MockPhysics": ("RAPhysics",),
    "MockSolidMaterial": ("RASolidMaterial",),
    "MockMaterialCollection": ("RAMaterialCollection",),
    "MockMaterialsInteraction": ("RAMaterialsInteraction",),
    "MockMaterialsInteractionCollection": ("RAMaterialsInteractionCollection",),
    "MockParticleCollection": ("RAParticleCollection",),
    "MockInletsOutletsCollection": ("RAInletsOutletsCollection",),
    "MockParticleInletPropertiesList": ("RAParticleInletPropertiesList",),
    "MockSizeDistribution": ("RASizeDistribution",),
    "MockSizeDistributionList": ("RASizeDistributionList",),
    "MockConveyor": ("RAFeedConveyor", "RAReceivingConveyor"),
    "MockFluidMaterial": ("RAFluidMaterial",),
    "MockSphSettings": ("RASPHSettings",),
    "MockFluidInlet": ("RAFluidInlet",),
    "MockGeometryCollection": ("RAGeometryCollection",),
    "MockFilterProcess": ("RAFilterProcess",),
    "MockEulerianStatistics": ("RAEulerianStatistics",),
    # The grid function classes have no class of their own upstream; they
    # implement the kraken20 KAGrid interface.
    "MockEulerianGridFunction": (),
    "MockGeometryGridFunction": (),
    "MockGridFunction": (),
    "MockNewtonianRheology": ("RANewtonianRheologicalModel",),
    "MockHerschelBulkleyRheology": ("RAHerschelBulkleyRheologicalModel",),
    "MockSizeDistributionEntry": ("RASizeDistribution",),
    "MockVolumetricInlet": ("RAVolumetricInlet",),
    "MockExecutionSettings": ("RALocalExecutionSettings",),
    "MockMpiSettings": ("RAMpiSettings",),
    "MockFeedConveyor": ("RAFeedConveyor",),
    "MockReceivingConveyor": ("RAReceivingConveyor",),
}

#: Methods that exist on a sci20/kraken20 base class the stubs only reference.
EXTERNAL_BASE = {"GetName", "SetName"}

#: Methods the mock adds on purpose, with the reason for each.
MOCK_ONLY: dict[str, set[str]] = {
    "MockRockyApplication": {"Exit"},
    "MockStudy": {"SetMockSpeed", "to_dict"},
    "MockParticleInlet": {"GetParticle"},
    "MockSurface": {"GetKind"},
    "MockWall": {"GetFilename"},
    "MockMotionFrame": {"GetAppliedTo"},
    "MockSelectionProcess": {"GetCurve", "GetNumpyCurve"},
    "MockCylinderProcess": {"GetCurve", "GetNumpyCurve"},
    "MockCubeProcess": {"GetCurve", "GetNumpyCurve"},
    "MockParticlesProcess": {
        "GRID_FUNCTION_NAMES",
        "GetNumberOfParticles",
        "GetNumpyCurve",
        # GetNumberOfNodes comes from the kraken20 KAGrid base class that
        # the upstream grid process element inherits.
        "GetNumberOfNodes",
    },
    # The kraken20 KAGrid interface a grid function exposes.
    "MockEulerianGridFunction": {
        "GetArray",
        "GetLocation",
        "GetName",
        "GetNumberOfElements",
    },
    "MockGeometryGridFunction": {
        "GetArray",
        "GetLocation",
        "GetMax",
        "GetMin",
        "GetName",
        "GetNumberOfElements",
    },
}


@pytest.fixture(scope="module")
def index() -> dict:
    """Return the committed upstream Rocky API index."""
    return json.loads(INDEX.read_text(encoding="utf-8"))


#: Methods that exist at runtime but are not declared in the upstream stubs.
#: They come from base classes the stubs only reference.
INHERITED: set[str] = set()


@pytest.fixture(scope="module")
def upstream_classes(index: dict) -> dict[str, set[str]]:
    """Return the upstream method names per class."""
    INHERITED.update(index.get("inherited", []))
    return {name: set(methods) for name, methods in index["classes"].items()}


def _called_methods() -> set[str]:
    """Return every Rocky-style call made by the real-API-facing code."""
    files = list((SRC / "tools").rglob("*.py"))
    files.append(SRC / "backends" / "pyrocky_backend.py")
    used: set[str] = set()
    for path in files:
        for match in CALL.finditer(path.read_text(encoding="utf-8")):
            used.add(match.group(0).lstrip(".").rstrip("( \t").strip())
    return used


def test_index_is_populated(index: dict) -> None:
    """The committed index holds the upstream Rocky API surface."""
    assert index["method_count"] > 1000
    assert len(index["methods"]) == index["method_count"]
    assert "RAProject" in index["classes"]
    assert "RAStudy" in index["classes"]


def test_every_real_api_call_exists_upstream(index: dict) -> None:
    """Every Rocky call in the tools layer exists in the upstream API."""
    upstream = set(index["methods"]) | set(index["inherited"])
    unknown = sorted(_called_methods() - upstream)
    assert not unknown, "These Rocky API calls do not exist upstream: " + ", ".join(unknown)


@pytest.mark.parametrize("mock_class,mirrors", sorted(MOCK_MIRRORS.items()))
def test_mock_methods_belong_to_their_upstream_class(
    mock_class: str, mirrors: tuple[str, ...], upstream_classes: dict[str, set[str]]
) -> None:
    """A mock class only exposes methods its upstream counterpart has.

    This is the defect class that broke ``rocky_create_selection`` and
    ``rocky_list_processes``: the mock had ``GetUserProcessCollection`` on the
    study, while upstream it belongs to the project.
    """
    mock = getattr(mock_entities, mock_class, None) or getattr(mock_backend, mock_class)
    allowed: set[str] = set(EXTERNAL_BASE) | set(INHERITED)
    for mirror in mirrors:
        allowed |= upstream_classes.get(mirror, set())
    allowed |= MOCK_ONLY.get(mock_class, set())
    own = {name for name in dir(mock) if not name.startswith("_")}
    unexpected = sorted(own - allowed)
    assert not unexpected, (
        f"{mock_class} exposes {unexpected}, which {mirrors} do not provide upstream."
    )


def test_user_process_collection_lives_on_the_project(index: dict) -> None:
    """The collection is a project member; the study has no such method."""
    classes = index["classes"]
    assert "GetUserProcessCollection" in classes["RAProject"]
    assert "GetUserProcessCollection" not in classes["RAStudy"]

    study = mock_backend.MockRockyApplication().CreateProject().GetStudy()
    assert not hasattr(study, "GetUserProcessCollection")


def test_cube_selections_have_no_final_angle(index: dict) -> None:
    """Only cylinder selections carry a final angle."""
    classes = index["classes"]
    assert "SetFinalAngle" in classes["RACylinderProcess"]
    assert "SetFinalAngle" not in classes["RACubeProcess"]

    assert hasattr(mock_backend.MockCylinderProcess, "SetFinalAngle")
    assert not hasattr(mock_backend.MockCubeProcess, "SetFinalAngle")
