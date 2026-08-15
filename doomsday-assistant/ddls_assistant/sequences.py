"""Default click sequences for Doomsday: Last Survivors UI flows.

Each step maps to a named calibration point. Players record real screen
positions on their emulator or PC client so the same routine works across
resolutions without reading game memory.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal


StepKind = Literal["click", "pause"]


@dataclass(frozen=True)
class SequenceStep:
    id: str
    label: str
    hint: str
    kind: StepKind = "click"
    required: bool = True
    pause_ms: tuple[int, int] | None = None
    repeat_from_settings: str | None = None


@dataclass(frozen=True)
class Sequence:
    id: str
    name: str
    summary: str
    steps: tuple[SequenceStep, ...] = field(default_factory=tuple)


GATHER = Sequence(
    id="gather",
    name="Gather",
    summary="Search a resource node, open it, and dispatch a gather march.",
    steps=(
        SequenceStep(
            id="world_map",
            label="World map",
            hint="The globe / map button if you start inside the shelter.",
            required=False,
        ),
        SequenceStep(
            id="search_button",
            label="Search",
            hint="Magnifying glass used to find resource nodes on the region map.",
        ),
        SequenceStep(
            id="resource_type",
            label="Resource type",
            hint="Food, wood, metal, or oil tab — calibrate the type you want to farm.",
        ),
        SequenceStep(
            id="search_go",
            label="Search confirm",
            hint="The Search / Go control that jumps the camera to a node.",
        ),
        SequenceStep(
            id="resource_node",
            label="Resource node",
            hint="The node itself after search. Often near the center of the map view.",
        ),
        SequenceStep(
            id="gather_action",
            label="Gather",
            hint="Gather button on the node panel.",
        ),
        SequenceStep(
            id="troop_confirm",
            label="Confirm march",
            hint="Deploy / March confirm after troops are selected.",
        ),
    ),
)

HELP = Sequence(
    id="help",
    name="Alliance help",
    summary="Tap Help All so alliance construction and research timers drop.",
    steps=(
        SequenceStep(
            id="help_hud",
            label="Help icon (HUD)",
            hint="Hand icon on the shelter HUD. Prefer this if it is visible.",
            required=False,
        ),
        SequenceStep(
            id="alliance_button",
            label="Alliance",
            hint="Alliance button (lower right on most layouts). Used if the HUD icon is hidden.",
            required=False,
        ),
        SequenceStep(
            id="help_tab",
            label="Help tab",
            hint="Help tab inside the alliance panel.",
            required=False,
        ),
        SequenceStep(
            id="help_all",
            label="Help all",
            hint="Help All control. Calibrate this or the HUD icon — at least one is required.",
            required=False,
        ),
    ),
)

DONATE = Sequence(
    id="donate",
    name="Alliance donate",
    summary="Open alliance tech and donate to the recommended research.",
    steps=(
        SequenceStep(
            id="alliance_button",
            label="Alliance",
            hint="Alliance button on the HUD.",
        ),
        SequenceStep(
            id="tech_tab",
            label="Technology tab",
            hint="Technology tab inside the alliance panel.",
        ),
        SequenceStep(
            id="recommended_tech",
            label="Recommended tech",
            hint="The flagged / recommended research row. Skip if donate already targets it.",
            required=False,
        ),
        SequenceStep(
            id="donate_button",
            label="Donate",
            hint="Donate button. Repeated according to Settings → donation count.",
            repeat_from_settings="donate_repeats",
        ),
        SequenceStep(
            id="close_panel",
            label="Close panel",
            hint="X / back to leave the alliance panel.",
            required=False,
        ),
    ),
)

RALLY = Sequence(
    id="rally",
    name="Set rally",
    summary="Open a target, start a rally, and confirm the march.",
    steps=(
        SequenceStep(
            id="target",
            label="Rally target",
            hint="Enemy shelter, boss, or rally flag you want to start on.",
        ),
        SequenceStep(
            id="rally_button",
            label="Rally",
            hint="Rally action on the target panel.",
        ),
        SequenceStep(
            id="rally_wait",
            label="Wait time (optional)",
            hint="Departure delay control if you change rally wait from the default.",
            required=False,
        ),
        SequenceStep(
            id="rally_confirm",
            label="Confirm rally",
            hint="March / Launch confirm after troop selection.",
        ),
    ),
)

SEQUENCES: dict[str, Sequence] = {
    seq.id: seq for seq in (GATHER, HELP, DONATE, RALLY)
}


def point_key(sequence_id: str, step_id: str) -> str:
    return f"{sequence_id}.{step_id}"


def all_point_keys() -> list[str]:
    keys: list[str] = []
    seen: set[str] = set()
    for seq in SEQUENCES.values():
        for step in seq.steps:
            key = point_key(seq.id, step.id)
            # Shared labels such as alliance_button still get per-sequence keys
            # so layouts can differ, but donate/help can copy from each other.
            if key not in seen:
                seen.add(key)
                keys.append(key)
    return keys
