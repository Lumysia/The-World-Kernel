"""Service layer for The Bridge API with LLM and validation integration.

Implements TDD-1 (Bridge) specifications for latency targets (<1500ms P95).
Provides DialogueService with full cognitive architecture integration.
"""

from __future__ import annotations

from kernel_api.services_support import (
    ActionService,
    CheckpointService,
    HealthService,
    NPCService,
    StateService,
    StateProvider,
    get_action_service,
    get_checkpoint_service,
    get_health_service,
    get_state_service,
    get_task_manager,
)

__all__ = [
    "DialogueService",
    "get_dialogue_service",
    "ActionService",
    "CheckpointService",
    "HealthService",
    "StateService",
    "StateProvider",
    "get_action_service",
    "get_checkpoint_service",
    "get_health_service",
    "get_state_service",
    "get_task_manager",
]

import json
import logging
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from kernel_api.config import DialogueServiceConfig
from kernel_api.dialogue_prompts import (
    build_enhanced_dialogue_prompt,
    build_enhanced_system_prompt,
    build_npc_system_prompt,
    extract_emotion,
)
from kernel_api.schemas import DialogueRequest, DialogueResponse
from kernel_agents.schemas import MemoryType
from kernel_genesis.schemas import InferenceRequest

from kernel_agents.memory import MemoryManager

if TYPE_CHECKING:
    from kernel_agents.persona import PersonaLoader
    from kernel_agents.planner import GoalPlanner
    from kernel_agents.schemas import Goal, MemoryEntry, NPCProfile
    from kernel_eval.coherence import NarrativeCoherenceEvaluator
    from kernel_eval.schemas import NarrativeEvaluation
    from kernel_genesis.inference import LLMEngine
    from kernel_genesis.synthesizer import WorldSynthesizer
    from kernel_genesis.vectordb import VectorStore
    from kernel_pcg.affordance import AffordanceCalculator
    from kernel_pcg.terrain import TerrainGenerator

logger = logging.getLogger(__name__)


