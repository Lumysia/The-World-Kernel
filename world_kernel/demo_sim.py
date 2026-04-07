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


def _new_inventory_dict() -> dict[str, list[str]]:
    return {}


def _new_item_state_dict() -> dict[str, DemoItemState]:
    return {}


def _new_condition_state_dict() -> dict[str, DemoNpcConditionState]:
    return {}


def _new_status_state_dict() -> dict[str, DemoNpcStatusState]:
    return {}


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
    held_item_ids: tuple[str, ...]
    liked_item_tags: tuple[str, ...]
    disliked_item_tags: tuple[str, ...]
    wanted_item_tags: tuple[str, ...]
    preference_summary: str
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


@dataclass
class DemoNpcConditionState:
    summary: str
    needs_item_tags: tuple[str, ...] = ()
    resolved: bool = False

    def to_dict(self) -> dict[str, object]:
        return {
            "summary": self.summary,
            "needs_item_tags": list(self.needs_item_tags),
            "resolved": self.resolved,
        }


@dataclass
class DemoNpcStatusState:
    code: str = "default"
    summary: str = "No unusual status."
    is_default: bool = True
    source_event_kind: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "code": self.code,
            "summary": self.summary,
            "is_default": self.is_default,
            "source_event_kind": self.source_event_kind,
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
            [self.tile_at(x, y) for x in range(self.width)] for y in range(self.height)
        ]


@dataclass(frozen=True)
class DemoItemDefinition:
    item_id: str
    display_name: str
    description: str
    inspect_text: str
    tags: tuple[str, ...]
    use_targets: tuple[str, ...] = ()
    use_summary: str = ""
    consumed_on_use: bool = False


@dataclass
class DemoItemState:
    definition: DemoItemDefinition
    holder_id: str | None = None
    position: tuple[int, int] | None = None

    def to_dict(self) -> dict[str, object]:
        location_summary = "stored out of sight"
        if self.holder_id == "player":
            location_summary = "carried by the player"
        elif self.holder_id:
            location_summary = f"carried by {self.holder_id}"
        elif self.position is not None:
            location_summary = f"lying at tile {self.position}"
        return {
            "item_id": self.definition.item_id,
            "display_name": self.definition.display_name,
            "description": self.definition.description,
            "inspect_text": self.definition.inspect_text,
            "tags": list(self.definition.tags),
            "holder_id": self.holder_id,
            "position": None
            if self.position is None
            else {"x": self.position[0], "y": self.position[1]},
            "location_summary": location_summary,
        }


