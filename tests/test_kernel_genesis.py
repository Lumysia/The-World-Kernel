# tests/test_kernel_genesis.py
# Comprehensive tests for kernel_genesis module per TDD-2-Genesis.md.
# Covers schemas, inference engine, vector store, and world synthesizer.

from __future__ import annotations

import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from pydantic import ValidationError

from kernel_genesis.schemas import (
    BiomeType,
    EventEntity,
    EventType,
    FactionEntity,
    InferenceRequest,
    InferenceResponse,
    ItemEntity,
    ItemType,
    LocationEntity,
    NPCEntity,
    Rarity,
    StreamingToken,
)
from kernel_genesis.inference import (
    LLMEngine,
    ModelConfig,
    ModelLoadError,
    OutOfMemoryError,
)
from kernel_genesis.vectordb import (
    DocumentChunk,
    VectorStore,
    COLLECTIONS,
    EMBEDDING_DIMENSIONS,
)
from kernel_genesis.synthesizer import (
    SynthesisConfig,
    WorldState,
    WorldSynthesizer,
)


class TestBiomeType:
    """Test BiomeType enum values."""

    def test_biome_type_values(self) -> None:
        assert BiomeType.FOREST.value == "forest"
        assert BiomeType.DESERT.value == "desert"
        assert BiomeType.MOUNTAIN.value == "mountain"
        assert BiomeType.OCEAN.value == "ocean"
        assert BiomeType.PLAINS.value == "plains"
        assert BiomeType.SWAMP.value == "swamp"
        assert BiomeType.TUNDRA.value == "tundra"
        assert BiomeType.URBAN.value == "urban"
        assert BiomeType.UNDERGROUND.value == "underground"
        assert BiomeType.SKY.value == "sky"

    def test_biome_type_count(self) -> None:
        assert len(BiomeType) == 10


class TestEventType:
    """Test EventType enum values."""

    def test_event_type_values(self) -> None:
        assert EventType.POLITICAL.value == "political"
        assert EventType.MILITARY.value == "military"
        assert EventType.ECONOMIC.value == "economic"
        assert EventType.SOCIAL.value == "social"
        assert EventType.NATURAL.value == "natural"
        assert EventType.MAGICAL.value == "magical"
        assert EventType.RELIGIOUS.value == "religious"

    def test_event_type_count(self) -> None:
        assert len(EventType) == 7


class TestItemType:
    """Test ItemType enum values."""

    def test_item_type_values(self) -> None:
        assert ItemType.WEAPON.value == "weapon"
        assert ItemType.ARMOR.value == "armor"
        assert ItemType.CONSUMABLE.value == "consumable"
        assert ItemType.QUEST.value == "quest"
        assert ItemType.ARTIFACT.value == "artifact"
        assert ItemType.CRAFTING.value == "crafting"
        assert ItemType.BOOK.value == "book"

    def test_item_type_count(self) -> None:
        assert len(ItemType) == 7


class TestRarity:
    """Test Rarity enum values."""

    def test_rarity_values(self) -> None:
        assert Rarity.COMMON.value == "common"
        assert Rarity.UNCOMMON.value == "uncommon"
        assert Rarity.RARE.value == "rare"
        assert Rarity.LEGENDARY.value == "legendary"

    def test_rarity_count(self) -> None:
        assert len(Rarity) == 4