class DialogueService:
    """Enhanced service for NPC dialogue generation with full cognitive integration."""

    def __init__(
        self,
        llm_engine: LLMEngine | None = None,
        vector_store: VectorStore | None = None,
        persona_loader: PersonaLoader | None = None,
        memory_manager: MemoryManager | None = None,
        goal_planner: GoalPlanner | None = None,
        coherence_evaluator: NarrativeCoherenceEvaluator | None = None,
        world_synthesizer: WorldSynthesizer | None = None,
        terrain_generator: TerrainGenerator | None = None,
        affordance_calculator: AffordanceCalculator | None = None,
        npc_service: NPCService | None = None,
        config: DialogueServiceConfig | None = None,
    ) -> None:
        """Initialize dialogue service with optional cognitive components."""
        self._llm_engine = llm_engine
        self._vector_store = vector_store
        self._persona_loader = persona_loader
        self._memory_manager = memory_manager
        self._goal_planner = goal_planner
        self._coherence_evaluator = coherence_evaluator
        self._world_synthesizer = world_synthesizer
        self._terrain_generator = terrain_generator
        self._affordance_calculator = affordance_calculator
        self._npc_service = npc_service
        self._config = config or DialogueServiceConfig()

    async def generate(self, request: DialogueRequest) -> DialogueResponse:
        """Generate NPC dialogue response using 4-phase pipeline."""
        start_time = datetime.now(timezone.utc)

        if self._llm_engine is None:
            return self._fallback_response(request, start_time)

        context = await self._gather_context(request)

        dialogue_result = await self._generate_dialogue(request, context)

        if self._config.enable_quality_evaluation and dialogue_result:
            evaluation = await self._evaluate_quality(dialogue_result, context)
            if (
                evaluation
                and evaluation.overall_score < self._config.coherence_threshold
            ):
                logger.warning(
                    f"Dialogue quality below threshold: {evaluation.overall_score}"
                )

        await self._store_dialogue_memory(request, dialogue_result)

        latency_ms = (datetime.now(timezone.utc) - start_time).total_seconds() * 1000

        return DialogueResponse(
            npc_id=request.npc_id,
            response_text=dialogue_result["response_text"],
            emotion=dialogue_result["emotion"],
            latency_ms=latency_ms,
        )

    async def _gather_context(self, request: DialogueRequest) -> dict[str, Any]:
        """Gather all available context with graceful degradation."""
        context: dict[str, Any] = {
            "sources": [],
            "npc": None,
            "persona": None,
            "memories": [],
            "world_state": None,
            "goals": [],
            "terrain": None,
            "affordances": None,
            "vector_context": "",
        }

        npc_data = await self._load_npc_data(request.npc_id)
        if npc_data:
            context["npc"] = npc_data
            context["sources"].append("npc_service")

        persona = await self._load_persona(request.npc_id)
        if persona:
            context["persona"] = persona
            context["sources"].append("persona")

        memories = await self._retrieve_memories(request.npc_id, request.player_input)
        if memories:
            context["memories"] = memories
            context["sources"].append("memory")

        vector_context = await self._retrieve_vector_context(request)
        if vector_context:
            context["vector_context"] = vector_context
            context["sources"].append("vector_store")

        world_context = await self._get_world_context(request)
        if world_context:
            context["world_state"] = world_context
            context["sources"].append("world_state")

        if self._config.enable_goal_context:
            goals = await self._get_goals(request.npc_id)
            if goals:
                context["goals"] = goals
                context["sources"].append("goals")

        return context

    async def _load_npc_data(self, npc_id: str) -> dict[str, Any] | None:
        """Load NPC data from NPCService for API-created NPCs."""
        if self._npc_service is None:
            return None

        try:
            npc_uuid = UUID(npc_id)
            npc_response = await self._npc_service.get(npc_uuid)
            if npc_response:
                return {
                    "name": npc_response.name,
                    "description": npc_response.description,
                    "personality": npc_response.personality,
                    "dialogue_style": npc_response.dialogue_style,
                    "motivations": npc_response.motivations,
                    "role": npc_response.role,
                }
        except ValueError:
            pass
        except Exception as e:
            logger.warning(f"Failed to load NPC data for {npc_id}: {e}")

        return None

    async def _retrieve_vector_context(self, request: DialogueRequest) -> str:
        """Retrieve context from vector store for backward compatibility."""
        if self._vector_store is None:
            return ""

        try:
            context_results = self._vector_store.query(
                collection="dialogue_history",
                query_text=request.player_input,
                n_results=self._config.vector_query_results,
                filter={"npc_id": request.npc_id},
            )
            if context_results:
                context_docs = [
                    r.get("document", "") for r in context_results if r.get("document")
                ]
                return "\n".join(context_docs[: self._config.vector_query_results])
        except Exception as e:
            logger.warning(f"Failed to retrieve vector context: {e}")

        return ""

    async def _load_persona(self, npc_id: str) -> NPCProfile | None:
        """Load NPC persona profile if available."""
        if self._persona_loader is None:
            return None

        try:
            profile_path = Path(f"data/npcs/{npc_id}.json")
            if profile_path.exists():
                return self._persona_loader.load_profile(profile_path)
        except Exception as e:
            logger.warning(f"Failed to load persona for {npc_id}: {e}")

        return None

    async def _retrieve_memories(self, npc_id: str, query: str) -> list[MemoryEntry]:
        """Retrieve relevant memories for NPC if available."""
        if self._memory_manager is None:
            return []

        try:
            npc_uuid = UUID(npc_id) if len(npc_id) == 36 else UUID(int=hash(npc_id))
            return self._memory_manager.get_memories(
                npc_id=npc_uuid,
                query=query,
                limit=self._config.memory_retrieval_limit,
            )
        except Exception as e:
            logger.warning(f"Failed to retrieve memories for {npc_id}: {e}")
            return []

    async def _get_world_context(
        self, request: DialogueRequest
    ) -> dict[str, Any] | None:
        """Get world context from synthesizer or request."""
        if self._world_synthesizer is not None:
            try:
                world_state = self._world_synthesizer.generate_world(seed=0)
                return {
                    "factions": [
                        f.model_dump()
                        for f in world_state.factions[
                            : self._config.world_factions_limit
                        ]
                    ],
                    "locations": [
                        loc.model_dump()
                        for loc in world_state.locations[
                            : self._config.world_locations_limit
                        ]
                    ],
                }
            except Exception as e:
                logger.warning(f"Failed to get world state: {e}")

        return {
            "time_of_day": request.context.time_of_day,
            "weather": request.context.weather.value,
        }

    async def _get_goals(self, npc_id: str) -> list[Goal]:
        """Get active goals for NPC if available."""
        if self._goal_planner is None:
            return []

        try:
            npc_uuid = UUID(npc_id) if len(npc_id) == 36 else UUID(int=hash(npc_id))
            return self._goal_planner.generate_goals(
                npc_id=npc_uuid,
                context={},
                memory=[],
            )
        except Exception as e:
            logger.warning(f"Failed to get goals for {npc_id}: {e}")
            return []

    async def _generate_dialogue(
        self,
        request: DialogueRequest,
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Generate dialogue using LLM with assembled context."""
        if self._llm_engine is None:
            return {}

        context_text = self._assemble_context_text(context)

        prompt = build_enhanced_dialogue_prompt(
            npc_id=request.npc_id,
            player_input=request.player_input,
            context=context_text,
            world_context=request.context,
            persona=context.get("persona"),
            goals=context.get("goals", []),
        )

        dialogue_schema: dict[str, Any] = {
            "type": "json_schema",
            "json_schema": {
                "name": "dialogue_response",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {
                        "response_text": {
                            "type": "string",
                            "description": "The NPC's spoken dialogue, in character",
                        },
                        "emotion": {
                            "type": "string",
                            "enum": [
                                "neutral",
                                "friendly",
                                "angry",
                                "sad",
                                "fearful",
                                "happy",
                            ],
                            "description": "The emotional tone of the response",
                        },
                    },
                    "required": ["response_text", "emotion"],
                    "additionalProperties": False,
                },
            },
        }

        system_prompt = self._build_system_prompt(request.npc_id, context)

        inference_request = InferenceRequest(
            prompt=prompt,
            max_tokens=self._config.llm_max_tokens,
            temperature=self._config.llm_temperature,
            top_p=self._config.llm_top_p,
            top_k=self._config.llm_top_k,
            stop_sequences=None,
            npc_id=request.npc_id,
            stream=False,
            request_id=str(uuid4()),
            response_format=dialogue_schema,
            system_prompt=system_prompt,
        )

        response = self._llm_engine.generate(inference_request)
        generated_text = response.generated_text.strip()

        try:
            dialogue_data = json.loads(generated_text)
            return {
                "response_text": dialogue_data.get("response_text", generated_text),
                "emotion": dialogue_data.get(
                    "emotion", extract_emotion(generated_text)
                ),
            }
        except json.JSONDecodeError:
            return {
                "response_text": generated_text,
                "emotion": extract_emotion(generated_text),
            }

    def _assemble_context_text(self, context: dict[str, Any]) -> str:
        """Assemble context dictionary into prompt text."""
        parts: list[str] = []

        vector_context = context.get("vector_context", "")
        if vector_context:
            parts.append(f"Relevant context:\n{vector_context}")

        persona = context.get("persona")
        if persona:
            parts.append(f"[NPC: {persona.name}]")
            if persona.traits:
                traits_str = ", ".join(
                    t.get("name", str(t))
                    for t in persona.traits[: self._config.persona_traits_display_limit]
                )
                parts.append(f"Traits: {traits_str}")

        memories = context.get("memories", [])
        if memories:
            parts.append("Relevant memories:")
            for mem in memories[: self._config.context_display_limit]:
                parts.append(
                    f"  - {mem.content[: self._config.memory_content_preview_length]}"
                )

        goals = context.get("goals", [])
        if goals:
            goal = goals[0]
            parts.append(f"Current goal: {goal.description}")

        return "\n".join(parts)

    def _build_system_prompt(self, npc_id: str, context: dict[str, Any]) -> str:
        """Build system prompt prioritizing NPCService data over file-based persona."""
        npc_data = context.get("npc")
        if npc_data:
            return build_npc_system_prompt(
                name=npc_data.get("name", "Unknown"),
                description=npc_data.get("description", ""),
                personality=npc_data.get("personality", {}),
                dialogue_style=npc_data.get("dialogue_style", "neutral"),
                motivations=npc_data.get("motivations", []),
                role=npc_data.get("role", ""),
            )

        return build_enhanced_system_prompt(
            npc_id=npc_id,
            persona=context.get("persona"),
            persona_traits_display_limit=self._config.persona_traits_display_limit,
            persona_quirks_display_limit=self._config.persona_quirks_display_limit,
        )

    async def _evaluate_quality(
        self,
        dialogue_result: dict[str, Any],
        context: dict[str, Any],
    ) -> NarrativeEvaluation | None:
        """Evaluate dialogue quality if evaluator available."""
        if self._coherence_evaluator is None:
            return None

        try:
            evaluation_context: dict[str, Any] = {
                "npc_persona": context.get("persona"),
                "memories": context.get("memories", []),
                "world_state": context.get("world_state"),
            }
            return self._coherence_evaluator.evaluate_all(
                dialogue=dialogue_result["response_text"],
                context=evaluation_context,
            )
        except Exception as e:
            logger.warning(f"Quality evaluation failed: {e}")
            return None

    async def _store_dialogue_memory(
        self,
        request: DialogueRequest,
        dialogue_result: dict[str, Any],
    ) -> None:
        """Store dialogue exchange as memory if manager available."""
        if self._memory_manager is None:
            return

        try:
            npc_uuid = (
                UUID(request.npc_id)
                if len(request.npc_id) == 36
                else UUID(int=hash(request.npc_id))
            )

            self._memory_manager.add_memory(
                npc_id=npc_uuid,
                content=f"Player: {request.player_input}\nNPC: {dialogue_result['response_text']}",
                memory_type=MemoryType.DIALOGUE,
                importance=self._config.memory_importance_default,
            )
        except Exception as e:
            logger.warning(f"Failed to store dialogue memory: {e}")

    def _fallback_response(
        self,
        request: DialogueRequest,
        start_time: datetime,
    ) -> DialogueResponse:
        """Generate fallback response when LLM unavailable."""
        return DialogueResponse(
            npc_id=request.npc_id,
            response_text="[Fallback] LLM engine not available.",
            emotion="neutral",
            latency_ms=(datetime.now(timezone.utc) - start_time).total_seconds() * 1000,
        )


@lru_cache(maxsize=1)
def _get_memory_manager() -> MemoryManager:
    """Singleton MemoryManager instance."""
    from kernel_genesis import VectorStore

    return MemoryManager(vector_store=VectorStore())


@lru_cache(maxsize=1)
def _get_persona_loader() -> PersonaLoader:
    """Singleton PersonaLoader instance."""
    from kernel_agents.persona import PersonaLoader

    return PersonaLoader()


@lru_cache(maxsize=1)
def _get_goal_planner() -> GoalPlanner:
    """Singleton GoalPlanner instance."""
    from kernel_agents.planner import GoalPlanner
    from kernel_genesis import LLMEngine

    return GoalPlanner(llm_engine=LLMEngine())


@lru_cache(maxsize=1)
def _get_coherence_evaluator() -> NarrativeCoherenceEvaluator:
    """Singleton NarrativeCoherenceEvaluator instance."""
    from kernel_eval.coherence import NarrativeCoherenceEvaluator

    return NarrativeCoherenceEvaluator()


@lru_cache(maxsize=1)
def _get_world_synthesizer() -> WorldSynthesizer:
    """Singleton WorldSynthesizer instance."""
    from kernel_genesis.synthesizer import WorldSynthesizer

    return WorldSynthesizer()


def get_dialogue_service() -> DialogueService:
    """Dependency injection provider for DialogueService."""
    from kernel_genesis import LLMEngine, VectorStore

    from kernel_api.services_support import get_npc_service

    llm_engine = LLMEngine()
    vector_store = VectorStore()
    memory_manager = _get_memory_manager()
    persona_loader = _get_persona_loader()
    goal_planner = _get_goal_planner()
    coherence_evaluator = _get_coherence_evaluator()
    world_synthesizer = _get_world_synthesizer()
    npc_service = get_npc_service()

    return DialogueService(
        llm_engine=llm_engine,
        vector_store=vector_store,
        memory_manager=memory_manager,
        persona_loader=persona_loader,
        goal_planner=goal_planner,
        coherence_evaluator=coherence_evaluator,
        world_synthesizer=world_synthesizer,
        npc_service=npc_service,
    )
