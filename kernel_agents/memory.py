# kernel_agents/memory.py
# Reflective Memory Management system for NPC cognitive architecture.
# Implements TDD-3-Agents.md Section 4 specifications.
"""Memory management with 4-level hierarchy, decay engine, and consolidation."""

import asyncio
import math
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from kernel_api.config import load_memory_config
from kernel_agents.schemas import MemoryEntry, MemoryLevel, MemoryType
from kernel_genesis.vectordb import VectorStore

_memory_config = load_memory_config()


class DecayConfig:
    """Decay parameters for memory strength calculation (backward compatibility)."""

    LAMBDA_WORKING: float = _memory_config.lambda_working
    LAMBDA_SHORT: float = _memory_config.lambda_short
    LAMBDA_LONG: float = _memory_config.lambda_long
    BETA: float = _memory_config.beta
    ALPHA: float = _memory_config.alpha
    GAMMA: float = _memory_config.gamma
    T_PROMOTE_L1_L2: float = _memory_config.t_promote_l1_l2
    T_PROMOTE_L2_L3: float = _memory_config.t_promote_l2_l3
    T_DEMOTE: float = _memory_config.t_demote
    A_MIN_L1_L2: int = _memory_config.a_min_l1_l2
    A_MIN_L2_L3: int = _memory_config.a_min_l2_l3
    A_MIN_L3_L4: int = _memory_config.a_min_l3_l4