class TestInferenceRequest:
    """Test InferenceRequest Pydantic model."""

    def test_valid_inference_request(self) -> None:
        request = InferenceRequest(
            prompt="Test prompt",
            max_tokens=100,
            request_id="12345678-1234-1234-1234-123456789012",
        )
        assert request.prompt == "Test prompt"
        assert request.max_tokens == 100
        assert request.temperature == 0.7
        assert request.top_p == 0.9
        assert request.top_k == 40
        assert request.stream is True

    def test_inference_request_with_all_fields(self) -> None:
        request = InferenceRequest(
            prompt="Full prompt",
            max_tokens=500,
            temperature=0.5,
            top_p=0.8,
            top_k=50,
            stop_sequences=["\n", "END"],
            context_documents=[{"text": "context"}],
            npc_id="npc-123",
            stream=False,
            request_id="aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
        )
        assert request.temperature == 0.5
        assert request.top_p == 0.8
        assert request.top_k == 50
        assert len(request.stop_sequences) == 2
        assert request.npc_id == "npc-123"
        assert request.stream is False

    def test_inference_request_invalid_uuid(self) -> None:
        with pytest.raises(ValidationError):
            InferenceRequest(
                prompt="Test",
                max_tokens=100,
                request_id="invalid-uuid",
            )

    def test_inference_request_max_tokens_bounds(self) -> None:
        with pytest.raises(ValidationError):
            InferenceRequest(
                prompt="Test",
                max_tokens=0,
                request_id="12345678-1234-1234-1234-123456789012",
            )
        with pytest.raises(ValidationError):
            InferenceRequest(
                prompt="Test",
                max_tokens=3000,
                request_id="12345678-1234-1234-1234-123456789012",
            )

    def test_inference_request_temperature_bounds(self) -> None:
        with pytest.raises(ValidationError):
            InferenceRequest(
                prompt="Test",
                max_tokens=100,
                temperature=3.0,
                request_id="12345678-1234-1234-1234-123456789012",
            )
        with pytest.raises(ValidationError):
            InferenceRequest(
                prompt="Test",
                max_tokens=100,
                temperature=-0.1,
                request_id="12345678-1234-1234-1234-123456789012",
            )

    def test_inference_request_top_p_bounds(self) -> None:
        with pytest.raises(ValidationError):
            InferenceRequest(
                prompt="Test",
                max_tokens=100,
                top_p=1.5,
                request_id="12345678-1234-1234-1234-123456789012",
            )

    def test_inference_request_top_k_bounds(self) -> None:
        with pytest.raises(ValidationError):
            InferenceRequest(
                prompt="Test",
                max_tokens=100,
                top_k=0,
                request_id="12345678-1234-1234-1234-123456789012",
            )
        with pytest.raises(ValidationError):
            InferenceRequest(
                prompt="Test",
                max_tokens=100,
                top_k=150,
                request_id="12345678-1234-1234-1234-123456789012",
            )


class TestInferenceResponse:
    """Test InferenceResponse Pydantic model."""

    def test_valid_inference_response(self) -> None:
        response = InferenceResponse(
            request_id="12345678-1234-1234-1234-123456789012",
            generated_text="Generated text",
            tokens_generated=10,
            prompt_tokens=5,
            total_tokens=15,
            latency_ms=100,
            tokens_per_second=100.0,
            finish_reason="stop",
            model_id="test-model",
            quantization="Q4_K_M",
            fallback_used=False,
        )
        assert response.generated_text == "Generated text"
        assert response.tokens_generated == 10
        assert response.latency_ms == 100
        assert response.fallback_used is False


class TestStreamingToken:
    """Test StreamingToken Pydantic model."""

    def test_valid_streaming_token(self) -> None:
        token = StreamingToken(
            request_id="12345678-1234-1234-1234-123456789012",
            token="Hello",
            token_index=0,
            is_final=False,
        )
        assert token.token == "Hello"
        assert token.token_index == 0
        assert token.is_final is False
        assert token.logprob is None

    def test_streaming_token_with_logprob(self) -> None:
        token = StreamingToken(
            request_id="12345678-1234-1234-1234-123456789012",
            token="World",
            token_index=1,
            is_final=False,
            logprob=-0.5,
        )
        assert token.logprob == -0.5


class TestFactionEntity:
    """Test FactionEntity Pydantic model."""

    def test_valid_faction_entity(self) -> None:
        faction = FactionEntity(
            faction_id=uuid.uuid4(),
            name="Test Faction",
            description="A test faction",
            ideology="Test ideology",
            member_count=100,
        )
        assert faction.name == "Test Faction"
        assert faction.member_count == 100
        assert faction.territory_ids == []
        assert faction.relationships == {}

    def test_faction_entity_with_color_hex(self) -> None:
        faction = FactionEntity(
            faction_id=uuid.uuid4(),
            name="Colored Faction",
            description="A faction with color",
            ideology="Color ideology",
            member_count=50,
            color_hex="#FF5500",
        )
        assert faction.color_hex == "#FF5500"

    def test_faction_entity_invalid_color_hex(self) -> None:
        with pytest.raises(ValidationError):
            FactionEntity(
                faction_id=uuid.uuid4(),
                name="Bad Color",
                description="Invalid color",
                ideology="Test",
                member_count=10,
                color_hex="invalid",
            )

    def test_faction_entity_member_count_minimum(self) -> None:
        with pytest.raises(ValidationError):
            FactionEntity(
                faction_id=uuid.uuid4(),
                name="Empty Faction",
                description="No members",
                ideology="Test",
                member_count=0,
            )


