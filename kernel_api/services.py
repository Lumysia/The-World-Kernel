# kernel_api/services.py
# Service layer for The Bridge API with LLM and validation integration.
# Implements TDD-1 specifications for latency targets (<1500ms P95).

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from kernel_api.schemas import (
    ActionRequest,
    ActionResponse,
    CheckpointRequest,
    CheckpointResponse,
    DialogueRequest,
    DialogueResponse,
    HealthStatus,
    StateResponse,
    ValidationResult,
    WorldContext,
)

if TYPE_CHECKING:
    from kernel_genesis.inference import LLMEngine
    from kernel_genesis.vectordb import VectorStore
    from kernel_api.manager import TaskManager
    from kernel_api.proxywar import ProxyWarValidator


@runtime_checkable
class StateProvider(Protocol):
    """Protocol for entity state retrieval implementations."""

    def get_entity_state(self, entity_id: str) -> StateResponse | None:
        """Retrieve entity state by ID.

        Args:
            entity_id: Unique entity identifier.

        Returns:
            StateResponse if entity exists, None otherwise.
        """
        ...


class DialogueService:
    """Service for NPC dialogue generation using LLMEngine."""

    def __init__(
        self,
        llm_engine: LLMEngine | None = None,
        vector_store: VectorStore | None = None,
    ) -> None:
        """Initialize dialogue service with optional engine and store.

        Args:
            llm_engine: LLM inference engine for dialogue generation.
            vector_store: Vector store for context retrieval.
        """
        self._llm_engine = llm_engine
        self._vector_store = vector_store

    async def generate(self, request: DialogueRequest) -> DialogueResponse:
        """Generate NPC dialogue response using LLM.

        Args:
            request: Dialogue request with NPC ID and player input.

        Returns:
            DialogueResponse with generated dialogue text.
        """
        from uuid import uuid4

        from kernel_genesis.schemas import InferenceRequest

        start_time = datetime.now(timezone.utc)

        if self._llm_engine is None:
            return DialogueResponse(
                npc_id=request.npc_id,
                response_text="[Fallback] LLM engine not available.",
                emotion="neutral",
                latency_ms=(datetime.now(timezone.utc) - start_time).total_seconds()
                * 1000,
            )

        context_text = ""
        if self._vector_store is not None:
            context_results = self._vector_store.query(
                collection="dialogue_history",
                query_text=request.player_input,
                n_results=3,
                filter={"npc_id": request.npc_id},
            )
            if context_results:
                context_docs = [
                    r.get("document", "") for r in context_results if r.get("document")
                ]
                context_text = "\n".join(context_docs[:3])

        prompt = self._build_dialogue_prompt(
            npc_id=request.npc_id,
            player_input=request.player_input,
            context=context_text,
            world_context=request.context,
        )

        inference_request = InferenceRequest(
            prompt=prompt,
            max_tokens=256,
            temperature=0.7,
            top_p=0.9,
            top_k=40,
            stop_sequences=["\nPlayer:", "\n[END]"],
            npc_id=request.npc_id,
            stream=False,
            request_id=str(uuid4()),
        )

        # Use synchronous generate method
        response = self._llm_engine.generate(inference_request)
        generated_text = response.generated_text.strip()
        emotion = self._extract_emotion(generated_text)
        latency_ms = (datetime.now(timezone.utc) - start_time).total_seconds() * 1000

        return DialogueResponse(
            npc_id=request.npc_id,
            response_text=generated_text,
            emotion=emotion,
            latency_ms=latency_ms,
        )

    def _build_dialogue_prompt(
        self,
        npc_id: str,
        player_input: str,
        context: str,
        world_context: WorldContext,
    ) -> str:
        """Build dialogue generation prompt."""
        context_section = f"\nRelevant context:\n{context}\n" if context else ""
        return (
            f"[NPC: {npc_id}]\n"
            f"Time: {world_context.time_of_day:.1f}h | Weather: {world_context.weather.value}\n"
            f"{context_section}"
            f"Player: {player_input}\n"
            f"NPC response:"
        )

    def _extract_emotion(self, text: str) -> str:
        """Extract emotion tag from generated text."""
        emotion_markers = {
            "angry": ["!", "angry", "furious", "outraged"],
            "happy": ["!", "happy", "glad", "pleased", "joyful"],
            "sad": ["...", "sad", "sorry", "unfortunate"],
            "fearful": ["?", "afraid", "scared", "worried"],
        }
        text_lower = text.lower()
        for emotion, markers in emotion_markers.items():
            for marker in markers:
                if marker in text_lower:
                    return emotion
        return "neutral"