class MemoryManager:
    """Manages NPC memory with 4-level hierarchy and temporal decay."""

    L1_CAPACITY: int = _memory_config.l1_capacity
    L2_CAPACITY: int = _memory_config.l2_capacity
    L3_CAPACITY: int = _memory_config.l3_capacity

    def __init__(self, vector_store: VectorStore | None = None) -> None:
        self._vector_store = vector_store
        self._config = load_memory_config()
        self._l1_working: dict[UUID, dict[UUID, MemoryEntry]] = {}
        self._l2_short_term: dict[UUID, dict[UUID, MemoryEntry]] = {}
        self._l3_long_term: dict[UUID, dict[UUID, MemoryEntry]] = {}
        self._l4_semantic: dict[UUID, dict[UUID, MemoryEntry]] = {}
        self._all_memories: dict[UUID, MemoryEntry] = {}
        self._consolidation_task: asyncio.Task[None] | None = None
        self._consolidation_running: bool = False
        self._load_from_vectordb()

    def add_memory(
        self,
        npc_id: UUID,
        content: str,
        memory_type: MemoryType,
        importance: float,
        **kwargs: Any,
    ) -> MemoryEntry:
        """Add a new memory to the hierarchy."""
        now = datetime.now(timezone.utc)
        memory_id = uuid4()

        decay_rate = self._get_decay_rate(MemoryLevel.WORKING)
        if memory_type == MemoryType.FACT:
            memory_level = MemoryLevel.SEMANTIC
            decay_rate = 0.0
        else:
            memory_level = MemoryLevel.WORKING

        memory = MemoryEntry(
            memory_id=memory_id,
            npc_id=npc_id,
            content=content,
            timestamp=now,
            last_accessed=now,
            importance=min(1.0, max(0.0, importance)),
            emotion=kwargs.get("emotion"),
            memory_type=memory_type,
            memory_level=memory_level,
            decay_rate=decay_rate,
            current_strength=min(1.0, max(0.0, importance)),
            access_count=0,
            entities=kwargs.get("entities", []),
            location=kwargs.get("location"),
            source_event=kwargs.get("source_event"),
            consolidation_count=0,
            embedding=None,
        )

        if npc_id not in self._l1_working:
            self._l1_working[npc_id] = {}
        if npc_id not in self._l2_short_term:
            self._l2_short_term[npc_id] = {}
        if npc_id not in self._l3_long_term:
            self._l3_long_term[npc_id] = {}
        if npc_id not in self._l4_semantic:
            self._l4_semantic[npc_id] = {}

        if memory_level == MemoryLevel.SEMANTIC:
            self._l4_semantic[npc_id][memory_id] = memory
            self._persist_to_vectordb(memory)
        else:
            if len(self._l1_working[npc_id]) >= self._config.l1_capacity:
                self._evict_oldest_l1(npc_id)
            self._l1_working[npc_id][memory_id] = memory

        self._all_memories[memory_id] = memory
        return memory

    def get_memories(
        self,
        npc_id: UUID,
        query: str | None = None,
        limit: int = 10,
        update_access: bool = True,
    ) -> list[MemoryEntry]:
        """Retrieve memories for an NPC, optionally filtered by query."""
        memories: list[MemoryEntry] = []

        if npc_id in self._l1_working:
            memories.extend(self._l1_working[npc_id].values())
        if npc_id in self._l2_short_term:
            memories.extend(self._l2_short_term[npc_id].values())
        if npc_id in self._l3_long_term:
            memories.extend(self._l3_long_term[npc_id].values())
        if npc_id in self._l4_semantic:
            memories.extend(self._l4_semantic[npc_id].values())

        if query and self._vector_store:
            vector_results = self._vector_store.query(
                collection="npc_memories",
                query_text=query,
                n_results=limit,
                filter={"npc_id": str(npc_id)},
            )
            result_ids = {r["id"] for r in vector_results if r.get("id")}
            memories = [
                m
                for m in memories
                if str(m.memory_id) in result_ids
                or m.memory_level in (MemoryLevel.WORKING, MemoryLevel.SHORT_TERM)
            ]

        memories.sort(key=lambda m: m.current_strength, reverse=True)
        result = memories[:limit]

        if update_access:
            for memory in result:
                self.access_memory(memory.memory_id)

        return result

    def get_working_memory(self, npc_id: UUID) -> list[MemoryEntry]:
        """Get all memories in L1 working memory for an NPC."""
        if npc_id not in self._l1_working:
            return []
        return list(self._l1_working[npc_id].values())

    def access_memory(self, memory_id: UUID) -> MemoryEntry | None:
        """Access a memory, updating its access count and last_accessed."""
        if memory_id not in self._all_memories:
            return None

        memory = self._all_memories[memory_id]
        now = datetime.now(timezone.utc)

        updated_memory = MemoryEntry(
            memory_id=memory.memory_id,
            npc_id=memory.npc_id,
            content=memory.content,
            timestamp=memory.timestamp,
            last_accessed=now,
            importance=memory.importance,
            emotion=memory.emotion,
            memory_type=memory.memory_type,
            memory_level=memory.memory_level,
            decay_rate=memory.decay_rate,
            current_strength=memory.current_strength,
            access_count=memory.access_count + 1,
            entities=memory.entities,
            location=memory.location,
            source_event=memory.source_event,
            consolidation_count=memory.consolidation_count,
            embedding=memory.embedding,
        )

        self._all_memories[memory_id] = updated_memory
        self._update_memory_in_level(updated_memory)

        return updated_memory

    def decay_memories(self, npc_id: UUID) -> int:
        """Apply decay to all memories for an NPC. Returns count of forgotten."""
        forgotten_count = 0
        now = datetime.now(timezone.utc)

        for level_dict in [
            self._l1_working.get(npc_id, {}),
            self._l2_short_term.get(npc_id, {}),
            self._l3_long_term.get(npc_id, {}),
        ]:
            to_forget: list[UUID] = []
            for memory_id, memory in list(level_dict.items()):
                new_strength = self._calculate_decay(memory, now)
                if new_strength < self._config.t_demote:
                    to_forget.append(memory_id)
                else:
                    updated = MemoryEntry(
                        memory_id=memory.memory_id,
                        npc_id=memory.npc_id,
                        content=memory.content,
                        timestamp=memory.timestamp,
                        last_accessed=memory.last_accessed,
                        importance=memory.importance,
                        emotion=memory.emotion,
                        memory_type=memory.memory_type,
                        memory_level=memory.memory_level,
                        decay_rate=memory.decay_rate,
                        current_strength=new_strength,
                        access_count=memory.access_count,
                        entities=memory.entities,
                        location=memory.location,
                        source_event=memory.source_event,
                        consolidation_count=memory.consolidation_count,
                        embedding=memory.embedding,
                    )
                    level_dict[memory_id] = updated
                    self._all_memories[memory_id] = updated

            for mid in to_forget:
                self._remove_memory_from_level(mid, npc_id)
                if mid in self._all_memories:
                    del self._all_memories[mid]
                forgotten_count += 1

        return forgotten_count

    def consolidate_memories(self, npc_id: UUID) -> int:
        """Promote/demote memories between levels. Returns count of changes."""
        self._update_all_strengths(npc_id)
        
        changes = 0
        changes += self._promote_l1_to_l2(npc_id)
        changes += self._promote_l2_to_l3(npc_id)
        changes += self._promote_l3_to_l4(npc_id)
        changes += self._demote_memories(npc_id)

        return changes

    def _update_all_strengths(self, npc_id: UUID) -> None:
        """Update current_strength for all memories of an NPC."""
        now = datetime.now(timezone.utc)
        
        for level_dict in [
            self._l1_working.get(npc_id, {}),
            self._l2_short_term.get(npc_id, {}),
            self._l3_long_term.get(npc_id, {}),
            self._l4_semantic.get(npc_id, {}),
        ]:
            for memory_id, memory in list(level_dict.items()):
                new_strength = self._calculate_decay(memory, now)
                updated = MemoryEntry(
                    memory_id=memory.memory_id,
                    npc_id=memory.npc_id,
                    content=memory.content,
                    timestamp=memory.timestamp,
                    last_accessed=memory.last_accessed,
                    importance=memory.importance,
                    emotion=memory.emotion,
                    memory_type=memory.memory_type,
                    memory_level=memory.memory_level,
                    decay_rate=memory.decay_rate,
                    current_strength=new_strength,
                    access_count=memory.access_count,
                    entities=memory.entities,
                    location=memory.location,
                    source_event=memory.source_event,
                    consolidation_count=memory.consolidation_count,
                    embedding=memory.embedding,
                )
                level_dict[memory_id] = updated
                self._all_memories[memory_id] = updated

    def forget_memory(self, memory_id: UUID) -> bool:
        """Remove a specific memory. Returns True if successful."""
        if memory_id not in self._all_memories:
            return False

        memory = self._all_memories[memory_id]
        npc_id = memory.npc_id

        self._remove_memory_from_level(memory_id, npc_id)
        del self._all_memories[memory_id]

        if self._vector_store:
            self._vector_store.delete_document(
                collection="npc_memories",
                id=str(memory_id),
            )

        return True

    def get_memory_stats(self, npc_id: UUID) -> dict[str, Any]:
        """Get memory statistics for an NPC."""
        return {
            "l1_count": len(self._l1_working.get(npc_id, {})),
            "l2_count": len(self._l2_short_term.get(npc_id, {})),
            "l3_count": len(self._l3_long_term.get(npc_id, {})),
            "l4_count": len(self._l4_semantic.get(npc_id, {})),
            "total_memories": sum(
                len(d.get(npc_id, {}))
                for d in [
                    self._l1_working,
                    self._l2_short_term,
                    self._l3_long_term,
                    self._l4_semantic,
                ]
            ),
        }

    async def start_consolidation_cycle(self, interval_seconds: int = 60) -> None:
        """Start background consolidation cycle."""
        if self._consolidation_running:
            return

        self._consolidation_running = True

        async def _cycle() -> None:
            while self._consolidation_running:
                await asyncio.sleep(interval_seconds)
                if not self._consolidation_running:
                    break
                for npc_id in list(self._all_memories.values()):
                    if npc_id.npc_id:
                        self.decay_memories(npc_id.npc_id)
                        self.consolidate_memories(npc_id.npc_id)

        self._consolidation_task = asyncio.create_task(_cycle())

    def stop_consolidation_cycle(self) -> None:
        """Stop background consolidation cycle."""
        self._consolidation_running = False
        if self._consolidation_task:
            self._consolidation_task.cancel()
            self._consolidation_task = None

    def _calculate_decay(self, memory: MemoryEntry, now: datetime) -> float:
        """Calculate current memory strength using decay function."""
        hours_elapsed = (now - memory.timestamp).total_seconds() / 3600
        hours_since_access = (now - memory.last_accessed).total_seconds() / 3600

        decay_component = memory.importance * math.exp(
            -memory.decay_rate * hours_elapsed
        )
        access_boost = 1 + self._config.beta * memory.access_count
        recency_boost = 1 + self._config.alpha * math.exp(
            -self._config.gamma * hours_since_access
        )

        strength = decay_component * access_boost * recency_boost
        return min(1.0, max(0.0, strength))

    def _get_decay_rate(self, level: MemoryLevel) -> float:
        """Get decay rate for a memory level."""
        rates = {
            MemoryLevel.WORKING: self._config.lambda_working,
            MemoryLevel.SHORT_TERM: self._config.lambda_short,
            MemoryLevel.LONG_TERM: self._config.lambda_long,
            MemoryLevel.SEMANTIC: 0.0,
        }
        return rates.get(level, self._config.lambda_working)

    def _evict_oldest_l1(self, npc_id: UUID) -> None:
        """Evict oldest memory from L1, promoting to L2 if worthy."""
        if npc_id not in self._l1_working:
            return

        memories = list(self._l1_working[npc_id].values())
        if not memories:
            return

        oldest = min(memories, key=lambda m: m.timestamp)
        del self._l1_working[npc_id][oldest.memory_id]

        if oldest.importance > self._config.t_promote_l1_l2:
            updated = MemoryEntry(
                memory_id=oldest.memory_id,
                npc_id=oldest.npc_id,
                content=oldest.content,
                timestamp=oldest.timestamp,
                last_accessed=oldest.last_accessed,
                importance=oldest.importance,
                emotion=oldest.emotion,
                memory_type=oldest.memory_type,
                memory_level=MemoryLevel.SHORT_TERM,
                decay_rate=self._config.lambda_short,
                current_strength=oldest.current_strength,
                access_count=oldest.access_count,
                entities=oldest.entities,
                location=oldest.location,
                source_event=oldest.source_event,
                consolidation_count=oldest.consolidation_count + 1,
                embedding=oldest.embedding,
            )
            self._l2_short_term[npc_id][oldest.memory_id] = updated
            self._all_memories[oldest.memory_id] = updated

    def _promote_l1_to_l2(self, npc_id: UUID) -> int:
        """Promote memories from L1 to L2 based on criteria."""
        if npc_id not in self._l1_working:
            return 0

        promoted = 0
        to_promote: list[UUID] = []
        now = datetime.now(timezone.utc)

        for memory_id, memory in self._l1_working[npc_id].items():
            current_strength = self._calculate_decay(memory, now)
            if (
                current_strength > self._config.t_promote_l1_l2
                and memory.access_count >= self._config.a_min_l1_l2
            ):
                to_promote.append(memory_id)

        for mid in to_promote:
            memory = self._l1_working[npc_id].pop(mid)
            updated = MemoryEntry(
                memory_id=memory.memory_id,
                npc_id=memory.npc_id,
                content=memory.content,
                timestamp=memory.timestamp,
                last_accessed=memory.last_accessed,
                importance=memory.importance,
                emotion=memory.emotion,
                memory_type=memory.memory_type,
                memory_level=MemoryLevel.SHORT_TERM,
                decay_rate=self._config.lambda_short,
                current_strength=memory.current_strength,
                access_count=memory.access_count,
                entities=memory.entities,
                location=memory.location,
                source_event=memory.source_event,
                consolidation_count=memory.consolidation_count + 1,
                embedding=memory.embedding,
            )
            self._l2_short_term[npc_id][mid] = updated
            self._all_memories[mid] = updated
            self._persist_to_vectordb(updated)
            promoted += 1

        return promoted

    def _promote_l2_to_l3(self, npc_id: UUID) -> int:
        """Promote memories from L2 to L3 based on criteria."""
        if npc_id not in self._l2_short_term:
            return 0

        promoted = 0
        to_promote: list[UUID] = []
        now = datetime.now(timezone.utc)

        for memory_id, memory in self._l2_short_term[npc_id].items():
            current_strength = self._calculate_decay(memory, now)
            if (
                current_strength > self._config.t_promote_l2_l3
                and memory.access_count >= self._config.a_min_l2_l3
            ):
                to_promote.append(memory_id)

        for mid in to_promote:
            memory = self._l2_short_term[npc_id].pop(mid)
            updated = MemoryEntry(
                memory_id=memory.memory_id,
                npc_id=memory.npc_id,
                content=memory.content,
                timestamp=memory.timestamp,
                last_accessed=memory.last_accessed,
                importance=memory.importance,
                emotion=memory.emotion,
                memory_type=memory.memory_type,
                memory_level=MemoryLevel.LONG_TERM,
                decay_rate=self._config.lambda_long,
                current_strength=memory.current_strength,
                access_count=memory.access_count,
                entities=memory.entities,
                location=memory.location,
                source_event=memory.source_event,
                consolidation_count=memory.consolidation_count + 1,
                embedding=memory.embedding,
            )
            self._l3_long_term[npc_id][mid] = updated
            self._all_memories[mid] = updated
            self._persist_to_vectordb(updated)
            promoted += 1

        return promoted

    def _promote_l3_to_l4(self, npc_id: UUID) -> int:
        """Promote memories from L3 to L4 (semantic) based on criteria."""
        if npc_id not in self._l3_long_term:
            return 0

        promoted = 0
        to_promote: list[UUID] = []
        now = datetime.now(timezone.utc)

        for memory_id, memory in self._l3_long_term[npc_id].items():
            current_strength = self._calculate_decay(memory, now)
            if (
                current_strength > 0.8
                and memory.consolidation_count >= self._config.a_min_l3_l4
            ):
                to_promote.append(memory_id)

        for mid in to_promote:
            memory = self._l3_long_term[npc_id].pop(mid)
            updated = MemoryEntry(
                memory_id=memory.memory_id,
                npc_id=memory.npc_id,
                content=memory.content,
                timestamp=memory.timestamp,
                last_accessed=memory.last_accessed,
                importance=memory.importance,
                emotion=memory.emotion,
                memory_type=memory.memory_type,
                memory_level=MemoryLevel.SEMANTIC,
                decay_rate=0.0,
                current_strength=1.0,
                access_count=memory.access_count,
                entities=memory.entities,
                location=memory.location,
                source_event=memory.source_event,
                consolidation_count=memory.consolidation_count + 1,
                embedding=memory.embedding,
            )
            self._l4_semantic[npc_id][mid] = updated
            self._all_memories[mid] = updated
            self._persist_to_vectordb(updated)
            promoted += 1

        return promoted

    def _demote_memories(self, npc_id: UUID) -> int:
        """Demote memories with strength below threshold."""
        demoted = 0

        if npc_id in self._l2_short_term:
            to_demote: list[UUID] = []
            for memory_id, memory in self._l2_short_term[npc_id].items():
                if memory.current_strength < self._config.t_demote:
                    to_demote.append(memory_id)
            for mid in to_demote:
                del self._l2_short_term[npc_id][mid]
                if mid in self._all_memories:
                    del self._all_memories[mid]
                demoted += 1

        if npc_id in self._l3_long_term:
            to_demote_l3: list[UUID] = []
            for memory_id, memory in self._l3_long_term[npc_id].items():
                if memory.current_strength < self._config.t_demote:
                    to_demote_l3.append(memory_id)
            for mid in to_demote_l3:
                memory = self._l3_long_term[npc_id].pop(mid)
                updated = MemoryEntry(
                    memory_id=memory.memory_id,
                    npc_id=memory.npc_id,
                    content=memory.content,
                    timestamp=memory.timestamp,
                    last_accessed=memory.last_accessed,
                    importance=memory.importance,
                    emotion=memory.emotion,
                    memory_type=memory.memory_type,
                    memory_level=MemoryLevel.SHORT_TERM,
                    decay_rate=self._config.lambda_short,
                    current_strength=memory.current_strength,
                    access_count=memory.access_count,
                    entities=memory.entities,
                    location=memory.location,
                    source_event=memory.source_event,
                    consolidation_count=memory.consolidation_count,
                    embedding=memory.embedding,
                )
                self._l2_short_term[npc_id][mid] = updated
                self._all_memories[mid] = updated
                demoted += 1

        return demoted

    def _update_memory_in_level(self, memory: MemoryEntry) -> None:
        """Update memory in its current level."""
        npc_id = memory.npc_id
        memory_id = memory.memory_id

        level_maps = {
            MemoryLevel.WORKING: self._l1_working,
            MemoryLevel.SHORT_TERM: self._l2_short_term,
            MemoryLevel.LONG_TERM: self._l3_long_term,
            MemoryLevel.SEMANTIC: self._l4_semantic,
        }

        level_map = level_maps.get(memory.memory_level)
        if level_map and npc_id in level_map:
            level_map[npc_id][memory_id] = memory

    def _remove_memory_from_level(self, memory_id: UUID, npc_id: UUID) -> None:
        """Remove memory from its current level."""
        for level_dict in [
            self._l1_working.get(npc_id, {}),
            self._l2_short_term.get(npc_id, {}),
            self._l3_long_term.get(npc_id, {}),
            self._l4_semantic.get(npc_id, {}),
        ]:
            if memory_id in level_dict:
                del level_dict[memory_id]
                return

    def _persist_to_vectordb(self, memory: MemoryEntry) -> None:
        """Persist memory to ChromaDB for L2/L3/L4 levels."""
        if not self._vector_store:
            return

        metadata: dict[str, Any] = {
            "npc_id": str(memory.npc_id),
            "memory_type": memory.memory_type.value,
            "memory_level": memory.memory_level.value,
            "importance": memory.importance,
            "timestamp": memory.timestamp.isoformat(),
            "access_count": memory.access_count,
            "current_strength": memory.current_strength,
            "emotion": memory.emotion or 0.0,
        }

        self._vector_store.add_document(
            collection="npc_memories",
            document=memory.content,
            metadata=metadata,
            id=str(memory.memory_id),
        )

    def _load_from_vectordb(self) -> None:
        """Load L2/L3/L4 memories from ChromaDB on startup."""
        if not self._vector_store:
            return

        try:
            results = self._vector_store.query(
                collection="npc_memories",
                query_text="",
                n_results=10000,
            )

            for doc in results:
                if not doc.get("id") or not doc.get("document"):
                    continue

                metadata = doc.get("metadata", {})
                npc_id_str = metadata.get("npc_id")
                if not npc_id_str:
                    continue

                try:
                    npc_id = UUID(npc_id_str)
                    memory_id = UUID(doc["id"])
                    memory_level_str = metadata.get("memory_level", "short_term")
                    memory_level = MemoryLevel(memory_level_str)
                except (ValueError, KeyError):
                    continue

                memory = MemoryEntry(
                    memory_id=memory_id,
                    npc_id=npc_id,
                    content=doc["document"],
                    timestamp=datetime.fromisoformat(metadata.get("timestamp", "2024-01-01T00:00:00Z").replace("Z", "+00:00")),
                    last_accessed=datetime.now(timezone.utc),
                    importance=float(metadata.get("importance", 0.5)),
                    emotion=float(metadata.get("emotion", 0.0)) if metadata.get("emotion") else None,
                    memory_type=MemoryType(metadata.get("memory_type", "event")),
                    memory_level=memory_level,
                    decay_rate=self._get_decay_rate(memory_level),
                    current_strength=float(metadata.get("current_strength", 0.5)),
                    access_count=int(metadata.get("access_count", 0)),
                    entities=[],
                    location=None,
                    source_event=None,
                    consolidation_count=0,
                    embedding=None,
                )

                if npc_id not in self._l2_short_term:
                    self._l2_short_term[npc_id] = {}
                if npc_id not in self._l3_long_term:
                    self._l3_long_term[npc_id] = {}
                if npc_id not in self._l4_semantic:
                    self._l4_semantic[npc_id] = {}

                if memory_level == MemoryLevel.SHORT_TERM:
                    self._l2_short_term[npc_id][memory_id] = memory
                elif memory_level == MemoryLevel.LONG_TERM:
                    self._l3_long_term[npc_id][memory_id] = memory
                elif memory_level == MemoryLevel.SEMANTIC:
                    self._l4_semantic[npc_id][memory_id] = memory

                self._all_memories[memory_id] = memory
        except Exception:
            pass