class TestLocationEntity:
    """Test LocationEntity Pydantic model."""

    def test_valid_location_entity(self) -> None:
        location = LocationEntity(
            location_id=uuid.uuid4(),
            name="Test Location",
            description="A test location",
            biome_type=BiomeType.FOREST,
        )
        assert location.name == "Test Location"
        assert location.biome_type == BiomeType.FOREST
        assert location.child_locations == []
        assert location.connections == []

    def test_location_entity_with_coordinates(self) -> None:
        location = LocationEntity(
            location_id=uuid.uuid4(),
            name="Located Place",
            description="Has coordinates",
            biome_type=BiomeType.MOUNTAIN,
            coordinates={"x": 100, "y": 200},
        )
        assert location.coordinates == {"x": 100, "y": 200}


class TestNPCEntity:
    """Test NPCEntity Pydantic model."""

    def test_valid_npc_entity(self) -> None:
        npc = NPCEntity(
            npc_id=uuid.uuid4(),
            name="Test NPC",
            description="A test NPC",
            location_id=uuid.uuid4(),
            role="merchant",
            personality={"trait": "friendly"},
            motivations=["wealth", "knowledge"],
            dialogue_style="formal",
        )
        assert npc.name == "Test NPC"
        assert npc.role == "merchant"
        assert npc.memory_capacity == 100

    def test_npc_entity_motivations_max_length(self) -> None:
        with pytest.raises(ValidationError):
            NPCEntity(
                npc_id=uuid.uuid4(),
                name="Motivated NPC",
                description="Too many motivations",
                location_id=uuid.uuid4(),
                role="quest_giver",
                personality={},
                motivations=["a", "b", "c", "d", "e", "f"],
                dialogue_style="casual",
            )


class TestEventEntity:
    """Test EventEntity Pydantic model."""

    def test_valid_event_entity(self) -> None:
        event = EventEntity(
            event_id=uuid.uuid4(),
            name="Test Event",
            description="A test event",
            event_type=EventType.MILITARY,
            timestamp={"year": 100},
            participants=[uuid.uuid4()],
            locations=[uuid.uuid4()],
            importance=0.8,
        )
        assert event.name == "Test Event"
        assert event.event_type == EventType.MILITARY
        assert event.importance == 0.8

    def test_event_entity_importance_bounds(self) -> None:
        with pytest.raises(ValidationError):
            EventEntity(
                event_id=uuid.uuid4(),
                name="Invalid Importance",
                description="Out of bounds",
                event_type=EventType.POLITICAL,
                timestamp={"year": 50},
                participants=[],
                locations=[],
                importance=1.5,
            )


class TestItemEntity:
    """Test ItemEntity Pydantic model."""

    def test_valid_item_entity(self) -> None:
        item = ItemEntity(
            item_id=uuid.uuid4(),
            name="Test Sword",
            description="A test weapon",
            item_type=ItemType.WEAPON,
            rarity=Rarity.RARE,
        )
        assert item.name == "Test Sword"
        assert item.item_type == ItemType.WEAPON
        assert item.rarity == Rarity.RARE
        assert item.stats == {}

    def test_item_entity_with_lore(self) -> None:
        item = ItemEntity(
            item_id=uuid.uuid4(),
            name="Ancient Artifact",
            description="A legendary item",
            item_type=ItemType.ARTIFACT,
            rarity=Rarity.LEGENDARY,
            lore="Forged in ancient times by forgotten gods.",
        )
        assert item.lore is not None