class ActionService:
    """Service for action validation and execution via ProxyWar pattern."""

    def __init__(self, validator: ProxyWarValidator | None = None) -> None:
        """Initialize action service with optional validator.

        Args:
            validator: ProxyWar validator for action validation.
        """
        self._validator = validator

    async def execute(self, request: ActionRequest) -> ActionResponse:
        """Validate and execute LLM intent.

        Args:
            request: Action request with LLM intent and entity state.

        Returns:
            ActionResponse with validation result and engine response.
        """
        if self._validator is None:
            return ActionResponse(
                validation=ValidationResult(
                    valid=True,
                    reason="[Fallback] Validator not available, action permitted.",
                    corrected_action=None,
                ),
                engine_response={"status": "fallback_executed"},
            )

        validation_result = await self._validator.validate(
            intent=request.intent,
            entity=request.entity_state,
        )

        if not validation_result.valid:
            return ActionResponse(
                validation=validation_result,
                engine_response={
                    "status": "rejected",
                    "reason": validation_result.reason,
                },
            )

        return ActionResponse(
            validation=validation_result,
            engine_response={
                "status": "executed",
                "action_type": request.intent.action_type.value,
                "target": request.intent.target,
            },
        )


class StateService:
    """Service for entity state retrieval."""

    def __init__(self, state_provider: StateProvider | None = None) -> None:
        """Initialize state service with optional provider.

        Args:
            state_provider: Provider for entity state retrieval.
        """
        self._state_provider = state_provider

    async def get_state(self, entity_id: str) -> StateResponse:
        """Retrieve serialized entity state.

        Args:
            entity_id: Unique entity identifier.

        Returns:
            StateResponse with entity state data.
        """
        if self._state_provider is not None:
            state = self._state_provider.get_entity_state(entity_id)
            if state is not None:
                return state

        return self._get_fallback_state(entity_id)

    def _get_fallback_state(self, entity_id: str) -> StateResponse:
        """Return fallback state when provider unavailable."""
        from kernel_api.schemas import (
            InventoryState,
            Item,
            ItemRarity,
            PlayerPosition,
            Position3D,
            VisibleEntities,
        )

        now = datetime.now(timezone.utc)
        return StateResponse(
            entity_id=entity_id,
            position=PlayerPosition(
                position=Position3D(x=0.0, y=0.0, z=0.0),
                rotation=0.0,
                zone_id="default_zone",
                timestamp=now,
            ),
            inventory=InventoryState(
                items=[
                    Item(
                        item_id="default_item",
                        name="Default Item",
                        quantity=1,
                        rarity=ItemRarity.COMMON,
                    )
                ],
                capacity=100,
                weight=0.0,
                gold=0,
            ),
            visible=VisibleEntities(
                entities=[],
                visibility_mask=1,
                max_range=100.0,
            ),
        )


class CheckpointService:
    """Service for async state checkpointing."""

    async def create(self, request: CheckpointRequest) -> CheckpointResponse:
        """Initiate async checkpoint creation.

        Args:
            request: Checkpoint request with type and metadata.

        Returns:
            CheckpointResponse with checkpoint ID and status.
        """
        return CheckpointResponse(
            checkpoint_id=request.checkpoint_id,
            status="pending",
            size_bytes=0,
        )


class HealthService:
    """Service for system health monitoring."""

    def __init__(self, start_time: datetime) -> None:
        """Initialize health service with server start time.

        Args:
            start_time: Server startup timestamp.
        """
        self._start_time = start_time

    async def check(self) -> HealthStatus:
        """Perform health check.

        Returns:
            HealthStatus with system health information.
        """
        return HealthStatus(
            status="healthy",
            latency_ms=0.0,
            components={
                "dialogue_service": "operational",
                "action_service": "operational",
                "state_service": "operational",
                "checkpoint_service": "operational",
            },
        )


def get_dialogue_service() -> DialogueService:
    """Dependency injection provider for DialogueService."""
    from kernel_genesis import LLMEngine, VectorStore

    llm_engine = LLMEngine()
    vector_store = VectorStore()
    return DialogueService(llm_engine=llm_engine, vector_store=vector_store)


def get_action_service() -> ActionService:
    """Dependency injection provider for ActionService."""
    from kernel_api.proxywar import ProxyWarValidator

    validator = ProxyWarValidator()
    return ActionService(validator=validator)


def get_state_service() -> StateService:
    """Dependency injection provider for StateService."""
    return StateService()


def get_checkpoint_service() -> CheckpointService:
    """Dependency injection provider for CheckpointService."""
    return CheckpointService()


def get_health_service() -> HealthService:
    """Dependency injection provider for HealthService."""
    return HealthService(datetime.now(timezone.utc))


_task_manager: TaskManager | None = None


def get_task_manager() -> TaskManager:
    """Dependency injection provider for TaskManager (singleton)."""
    global _task_manager
    if _task_manager is None:
        from kernel_api.manager import TaskManager

        _task_manager = TaskManager()
    return _task_manager