@dataclass(frozen=True)
class DemoActionResult:
    ok: bool
    narration: str
    addressed_npc_id: str | None = None
    player_line: str | None = None
    event: DemoEvent | None = None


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
            held_item_ids=("item.hammer.loaner",),
            liked_item_tags=("tool", "metal", "repair"),
            disliked_item_tags=("spoiled",),
            wanted_item_tags=("metal", "repair", "remedy"),
            preference_summary="Mira appreciates tools, ore, and practical repair supplies.",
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
            held_item_ids=(),
            liked_item_tags=("food", "grain"),
            disliked_item_tags=("tool",),
            wanted_item_tags=("grain",),
            preference_summary="Toma responds best to food or grain and ignores heavy gear.",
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
            held_item_ids=(),
            liked_item_tags=("food", "seed", "herb"),
            disliked_item_tags=("spoiled",),
            wanted_item_tags=("seed", "herb"),
            preference_summary="Iris likes practical food, seed, and herb bundles for fieldwork.",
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
            held_item_ids=(),
            liked_item_tags=("report", "signal"),
            disliked_item_tags=("weapon",),
            wanted_item_tags=("report", "signal"),
            preference_summary="Ren values useful reports and dislikes reckless handling of weapons.",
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
            held_item_ids=(),
            liked_item_tags=("food", "gossip"),
            disliked_item_tags=("spoiled",),
            wanted_item_tags=("food", "gossip"),
            preference_summary="Sella values useful supplies and small offerings that help the tavern.",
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
            held_item_ids=("item.herb.bundle",),
            liked_item_tags=("herb", "remedy"),
            disliked_item_tags=("spoiled",),
            wanted_item_tags=("herb", "remedy"),
            preference_summary="Oren is interested in herbs, remedies, and careful observations.",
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
    held_item_ids: tuple[str, ...],
    liked_item_tags: tuple[str, ...],
    disliked_item_tags: tuple[str, ...],
    wanted_item_tags: tuple[str, ...],
    preference_summary: str,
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
        held_item_ids=held_item_ids,
        liked_item_tags=liked_item_tags,
        disliked_item_tags=disliked_item_tags,
        wanted_item_tags=wanted_item_tags,
        preference_summary=preference_summary,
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
    item_states: dict[str, DemoItemState] = field(default_factory=_new_item_state_dict)
    inventory_by_holder: dict[str, list[str]] = field(
        default_factory=_new_inventory_dict
    )
    npc_conditions: dict[str, DemoNpcConditionState] = field(
        default_factory=_new_condition_state_dict
    )
    npc_statuses: dict[str, DemoNpcStatusState] = field(
        default_factory=_new_status_state_dict
    )
    _fired_event_keys: set[str] = field(default_factory=_new_str_set)

    @classmethod
    def create(cls, seed: int = 7) -> VillageSimulation:
        definition = generate_village(seed)
        npc_states = {
            npc.npc_id: VillageNpcState(definition=npc, position=npc.home)
            for npc in definition.npcs
        }
        item_states = _create_demo_items()
        inventory_by_holder = {
            "player": [
                "item.bread.ration",
                "item.salve.small",
                "item.ore.sample",
            ],
            "npc.blacksmith.mira": ["item.hammer.loaner"],
            "npc.herbalist.oren": ["item.herb.bundle"],
        }
        for holder_id, item_ids in inventory_by_holder.items():
            for item_id in item_ids:
                item_states[item_id].holder_id = holder_id
                item_states[item_id].position = None
        item_states["item.apple.fallen"].position = (6, 5)
        item_states["item.apple.fallen"].holder_id = None
        item_states["item.bucket.water"].position = (8, 4)
        item_states["item.bucket.water"].holder_id = None
        simulation = cls(
            definition=definition,
            npc_states=npc_states,
            item_states=item_states,
            inventory_by_holder=inventory_by_holder,
            npc_conditions={
                "npc.blacksmith.mira": DemoNpcConditionState(
                    summary="Mira's eyes are irritated by forge smoke after a rushed repair.",
                    needs_item_tags=("remedy", "herb"),
                ),
                "npc.guard.ren": DemoNpcConditionState(
                    summary="Ren is waiting on a useful report from the road before dusk.",
                    needs_item_tags=("report", "signal"),
                ),
            },
            npc_statuses={npc_id: DemoNpcStatusState() for npc_id in npc_states},
        )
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
        return (
            (start + timedelta(minutes=total_minutes))
            .isoformat()
            .replace("+00:00", "Z")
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

    def nearby_world_items(self) -> tuple[DemoItemState, ...]:
        items = [
            item
            for item in self.item_states.values()
            if item.position is not None
            and self.distance(self.player_position, item.position) <= 1
        ]
        items.sort(key=lambda item: item.definition.item_id)
        return tuple(items)

    def describe_item(self, item_id: str) -> dict[str, object] | None:
        item = self.item_states.get(item_id)
        if item is None:
            return None
        return item.to_dict()

    def describe_holder_inventory(self, holder_id: str) -> list[dict[str, object]]:
        return [
            self.item_states[item_id].to_dict()
            for item_id in self.inventory_by_holder.get(holder_id, [])
        ]

    def describe_npc_condition(self, npc_id: str) -> dict[str, object] | None:
        condition = self.npc_conditions.get(npc_id)
        if condition is None:
            return None
        return condition.to_dict()

    def describe_npc_status(self, npc_id: str) -> dict[str, object]:
        return self.npc_statuses.get(npc_id, DemoNpcStatusState()).to_dict()

    def npc_item_focus_text(self, npc_id: str) -> str:
        npc_state = self.npc_states[npc_id]
        held_items = self.describe_holder_inventory(npc_id)
        held_names = [str(item["display_name"]) for item in held_items]
        held_detail = (
            f"Holding {', '.join(held_names)}. "
            if held_names
            else "Holding nothing notable. "
        )
        wanted_detail = (
            "Currently interested in items tagged "
            + ", ".join(npc_state.definition.wanted_item_tags)
            + "."
            if npc_state.definition.wanted_item_tags
            else "No specific wanted items right now."
        )
        condition = self.npc_conditions.get(npc_id)
        if condition is not None and not condition.resolved:
            return f"{held_detail}{wanted_detail} Need: {condition.summary}"
        return held_detail + wanted_detail

    def npc_status_text(self, npc_id: str) -> str:
        status = self.describe_npc_status(npc_id)
        if bool(status["is_default"]):
            return "Status: normal."
        return f"Status: {status['code']}. {status['summary']}"

    def all_visible_items(self) -> list[dict[str, object]]:
        items: list[dict[str, object]] = []
        for item in sorted(
            self.item_states.values(), key=lambda value: value.definition.item_id
        ):
            if item.holder_id == "player" or item.position is not None:
                items.append(item.to_dict())
        return items

    def perform_action(
        self,
        *,
        action_type: str,
        target_entity_id: str,
        utterance: str,
        item_entity_id: str = "",
    ) -> DemoActionResult:
        if action_type in {"dialogue", "ask_question"}:
            npc_id = target_entity_id
            if npc_id not in {npc.definition.npc_id for npc in self.npc_near_player()}:
                raise ValueError("npc is not close enough to interact")
            return DemoActionResult(
                ok=True,
                narration="You address the villager.",
                addressed_npc_id=npc_id,
                player_line=utterance,
            )
        if action_type == "offer_item":
            return self._perform_give(
                target_entity_id=target_entity_id, item_entity_id=item_entity_id
            )
        if action_type == "inspect":
            return self._perform_inspect(target_entity_id=target_entity_id)
        if action_type == "use":
            return self._perform_use(
                target_entity_id=target_entity_id, item_entity_id=item_entity_id
            )
        if action_type == "attack":
            return self._perform_attack(target_entity_id=target_entity_id)
        raise ValueError("unsupported demo action")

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
            event_id=f"manual-day{self.day_index}-tick{self.tick_count}-{len(self.event_log) + 1}",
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
        nearby_item_ids = {
            item.definition.item_id for item in self.nearby_world_items()
        }
        npcs = [
            state.to_dict(self.phase, self.target_for_npc(state.definition.npc_id))
            | {
                "near_player": state.definition.npc_id in nearby_ids,
                "held_items": self.describe_holder_inventory(state.definition.npc_id),
                "wanted_item_tags": list(state.definition.wanted_item_tags),
                "preference_tags": list(state.definition.liked_item_tags),
                "item_focus": self.npc_item_focus_text(state.definition.npc_id),
                "condition": self.describe_npc_condition(state.definition.npc_id),
                "status": self.describe_npc_status(state.definition.npc_id),
            }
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
            "player_inventory": [
                self.item_states[item_id].to_dict()
                for item_id in self.inventory_by_holder.get("player", [])
            ],
            "map": {
                "width": self.definition.width,
                "height": self.definition.height,
                "tiles": self.definition.to_tile_rows(),
            },
            "npcs": npcs,
            "nearby_npc_ids": [npc.definition.npc_id for npc in self.npc_near_player()],
            "world_items": [
                item.to_dict()
                | {"near_player": item.definition.item_id in nearby_item_ids}
                for item in sorted(
                    self.item_states.values(),
                    key=lambda value: value.definition.item_id,
                )
                if item.position is not None
            ],
            "nearby_item_ids": [
                item.definition.item_id for item in self.nearby_world_items()
            ],
            "recent_events": [event.to_dict() for event in self.event_log[-6:]],
        }

    def _perform_give(
        self, *, target_entity_id: str, item_entity_id: str
    ) -> DemoActionResult:
        npc_state = self.npc_states.get(target_entity_id)
        if npc_state is None or target_entity_id not in {
            npc.definition.npc_id for npc in self.npc_near_player()
        }:
            raise ValueError("npc is not close enough to interact")
        if item_entity_id not in self.inventory_by_holder.get("player", []):
            raise ValueError("player does not have that item")
        item = self.item_states[item_entity_id]
        liked = bool(
            set(item.definition.tags) & set(npc_state.definition.liked_item_tags)
        )
        disliked = bool(
            set(item.definition.tags) & set(npc_state.definition.disliked_item_tags)
        )
        wanted = bool(
            set(item.definition.tags) & set(npc_state.definition.wanted_item_tags)
        )
        if disliked and not liked:
            return DemoActionResult(
                ok=False,
                narration=f"{npc_state.definition.name} refuses the {item.definition.display_name}.",
                addressed_npc_id=target_entity_id,
                player_line=f"I offer you the {item.definition.display_name}.",
            )
        self.inventory_by_holder["player"].remove(item_entity_id)
        self.inventory_by_holder.setdefault(target_entity_id, []).append(item_entity_id)
        item.holder_id = target_entity_id
        item.position = None
        summary = self._build_give_summary(
            npc_id=target_entity_id,
            item_entity_id=item_entity_id,
            liked=liked,
            wanted=wanted,
        )
        event = self.inject_manual_event(
            summary,
            keywords=("gift", *item.definition.tags[:2]),
            observed_npc_ids=(target_entity_id,),
            related_entity_ids=(target_entity_id, item_entity_id),
            event_kind="observation",
        )
        return DemoActionResult(
            ok=True,
            narration=summary,
            addressed_npc_id=target_entity_id,
            player_line=f"I brought you {item.definition.display_name}.",
            event=event,
        )

    def _perform_inspect(self, *, target_entity_id: str) -> DemoActionResult:
        if target_entity_id == "player":
            inventory_names = [
                self.item_states[item_id].definition.display_name
                for item_id in self.inventory_by_holder.get("player", [])
            ]
            narration = (
                "You check your pack: " + ", ".join(inventory_names) + "."
                if inventory_names
                else "You check your pack, but it is empty."
            )
            return DemoActionResult(ok=True, narration=narration)
        if target_entity_id in self.npc_states:
            npc_state = self.npc_states[target_entity_id]
            if target_entity_id not in {
                npc.definition.npc_id for npc in self.npc_near_player()
            }:
                raise ValueError("npc is not close enough to inspect")
            held_names = [
                str(item["display_name"])
                for item in self.describe_holder_inventory(target_entity_id)
            ]
            held_detail = (
                f" Holding: {', '.join(held_names)}."
                if held_names
                else " Holding nothing obvious."
            )
            wanted_detail = (
                " Watching for items tagged: "
                + ", ".join(npc_state.definition.wanted_item_tags)
                + "."
                if npc_state.definition.wanted_item_tags
                else ""
            )
            condition = self.describe_npc_condition(target_entity_id)
            condition_detail = (
                f" Current need: {condition['summary']}"
                if condition is not None and not bool(condition["resolved"])
                else ""
            )
            status = self.describe_npc_status(target_entity_id)
            status_detail = (
                f" Current status: {status['code']} — {status['summary']}"
                if not bool(status["is_default"])
                else ""
            )
            narration = (
                f"You inspect {npc_state.definition.name}: {npc_state.definition.role_summary} "
                f"{npc_state.definition.preference_summary}{held_detail}{wanted_detail}{condition_detail}{status_detail}"
            )
            return DemoActionResult(
                ok=True, narration=narration, addressed_npc_id=target_entity_id
            )
        if target_entity_id == self.current_scene_id():
            nearby_items = [
                item.definition.display_name for item in self.nearby_world_items()
            ]
            detail = (
                f" Nearby items: {', '.join(nearby_items)}."
                if nearby_items
                else " No loose items stand out nearby."
            )
            return DemoActionResult(
                ok=True,
                narration=f"You inspect {self.scene_title(target_entity_id)}.{detail}",
            )
        item = self.item_states.get(target_entity_id)
        if item is None:
            raise ValueError("nothing to inspect")
        if item.holder_id != "player" and (
            item.position is None
            or self.distance(self.player_position, item.position) > 1
        ):
            raise ValueError("item is not available to inspect")
        return DemoActionResult(ok=True, narration=item.definition.inspect_text)

    def _perform_use(
        self, *, target_entity_id: str, item_entity_id: str
    ) -> DemoActionResult:
        if item_entity_id not in self.inventory_by_holder.get("player", []):
            raise ValueError("player does not have that item")
        item = self.item_states[item_entity_id]
        if target_entity_id not in item.definition.use_targets:
            raise ValueError("that item cannot be used on the chosen target")
        if target_entity_id in self.npc_states and target_entity_id not in {
            npc.definition.npc_id for npc in self.npc_near_player()
        }:
            raise ValueError("npc is not close enough to interact")
        if item.definition.consumed_on_use:
            self.inventory_by_holder["player"].remove(item_entity_id)
            item.holder_id = None
            item.position = None
        target_label = (
            self.npc_states[target_entity_id].definition.name
            if target_entity_id in self.npc_states
            else "yourself"
        )
        summary = self._build_use_summary(
            target_entity_id=target_entity_id,
            item_entity_id=item_entity_id,
            target_label=target_label,
        )
        event = self.inject_manual_event(
            summary,
            keywords=("use", *item.definition.tags[:2]),
            observed_npc_ids=(target_entity_id,)
            if target_entity_id in self.npc_states
            else (),
            related_entity_ids=(target_entity_id, item_entity_id),
            event_kind="observation",
        )
        return DemoActionResult(
            ok=True,
            narration=summary,
            addressed_npc_id=target_entity_id
            if target_entity_id in self.npc_states
            else None,
            player_line=f"I use {item.definition.display_name} on {target_label}.",
            event=event,
        )

    def _perform_attack(self, *, target_entity_id: str) -> DemoActionResult:
        npc_state = self.npc_states.get(target_entity_id)
        if npc_state is None or target_entity_id not in {
            npc.definition.npc_id for npc in self.npc_near_player()
        }:
            raise ValueError("npc is not close enough to interact")
        self.npc_statuses[target_entity_id] = DemoNpcStatusState(
            code="shaken",
            summary=(
                f"{npc_state.definition.name} is visibly shaken after the attack and keeps a wary distance."
            ),
            is_default=False,
            source_event_kind="attack",
        )
        summary = f"The player lashes out at {npc_state.definition.name}; {npc_state.definition.name} is left shaken and the village recoils as the situation immediately escalates."
        event = self.inject_manual_event(
            summary,
            keywords=("attack", "shaken", "warning", "conflict"),
            observed_npc_ids=(target_entity_id,),
            related_entity_ids=(target_entity_id, self.current_scene_id()),
            event_kind="observation",
        )
        return DemoActionResult(
            ok=True,
            narration=summary,
            addressed_npc_id=target_entity_id,
            player_line=f"I move to strike {npc_state.definition.name}.",
            event=event,
        )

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
        for (
            event_hour,
            event_minute,
            key,
            summary,
            scene_id,
            keywords,
            observed,
        ) in event_specs:
            unique_key = f"day-{self.day_index}:{key}"
            if (
                hour != event_hour
                or minute != event_minute
                or unique_key in self._fired_event_keys
            ):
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

    def _build_give_summary(
        self,
        *,
        npc_id: str,
        item_entity_id: str,
        liked: bool,
        wanted: bool,
    ) -> str:
        npc_name = self.npc_states[npc_id].definition.name
        item = self.item_states[item_entity_id].definition
        if npc_id == "npc.blacksmith.mira" and item_entity_id == "item.ore.sample":
            return (
                "Mira weighs the Ore Sample in her palm, nods once, and sets it beside the forge "
                "for the village repair queue."
            )
        if wanted:
            return f"{npc_name} accepts the {item.display_name} at once because it fits an immediate need."
        if liked:
            return f"The player gives {item.display_name} to {npc_name}, and the offer is accepted warmly."
        return f"The player gives {item.display_name} to {npc_name}, who accepts it politely."

    def _build_use_summary(
        self,
        *,
        target_entity_id: str,
        item_entity_id: str,
        target_label: str,
    ) -> str:
        item = self.item_states[item_entity_id]
        if (
            target_entity_id == "npc.blacksmith.mira"
            and item_entity_id == "item.salve.small"
        ):
            condition = self.npc_conditions.get(target_entity_id)
            if condition is not None:
                condition.resolved = True
                condition.summary = "Mira's breathing is steady again after the salve clears the smoke sting."
            return "The player applies the Smoke Salve to Mira. Her cough eases, and she returns to the forge with steadier focus."
        return item.definition.use_summary.format(target=target_label)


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


def _create_demo_items() -> dict[str, DemoItemState]:
    definitions = (
        DemoItemDefinition(
            item_id="item.bread.ration",
            display_name="Bread Ration",
            description="A wrapped loaf from the bakery.",
            inspect_text="The bread is fresh enough to trade or eat later.",
            tags=("grain", "food"),
            use_targets=("player",),
            use_summary="The player eats the Bread Ration and feels steady enough to keep moving.",
            consumed_on_use=True,
        ),
        DemoItemDefinition(
            item_id="item.salve.small",
            display_name="Smoke Salve",
            description="A small herbal tin for smoke-stung skin and lungs.",
            inspect_text="The salve smells of mint and resin, meant for minor smoke irritation.",
            tags=("remedy", "herb"),
            use_targets=("npc.blacksmith.mira", "player"),
            use_summary="The player applies the smoke salve to {target}, easing a minor irritation.",
            consumed_on_use=True,
        ),
        DemoItemDefinition(
            item_id="item.ore.sample",
            display_name="Ore Sample",
            description="A small but clean chunk of workable iron ore.",
            inspect_text="The ore is compact and useful to a smith, though not worth much by itself.",
            tags=("metal", "repair"),
        ),
        DemoItemDefinition(
            item_id="item.apple.fallen",
            display_name="Fallen Apple",
            description="A decent apple dropped near the plaza road.",
            inspect_text="It is slightly bruised but still edible and easy to carry.",
            tags=("food",),
        ),
        DemoItemDefinition(
            item_id="item.bucket.water",
            display_name="Water Bucket",
            description="A plain bucket left close to the forge for heat and sparks.",
            inspect_text="The bucket is half full, clearly placed for quick, practical use.",
            tags=("tool", "repair"),
        ),
        DemoItemDefinition(
            item_id="item.hammer.loaner",
            display_name="Loaner Hammer",
            description="A well-balanced forge hammer with Mira's mark on the grip.",
            inspect_text="The hammer is worn smooth from steady work and frequent repair jobs.",
            tags=("tool", "metal"),
        ),
        DemoItemDefinition(
            item_id="item.herb.bundle",
            display_name="Herb Bundle",
            description="A tied bundle of drying herbs from the garden path.",
            inspect_text="The herbs are labeled for salves and teas rather than cooking.",
            tags=("herb", "remedy"),
        ),
    )
    return {
        definition.item_id: DemoItemState(definition=definition)
        for definition in definitions
    }
