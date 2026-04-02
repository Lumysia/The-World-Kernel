"""Deterministic minimal village simulation for the web demo.

The simulation is intentionally small, authoritative, in-memory,
and separate from the kernel's domain model.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from random import Random


PHASE_DAWN = "dawn"
PHASE_DAY = "day"
PHASE_DUSK = "dusk"
PHASE_NIGHT = "night"

STEP_MINUTES = 15


def _new_npc_state_dict() -> dict[str, VillageNpcState]:
    return {}


def _new_demo_event_list() -> list[DemoEvent]:
    return []


def _new_str_set() -> set[str]:
    return set()


@dataclass(frozen=True)
class DemoEvent:
    event_id: str
    timestamp: str
    scene_id: str
    summary: str
    event_kind: str
    related_entity_ids: tuple[str, ...] = ()
    observed_npc_ids: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "event_id": self.event_id,
            "timestamp": self.timestamp,
            "scene_id": self.scene_id,
            "summary": self.summary,
            "event_kind": self.event_kind,
            "related_entity_ids": list(self.related_entity_ids),
            "observed_npc_ids": list(self.observed_npc_ids),
            "keywords": list(self.keywords),
        }


@dataclass(frozen=True)
class VillageNpcDefinition:
    npc_id: str
    name: str
    role: str
    home: tuple[int, int]
    workplace: tuple[int, int]
    role_summary: str
    traits: tuple[str, ...]
    facts: tuple[str, ...]
    routine: dict[str, tuple[tuple[int, int], ...]]


@dataclass
class VillageNpcState:
    definition: VillageNpcDefinition
    position: tuple[int, int]

    def to_dict(self, phase: str, target: tuple[int, int]) -> dict[str, object]:
        return {
            "npc_id": self.definition.npc_id,
            "name": self.definition.name,
            "role": self.definition.role,
            "position": {"x": self.position[0], "y": self.position[1]},
            "phase": phase,
            "target": {"x": target[0], "y": target[1]},
            "traits": list(self.definition.traits),
            "facts": list(self.definition.facts),
        }


@dataclass(frozen=True)
class VillageDefinition:
    seed: int
    width: int
    height: int
    tiles: tuple[str, ...]
    scene_titles: dict[str, str]
    landmarks: dict[str, tuple[int, int]]
    npcs: tuple[VillageNpcDefinition, ...]

    def tile_at(self, x: int, y: int) -> str:
        return self.tiles[y * self.width + x]

    def to_tile_rows(self) -> list[list[str]]:
        return [
            [self.tile_at(x, y) for x in range(self.width)]
            for y in range(self.height)
        ]


def generate_village(seed: int = 7) -> VillageDefinition:
    random = Random(seed)
    width = 14
    height = 10
    grid = [["grass" for _ in range(width)] for _ in range(height)]

    for x in range(width):
        grid[5][x] = "path"
    for y in range(height):
        grid[y][6] = "path"
    for x in range(2, 11):
        grid[2][x] = "path"

    grid[0][6] = "gate"
    grid[9][6] = "field"
    grid[5][6] = "plaza"
    grid[4][8] = "forge"
    grid[4][4] = "bakery"
    grid[7][10] = "tavern"
    grid[8][3] = "garden"
    grid[9][10] = "house"
    grid[8][10] = "house"
    grid[8][2] = "house"
    grid[3][9] = "house"
    grid[3][3] = "house"

    for y in range(1, 4):
        grid[y][12] = "water"
    for y in range(height):
        if y not in {5, 6}:
            grid[y][0] = "tree"
    for _ in range(6):
        x = random.randint(1, width - 2)
        y = random.randint(0, height - 1)
        if grid[y][x] == "grass":
            grid[y][x] = "tree"

    landmarks = {
        "scene.gate": (6, 0),
        "scene.plaza": (6, 5),
        "scene.forge": (8, 4),
        "scene.bakery": (4, 4),
        "scene.field": (6, 9),
        "scene.tavern": (10, 7),
        "scene.garden": (3, 8),
    }
    scene_titles = {
        "scene.gate": "North Gate",
        "scene.plaza": "Village Plaza",
        "scene.forge": "Mira's Forge",
        "scene.bakery": "Morning Bakery",
        "scene.field": "Southern Field",
        "scene.tavern": "Lantern Tavern",
        "scene.garden": "Herb Garden",
    }

    npcs = (
        _npc_definition(
            npc_id="npc.blacksmith.mira",
            name="Mira",
            role="blacksmith",
            home=(9, 8),
            workplace=(8, 4),
            role_summary="Keeps tools and hinges in good repair for the village.",
            traits=("focused", "practical"),
            facts=(
                "Mira works the forge near the plaza.",
                "Mira values punctual repairs and sturdy tools.",
            ),
            dawn=((7, 5), (8, 4), (8, 5), (7, 5)),
            day=((8, 4), (7, 5), (8, 4), (6, 5)),
            dusk=((6, 5), (8, 4), (6, 5)),
            night=((9, 8),),
        ),
        _npc_definition(
            npc_id="npc.baker.toma",
            name="Toma",
            role="baker",
            home=(3, 3),
            workplace=(4, 4),
            role_summary="Starts early and keeps bread moving through the square.",
            traits=("cheerful", "busy"),
            facts=(
                "Toma's bakery opens before most villagers wake.",
                "Toma shares stale loaves with the guard at dusk.",
            ),
            dawn=((4, 4), (5, 4), (6, 5)),
            day=((4, 4), (6, 5), (4, 4)),
            dusk=((6, 5), (10, 7), (6, 5)),
            night=((3, 3),),
        ),
        _npc_definition(
            npc_id="npc.farmer.iris",
            name="Iris",
            role="farmer",
            home=(2, 8),
            workplace=(6, 9),
            role_summary="Keeps the southern field productive and watches the weather.",
            traits=("steady", "weatherwise"),
            facts=(
                "Iris tends the southern field.",
                "Iris worries about wasted daylight and spoiled grain.",
            ),
            dawn=((4, 8), (6, 9)),
            day=((6, 9), (5, 8), (6, 9)),
            dusk=((6, 5), (6, 7), (2, 8)),
            night=((2, 8),),
        ),
        _npc_definition(
            npc_id="npc.guard.ren",
            name="Ren",
            role="guard",
            home=(9, 3),
            workplace=(6, 0),
            role_summary="Patrols the gate and keeps an eye on late arrivals.",
            traits=("watchful", "reserved"),
            facts=(
                "Ren patrols the north gate and plaza road.",
                "Ren notices unusual movement before most others do.",
            ),
            dawn=((6, 2), (6, 0), (6, 1)),
            day=((6, 0), (6, 3), (6, 0), (6, 5)),
            dusk=((6, 5), (6, 0), (6, 3)),
            night=((6, 0),),
        ),
        _npc_definition(
            npc_id="npc.innkeeper.sella",
            name="Sella",
            role="innkeeper",
            home=(10, 7),
            workplace=(10, 7),
            role_summary="Runs the tavern and keeps an ear on the village mood.",
            traits=("warm", "observant"),
            facts=(
                "Sella keeps the Lantern Tavern orderly.",
                "Sella trades gossip for useful work hands.",
            ),
            dawn=((10, 7), (8, 6), (10, 7)),
            day=((10, 7), (6, 5), (10, 7)),
            dusk=((10, 7), (9, 6), (10, 7), (6, 5)),
            night=((10, 7),),
        ),
        _npc_definition(
            npc_id="npc.herbalist.oren",
            name="Oren",
            role="herbalist",
            home=(10, 8),
            workplace=(3, 8),
            role_summary="Collects herbs and brews simple remedies near the garden.",
            traits=("calm", "curious"),
            facts=(
                "Oren grows herbs by the garden path.",
                "Oren carries salves for smoke, scrapes, and sleepless nights.",
            ),
            dawn=((5, 8), (3, 8)),
            day=((3, 8), (6, 5), (3, 8)),
            dusk=((6, 5), (3, 8), (10, 8)),
            night=((10, 8),),
        ),
    )

    return VillageDefinition(
        seed=seed,
        width=width,
        height=height,
        tiles=tuple(tile for row in grid for tile in row),
        scene_titles=scene_titles,
        landmarks=landmarks,
        npcs=npcs,
    )


def _npc_definition(
    *,
    npc_id: str,
    name: str,
    role: str,
    home: tuple[int, int],
    workplace: tuple[int, int],
    role_summary: str,
    traits: tuple[str, ...],
    facts: tuple[str, ...],
    dawn: tuple[tuple[int, int], ...],
    day: tuple[tuple[int, int], ...],
    dusk: tuple[tuple[int, int], ...],
    night: tuple[tuple[int, int], ...],
) -> VillageNpcDefinition:
    return VillageNpcDefinition(
        npc_id=npc_id,
        name=name,
        role=role,
        home=home,
        workplace=workplace,
        role_summary=role_summary,
        traits=traits,
        facts=facts,
        routine={
            PHASE_DAWN: dawn,
            PHASE_DAY: day,
            PHASE_DUSK: dusk,
            PHASE_NIGHT: night,
        },
    )


@dataclass
class VillageSimulation:
    definition: VillageDefinition
    day_index: int = 1
    minute_of_day: int = 7 * 60
    tick_count: int = 0
    player_position: tuple[int, int] = (6, 5)
    npc_states: dict[str, VillageNpcState] = field(default_factory=_new_npc_state_dict)
    event_log: list[DemoEvent] = field(default_factory=_new_demo_event_list)
    _fired_event_keys: set[str] = field(default_factory=_new_str_set)

    @classmethod
    def create(cls, seed: int = 7) -> VillageSimulation:
        definition = generate_village(seed)
        npc_states = {
            npc.npc_id: VillageNpcState(definition=npc, position=npc.home)
            for npc in definition.npcs
        }
        simulation = cls(definition=definition, npc_states=npc_states)
        simulation._sync_npcs_to_current_targets()
        return simulation

    @property
    def phase(self) -> str:
        hour = self.minute_of_day // 60
        if 6 <= hour < 9:
            return PHASE_DAWN
        if 9 <= hour < 17:
            return PHASE_DAY
        if 17 <= hour < 21:
            return PHASE_DUSK
        return PHASE_NIGHT

    @property
    def timestamp(self) -> str:
        start = datetime(2026, 4, 1, tzinfo=timezone.utc)
        total_minutes = (self.day_index - 1) * 24 * 60 + self.minute_of_day
        return (start + timedelta(minutes=total_minutes)).isoformat().replace(
            "+00:00", "Z"
        )

    @property
    def clock_label(self) -> str:
        hour = self.minute_of_day // 60
        minute = self.minute_of_day % 60
        return f"Day {self.day_index} {hour:02d}:{minute:02d}"

    def current_scene_id(self) -> str:
        return self.scene_id_for_position(self.player_position)

    def scene_id_for_position(self, position: tuple[int, int]) -> str:
        x, y = position
        for scene_id, landmark in self.definition.landmarks.items():
            if abs(landmark[0] - x) + abs(landmark[1] - y) <= 1:
                return scene_id
        return "scene.road"

    def scene_title(self, scene_id: str) -> str:
        return self.definition.scene_titles.get(scene_id, "Village Road")

    def target_for_npc(self, npc_id: str) -> tuple[int, int]:
        state = self.npc_states[npc_id]
        waypoints = state.definition.routine[self.phase]
        index = self.tick_count % len(waypoints)
        return waypoints[index]

    def advance(self, steps: int = 1) -> list[DemoEvent]:
        generated: list[DemoEvent] = []
        for _ in range(max(steps, 0)):
            self.tick_count += 1
            self.minute_of_day += STEP_MINUTES
            if self.minute_of_day >= 24 * 60:
                self.minute_of_day -= 24 * 60
                self.day_index += 1
                self._fired_event_keys.clear()
            self._move_npcs_one_step()
            generated.extend(self._generate_background_events())
        return generated

    def move_player(self, direction: str) -> bool:
        deltas = {
            "up": (0, -1),
            "down": (0, 1),
            "left": (-1, 0),
            "right": (1, 0),
        }
        if direction not in deltas:
            return False
        dx, dy = deltas[direction]
        nx = self.player_position[0] + dx
        ny = self.player_position[1] + dy
        if not (0 <= nx < self.definition.width and 0 <= ny < self.definition.height):
            return False
        if self.definition.tile_at(nx, ny) == "water":
            return False
        self.player_position = (nx, ny)
        return True

    def npc_near_player(self) -> tuple[VillageNpcState, ...]:
        nearby: list[VillageNpcState] = []
        for state in self.npc_states.values():
            if self.distance(self.player_position, state.position) <= 1:
                nearby.append(state)
        nearby.sort(key=lambda item: item.definition.npc_id)
        return tuple(nearby)

    def inject_manual_event(
        self,
        summary: str,
        *,
        scene_id: str | None = None,
        keywords: tuple[str, ...] = (),
        observed_npc_ids: tuple[str, ...] = (),
        related_entity_ids: tuple[str, ...] = (),
        event_kind: str = "observation",
    ) -> DemoEvent:
        event = DemoEvent(
            event_id=f"manual-day{self.day_index}-tick{self.tick_count}-{len(self.event_log)+1}",
            timestamp=self.timestamp,
            scene_id=scene_id or self.current_scene_id(),
            summary=summary,
            event_kind=event_kind,
            related_entity_ids=related_entity_ids,
            observed_npc_ids=observed_npc_ids,
            keywords=keywords,
        )
        self.event_log.append(event)
        return event

    def serialize(self) -> dict[str, object]:
        nearby_ids = {npc.definition.npc_id for npc in self.npc_near_player()}
        npcs = [
            state.to_dict(self.phase, self.target_for_npc(state.definition.npc_id))
            | {"near_player": state.definition.npc_id in nearby_ids}
            for state in sorted(
                self.npc_states.values(), key=lambda item: item.definition.npc_id
            )
        ]
        return {
            "seed": self.definition.seed,
            "clock": self.clock_label,
            "timestamp": self.timestamp,
            "phase": self.phase,
            "day": self.day_index,
            "player": {
                "position": {
                    "x": self.player_position[0],
                    "y": self.player_position[1],
                },
                "scene_id": self.current_scene_id(),
                "scene_title": self.scene_title(self.current_scene_id()),
            },
            "map": {
                "width": self.definition.width,
                "height": self.definition.height,
                "tiles": self.definition.to_tile_rows(),
            },
            "npcs": npcs,
            "nearby_npc_ids": [npc.definition.npc_id for npc in self.npc_near_player()],
            "recent_events": [event.to_dict() for event in self.event_log[-6:]],
        }

    def _sync_npcs_to_current_targets(self) -> None:
        for npc_id, state in self.npc_states.items():
            state.position = self.target_for_npc(npc_id)

    def _move_npcs_one_step(self) -> None:
        for npc_id, state in self.npc_states.items():
            target = self.target_for_npc(npc_id)
            state.position = _step_toward(state.position, target)

    def _generate_background_events(self) -> list[DemoEvent]:
        event_specs = (
            (
                8,
                0,
                "market-bell",
                "The morning bell echoes across the plaza as stalls open.",
                "scene.plaza",
                ("bell", "market", "open"),
                ("npc.baker.toma", "npc.innkeeper.sella"),
            ),
            (
                18,
                0,
                "forge-smoke",
                "Smoke drifts from the forge while Mira rushes a late repair.",
                "scene.forge",
                ("smoke", "repair", "strain"),
                ("npc.blacksmith.mira",),
            ),
            (
                21,
                0,
                "gate-lanterns",
                "Ren lights the gate lanterns and the roads settle for the night.",
                "scene.gate",
                ("lantern", "safe", "stable"),
                ("npc.guard.ren",),
            ),
        )
        hour = self.minute_of_day // 60
        minute = self.minute_of_day % 60
        generated: list[DemoEvent] = []
        for event_hour, event_minute, key, summary, scene_id, keywords, observed in event_specs:
            unique_key = f"day-{self.day_index}:{key}"
            if hour != event_hour or minute != event_minute or unique_key in self._fired_event_keys:
                continue
            self._fired_event_keys.add(unique_key)
            event = DemoEvent(
                event_id=f"{key}-day{self.day_index}",
                timestamp=self.timestamp,
                scene_id=scene_id,
                summary=summary,
                event_kind="observation",
                related_entity_ids=(scene_id,),
                observed_npc_ids=observed,
                keywords=keywords,
            )
            self.event_log.append(event)
            generated.append(event)
        return generated

    @staticmethod
    def distance(a: tuple[int, int], b: tuple[int, int]) -> int:
        return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _step_toward(position: tuple[int, int], target: tuple[int, int]) -> tuple[int, int]:
    x, y = position
    tx, ty = target
    if x < tx:
        return (x + 1, y)
    if x > tx:
        return (x - 1, y)
    if y < ty:
        return (x, y + 1)
    if y > ty:
        return (x, y - 1)
    return position