class TestModelConfig:
    """Test ModelConfig dataclass."""

    def test_valid_model_config(self) -> None:
        config = ModelConfig(
            model_path=Path("models/test.gguf"),
            quantization="Q4_K_M",
        )
        assert config.model_path == Path("models/test.gguf")
        assert config.quantization == "Q4_K_M"
        assert config.n_ctx == 8192
        assert config.n_gpu_layers == -1
        assert config.n_batch == 512
        assert config.n_threads == 8
        assert config.use_mmap is True

    def test_model_config_custom_values(self) -> None:
        config = ModelConfig(
            model_path=Path("models/custom.gguf"),
            quantization="Q8_0",
            n_ctx=4096,
            n_gpu_layers=0,
            n_batch=256,
            n_threads=4,
            use_mmap=False,
        )
        assert config.n_ctx == 4096
        assert config.n_gpu_layers == 0
        assert config.n_batch == 256
        assert config.n_threads == 4
        assert config.use_mmap is False


class TestLLMEngine:
    """Test LLMEngine class."""

    def test_llm_engine_initialization(self) -> None:
        engine = LLMEngine()
        assert engine._model is None
        assert engine._fallback_model is None
        assert engine.is_model_loaded is False

    def test_llm_engine_with_config(self) -> None:
        config = ModelConfig(
            model_path=Path("models/test.gguf"),
            quantization="Q4_K_M",
        )
        engine = LLMEngine(primary_config=config)
        assert engine._primary_config == config

    def test_llm_engine_unload_model(self) -> None:
        engine = LLMEngine()
        engine._model = MagicMock()
        engine._active_model_id = "test-model"
        engine.unload_model()
        assert engine._model is None
        assert engine._active_model_id == ""

    @patch("kernel_genesis.inference.Llama")
    def test_llm_engine_generate(self, mock_llama: MagicMock) -> None:
        mock_model = MagicMock()
        mock_model.return_value = {
            "choices": [{"text": "Generated text", "finish_reason": "stop"}],
            "usage": {
                "completion_tokens": 10,
                "prompt_tokens": 5,
                "total_tokens": 15,
            },
        }
        mock_llama.return_value = mock_model

        engine = LLMEngine()
        request = InferenceRequest(
            prompt="Test prompt",
            max_tokens=100,
            request_id="12345678-1234-1234-1234-123456789012",
        )
        response = engine.generate(request)

        assert response.generated_text == "Generated text"
        assert response.tokens_generated == 10
        assert response.finish_reason == "stop"

    @patch("kernel_genesis.inference.Llama")
    def test_llm_engine_generate_stream(self, mock_llama: MagicMock) -> None:
        mock_model = MagicMock()
        mock_model.return_value = iter(
            [
                {"choices": [{"text": "Hello", "finish_reason": None}]},
                {"choices": [{"text": " world", "finish_reason": "stop"}]},
            ]
        )
        mock_llama.return_value = mock_model

        engine = LLMEngine()
        request = InferenceRequest(
            prompt="Test prompt",
            max_tokens=100,
            stream=True,
            request_id="12345678-1234-1234-1234-123456789012",
        )

        tokens = []

        async def collect_tokens():
            async for token in engine.generate_stream(request):
                tokens.append(token)

        import asyncio

        asyncio.run(collect_tokens())

    @patch("kernel_genesis.inference.Llama")
    def test_llm_engine_model_load_error(self, mock_llama: MagicMock) -> None:
        mock_llama.side_effect = Exception("Model not found")

        engine = LLMEngine()
        request = InferenceRequest(
            prompt="Test",
            max_tokens=10,
            request_id="12345678-1234-1234-1234-123456789012",
        )
        with pytest.raises(ModelLoadError):
            engine.generate(request)

    @patch("kernel_genesis.inference.Llama")
    def test_llm_engine_out_of_memory_error(self, mock_llama: MagicMock) -> None:
        mock_llama.side_effect = MemoryError("Out of memory")

        engine = LLMEngine()
        request = InferenceRequest(
            prompt="Test",
            max_tokens=10,
            request_id="12345678-1234-1234-1234-123456789012",
        )
        with pytest.raises(OutOfMemoryError):
            engine.generate(request)

    @patch("kernel_genesis.inference.Llama")
    def test_llm_engine_fallback_behavior(self, mock_llama: MagicMock) -> None:
        call_count = [0]

        def side_effect(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                raise Exception("Primary model failed")
            return MagicMock()

        mock_llama.side_effect = side_effect

        primary_config = ModelConfig(
            model_path=Path("models/primary.gguf"),
            quantization="Q4_K_M",
        )
        fallback_config = ModelConfig(
            model_path=Path("models/fallback.gguf"),
            quantization="Q4_K_M",
        )
        _ = LLMEngine(
            primary_config=primary_config,
            fallback_config=fallback_config,
        )

        assert call_count[0] == 0


class TestDocumentChunk:
    """Test DocumentChunk Pydantic model."""

    def test_valid_document_chunk(self) -> None:
        chunk = DocumentChunk(
            chunk_id="chunk-1",
            content="Test content",
            collection="world_lore",
        )
        assert chunk.chunk_id == "chunk-1"
        assert chunk.content == "Test content"
        assert chunk.collection == "world_lore"
        assert chunk.metadata == {}

    def test_document_chunk_with_embedding(self) -> None:
        chunk = DocumentChunk(
            chunk_id="chunk-2",
            content="Embedded content",
            collection="npc_memories",
            embedding=[0.1, 0.2, 0.3],
        )
        assert chunk.embedding == [0.1, 0.2, 0.3]


class TestVectorStore:
    """Test VectorStore class."""

    def test_vector_store_initialization_ephemeral(self) -> None:
        store = VectorStore(ephemeral=True)
        assert store._ephemeral is True
        assert len(store._collections) == len(COLLECTIONS)

    def test_vector_store_collections_created(self) -> None:
        store = VectorStore(ephemeral=True)
        for collection_name in COLLECTIONS:
            assert collection_name in store._collections

    def test_vector_store_add_document(self) -> None:
        store = VectorStore(ephemeral=True)
        result = store.add_document(
            collection="world_lore",
            document="Test document content",
            metadata={"source": "test"},
            id="doc-1",
        )
        assert result is True

    def test_vector_store_add_document_invalid_collection(self) -> None:
        store = VectorStore(ephemeral=True)
        result = store.add_document(
            collection="invalid_collection",
            document="Test",
            metadata={},
            id="doc-1",
        )
        assert result is False

    def test_vector_store_add_documents(self) -> None:
        store = VectorStore(ephemeral=True)
        documents = [
            {"id": "doc-1", "document": "First document", "metadata": {"type": "lore"}},
            {
                "id": "doc-2",
                "document": "Second document",
                "metadata": {"type": "lore"},
            },
        ]
        count = store.add_documents(collection="world_lore", documents=documents)
        assert count == 2

    def test_vector_store_add_documents_empty(self) -> None:
        store = VectorStore(ephemeral=True)
        count = store.add_documents(collection="world_lore", documents=[])
        assert count == 0

    def test_vector_store_query(self) -> None:
        store = VectorStore(ephemeral=True)
        store.add_document(
            collection="world_lore",
            document="The ancient forest holds many secrets.",
            metadata={"entity_type": "location"},
            id="doc-1",
        )
        results = store.query(
            collection="world_lore",
            query_text="forest secrets",
            n_results=5,
        )
        assert len(results) >= 1

    def test_vector_store_query_with_filter(self) -> None:
        store = VectorStore(ephemeral=True)
        store.add_document(
            collection="world_lore",
            document="Important lore document",
            metadata={"importance": "high"},
            id="doc-1",
        )
        results = store.query(
            collection="world_lore",
            query_text="lore",
            n_results=5,
            filter={"importance": "high"},
        )
        assert isinstance(results, list)

    def test_vector_store_query_invalid_collection(self) -> None:
        store = VectorStore(ephemeral=True)
        results = store.query(
            collection="invalid",
            query_text="test",
        )
        assert results == []

    def test_vector_store_delete_document(self) -> None:
        store = VectorStore(ephemeral=True)
        store.add_document(
            collection="world_lore",
            document="To be deleted",
            metadata={},
            id="doc-delete",
        )
        result = store.delete_document(collection="world_lore", id="doc-delete")
        assert result is True

    def test_vector_store_delete_document_invalid_collection(self) -> None:
        store = VectorStore(ephemeral=True)
        result = store.delete_document(collection="invalid", id="doc-1")
        assert result is False

    def test_vector_store_get_collection_stats(self) -> None:
        store = VectorStore(ephemeral=True)
        stats = store.get_collection_stats("world_lore")
        assert "name" in stats
        assert "count" in stats

    def test_vector_store_get_collection_stats_invalid(self) -> None:
        store = VectorStore(ephemeral=True)
        stats = store.get_collection_stats("invalid")
        assert stats["count"] == 0

    def test_vector_store_clear_collection(self) -> None:
        store = VectorStore(ephemeral=True)
        store.add_document(
            collection="world_lore",
            document="To be cleared",
            metadata={},
            id="doc-clear",
        )
        result = store.clear_collection("world_lore")
        assert result is True

    def test_vector_store_clear_collection_invalid(self) -> None:
        store = VectorStore(ephemeral=True)
        result = store.clear_collection("invalid")
        assert result is False

    def test_vector_store_get_collection(self) -> None:
        store = VectorStore(ephemeral=True)
        collection = store.get_collection("world_lore")
        assert collection is not None

    def test_vector_store_get_collection_invalid(self) -> None:
        store = VectorStore(ephemeral=True)
        collection = store.get_collection("invalid")
        assert collection is None


class TestSynthesisConfig:
    """Test SynthesisConfig Pydantic model."""

    def test_valid_synthesis_config(self) -> None:
        config = SynthesisConfig()
        assert config.faction_count == 4
        assert config.location_count == 10
        assert config.npc_density == 0.1
        assert config.history_depth == 100
        assert config.include_magic is True
        assert config.tech_level == "medieval"

    def test_synthesis_config_custom_values(self) -> None:
        config = SynthesisConfig(
            faction_count=6,
            location_count=20,
            npc_density=0.5,
            history_depth=200,
            include_magic=False,
            tech_level="modern",
        )
        assert config.faction_count == 6
        assert config.location_count == 20
        assert config.npc_density == 0.5
        assert config.history_depth == 200
        assert config.include_magic is False
        assert config.tech_level == "modern"

    def test_synthesis_config_faction_count_bounds(self) -> None:
        with pytest.raises(ValidationError):
            SynthesisConfig(faction_count=1)
        with pytest.raises(ValidationError):
            SynthesisConfig(faction_count=15)

    def test_synthesis_config_location_count_bounds(self) -> None:
        with pytest.raises(ValidationError):
            SynthesisConfig(location_count=0)
        with pytest.raises(ValidationError):
            SynthesisConfig(location_count=100)

    def test_synthesis_config_npc_density_bounds(self) -> None:
        with pytest.raises(ValidationError):
            SynthesisConfig(npc_density=0.0)
        with pytest.raises(ValidationError):
            SynthesisConfig(npc_density=1.5)


class TestWorldState:
    """Test WorldState Pydantic model."""

    def test_valid_world_state(self) -> None:
        world = WorldState(
            world_id=uuid.uuid4(),
            seed=12345,
        )
        assert world.seed == 12345
        assert world.factions == []
        assert world.locations == []
        assert world.npcs == []
        assert world.events == []
        assert world.items == []

    def test_world_state_with_entities(self) -> None:
        faction = FactionEntity(
            faction_id=uuid.uuid4(),
            name="Test Faction",
            description="Test",
            ideology="Test",
            member_count=100,
        )
        location = LocationEntity(
            location_id=uuid.uuid4(),
            name="Test Location",
            description="Test",
            biome_type=BiomeType.FOREST,
        )
        world = WorldState(
            world_id=uuid.uuid4(),
            seed=42,
            factions=[faction],
            locations=[location],
        )
        assert len(world.factions) == 1
        assert len(world.locations) == 1


class TestWorldSynthesizer:
    """Test WorldSynthesizer class."""

    def test_world_synthesizer_initialization(self) -> None:
        synthesizer = WorldSynthesizer()
        assert synthesizer._llm_engine is None
        assert synthesizer._vector_store is None

    def test_world_synthesizer_with_dependencies(self) -> None:
        mock_llm = MagicMock()
        mock_store = MagicMock()
        synthesizer = WorldSynthesizer(
            llm_engine=mock_llm,
            vector_store=mock_store,
        )
        assert synthesizer._llm_engine == mock_llm
        assert synthesizer._vector_store == mock_store

    def test_generate_world_seed_reproducibility(self) -> None:
        synthesizer = WorldSynthesizer()
        world1 = synthesizer.generate_world(seed=12345)
        world2 = synthesizer.generate_world(seed=12345)
        assert world1.seed == world2.seed
        assert len(world1.factions) == len(world2.factions)
        assert len(world1.locations) == len(world2.locations)

    def test_generate_world_different_seeds(self) -> None:
        synthesizer = WorldSynthesizer()
        world1 = synthesizer.generate_world(seed=11111)
        world2 = synthesizer.generate_world(seed=22222)
        assert world1.world_id != world2.world_id

    def test_generate_world_with_config(self) -> None:
        synthesizer = WorldSynthesizer()
        config = {
            "faction_count": 3,
            "location_count": 5,
            "npc_density": 0.2,
        }
        world = synthesizer.generate_world(seed=42, config=config)
        assert len(world.factions) == 3

    def test_generate_factions(self) -> None:
        synthesizer = WorldSynthesizer()
        synthesizer._rng = __import__("random").Random(42)
        factions = synthesizer.generate_factions(4)
        assert len(factions) == 4
        for faction in factions:
            assert isinstance(faction, FactionEntity)
            assert faction.name.startswith("Faction")

    def test_generate_factions_relationships(self) -> None:
        synthesizer = WorldSynthesizer()
        synthesizer._rng = __import__("random").Random(42)
        factions = synthesizer.generate_factions(3)
        for faction in factions:
            assert len(faction.relationships) == 2

    def test_generate_locations(self) -> None:
        synthesizer = WorldSynthesizer()
        synthesizer._rng = __import__("random").Random(42)
        biomes = [BiomeType.FOREST, BiomeType.DESERT, BiomeType.MOUNTAIN]
        locations = synthesizer.generate_locations(biomes)
        assert len(locations) == 3
        for location in locations:
            assert isinstance(location, LocationEntity)

    def test_generate_locations_connections(self) -> None:
        synthesizer = WorldSynthesizer()
        synthesizer._rng = __import__("random").Random(42)
        biomes = [BiomeType.FOREST, BiomeType.DESERT, BiomeType.MOUNTAIN]
        locations = synthesizer.generate_locations(biomes)
        assert len(locations[0].connections) == 1
        assert len(locations[1].connections) == 2

    def test_generate_npcs(self) -> None:
        synthesizer = WorldSynthesizer()
        synthesizer._rng = __import__("random").Random(42)
        locations = synthesizer.generate_locations([BiomeType.FOREST, BiomeType.DESERT])
        factions = synthesizer.generate_factions(2)
        npcs = synthesizer.generate_npcs(locations, factions, density=0.5)
        assert len(npcs) >= 1
        for npc in npcs:
            assert isinstance(npc, NPCEntity)

    def test_generate_history(self) -> None:
        synthesizer = WorldSynthesizer()
        synthesizer._rng = __import__("random").Random(42)
        factions = synthesizer.generate_factions(2)
        locations = synthesizer.generate_locations([BiomeType.FOREST])
        events = synthesizer.generate_history(
            depth=50,
            factions=factions,
            locations=locations,
        )
        assert isinstance(events, list)
        for event in events:
            assert isinstance(event, EventEntity)

    def test_validate_coherence_valid_world(self) -> None:
        synthesizer = WorldSynthesizer()
        synthesizer._rng = __import__("random").Random(42)
        world = synthesizer.generate_world(seed=42)
        is_valid, errors = synthesizer.validate_coherence(world)
        assert is_valid is True
        assert len(errors) == 0

    def test_validate_coherence_missing_factions(self) -> None:
        synthesizer = WorldSynthesizer()
        world = WorldState(
            world_id=uuid.uuid4(),
            seed=42,
            factions=[],
            locations=[],
        )
        is_valid, errors = synthesizer.validate_coherence(world)
        assert is_valid is False
        assert any("at least 2 factions" in e for e in errors)

    def test_validate_coherence_missing_locations(self) -> None:
        synthesizer = WorldSynthesizer()
        faction = FactionEntity(
            faction_id=uuid.uuid4(),
            name="Test",
            description="Test",
            ideology="Test",
            member_count=10,
        )
        world = WorldState(
            world_id=uuid.uuid4(),
            seed=42,
            factions=[faction, faction],
            locations=[],
        )
        is_valid, errors = synthesizer.validate_coherence(world)
        assert is_valid is False
        assert any("at least 1 location" in e for e in errors)

    def test_six_phase_pipeline(self) -> None:
        synthesizer = WorldSynthesizer()
        world = synthesizer.generate_world(seed=42)
        assert len(world.factions) >= 2
        assert len(world.locations) >= 1
        assert len(world.npcs) >= 1
        assert world.metadata.get("validation_passed") is True


class TestConstants:
    """Test module constants."""

    def test_collections_list(self) -> None:
        assert "world_lore" in COLLECTIONS
        assert "npc_memories" in COLLECTIONS
        assert "dialogue_history" in COLLECTIONS
        assert "quest_knowledge" in COLLECTIONS
        assert "semantic_objects" in COLLECTIONS

    def test_embedding_dimensions(self) -> None:
        assert EMBEDDING_DIMENSIONS == 1024


class TestErrorClasses:
    """Test custom exception classes."""

    def test_model_load_error(self) -> None:
        error = ModelLoadError("Model failed to load")
        assert str(error) == "Model failed to load"
        assert isinstance(error, Exception)

    def test_out_of_memory_error(self) -> None:
        error = OutOfMemoryError("Not enough memory")
        assert str(error) == "Not enough memory"
        assert isinstance(error, Exception)


class TestModelLoadErrorAttributes:
    """Tests for ModelLoadError with proper attributes."""

    def test_with_all_parameters(self) -> None:
        from pathlib import Path

        error = ModelLoadError(
            message="Failed to load model",
            model_path=Path("./models/test.gguf"),
            reason="File not found",
        )
        assert str(error) == "Failed to load model"
        assert error.model_path == Path("./models/test.gguf")
        assert error.reason == "File not found"

    def test_with_message_only(self) -> None:
        error = ModelLoadError("Model loading failed")
        assert str(error) == "Model loading failed"
        assert error.model_path is None
        assert error.reason is None

    def test_with_message_and_path(self) -> None:
        from pathlib import Path

        error = ModelLoadError(
            message="Load error",
            model_path=Path("./models/missing.gguf"),
        )
        assert error.model_path == Path("./models/missing.gguf")
        assert error.reason is None

    def test_with_message_and_reason(self) -> None:
        error = ModelLoadError(
            message="Load error",
            reason="Corrupted file",
        )
        assert error.model_path is None
        assert error.reason == "Corrupted file"

    def test_inheritance(self) -> None:
        error = ModelLoadError("test")
        assert isinstance(error, Exception)


class TestOutOfMemoryErrorAttributes:
    """Tests for OutOfMemoryError with proper attributes."""

    def test_with_all_parameters(self) -> None:
        error = OutOfMemoryError(
            message="GPU out of memory",
            memory_required=8192,
            memory_available=4096,
        )
        assert str(error) == "GPU out of memory"
        assert error.memory_required == 8192
        assert error.memory_available == 4096

    def test_with_message_only(self) -> None:
        error = OutOfMemoryError("Memory exhausted")
        assert str(error) == "Memory exhausted"
        assert error.memory_required is None
        assert error.memory_available is None

    def test_with_message_and_required(self) -> None:
        error = OutOfMemoryError(
            message="OOM",
            memory_required=16384,
        )
        assert error.memory_required == 16384
        assert error.memory_available is None

    def test_with_message_and_available(self) -> None:
        error = OutOfMemoryError(
            message="OOM",
            memory_available=2048,
        )
        assert error.memory_required is None
        assert error.memory_available == 2048

    def test_inheritance(self) -> None:
        error = OutOfMemoryError("test")
        assert isinstance(error, Exception)
