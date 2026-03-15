"""Dialogue prompt building utilities for NPC dialogue generation.

Implements TDD-1 (Bridge) specifications for prompt construction.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from kernel_api.schemas import WorldContext

if TYPE_CHECKING:
    from kernel_agents.schemas import NPCProfile, Goal


def build_system_prompt(npc_id: str) -> str:
    """Build system prompt for NPC dialogue generation."""
    return (
        f"You are role-playing as an NPC named '{npc_id}' in a video game. "
        "Respond ONLY with your character's spoken dialogue. "
        "Do NOT include any internal reasoning, thinking process, or meta-commentary. "
        "Do NOT explain what you are doing or why. "
        "Speak directly as the character would speak to the player. "
        "Return your response as a JSON object with exactly two fields: "
        '"response_text" (your spoken dialogue as a string) and '
        '"emotion" (one of: neutral, friendly, angry, sad, fearful, happy).'
    )


def build_enhanced_system_prompt(
    npc_id: str,
    persona: NPCProfile | None,
    persona_traits_display_limit: int = 5,
    persona_quirks_display_limit: int = 3,
) -> str:
    """Build system prompt with optional persona context."""
    base_prompt = (
        f"You are role-playing as an NPC named '{npc_id}' in a video game. "
        "Respond ONLY with your character's spoken dialogue. "
        "Do NOT include any internal reasoning, thinking process, or meta-commentary. "
        "Do NOT explain what you are doing or why. "
        "Speak directly as the character would speak to the player. "
        "Return your response as a JSON object with exactly two fields: "
        '"response_text" (your spoken dialogue as a string) and '
        '"emotion" (one of: neutral, friendly, angry, sad, fearful, happy).'
    )

    if persona:
        traits = ", ".join(
            t.get("name", str(t)) for t in persona.traits[:persona_traits_display_limit]
        )
        return (
            f"You are role-playing as {persona.name}, a {persona.age}-year-old {persona.species}. "
            f"Occupation: {persona.occupation}. "
            f"Traits: {traits}. "
            f"Quirks: {', '.join(persona.quirks[:persona_quirks_display_limit])}. "
            "Respond ONLY with your character's spoken dialogue. "
            "Return your response as a JSON object with exactly two fields: "
            '"response_text" (your spoken dialogue as a string) and '
            '"emotion" (one of: neutral, friendly, angry, sad, fearful, happy).'
        )

    return base_prompt


def build_npc_system_prompt(
    name: str,
    description: str,
    personality: dict[str, Any],
    dialogue_style: str,
    motivations: list[str],
    role: str,
) -> str:
    """Build system prompt from NPCEntity fields for API-created NPCs."""
    personality_str = ""
    for key, value in personality.items():
        if isinstance(value, dict):
            nested = ", ".join(f"{k}: {v}" for k, v in value.items())
            personality_str += f"{key} ({nested}); "
        else:
            personality_str += f"{key}: {value}; "

    motivations_str = ", ".join(motivations) if motivations else "none specified"

    return (
        f"You are role-playing as {name}. {description} "
        f"Personality: {personality_str} "
        f"Role: {role}. "
        f"Motivations: {motivations_str}. "
        f"Dialogue style: {dialogue_style}. "
        f"Stay in character and respond naturally as {name} would. "
        "Respond ONLY with your character's spoken dialogue. "
        "Return your response as a JSON object with exactly two fields: "
        '"response_text" (your spoken dialogue as a string) and '
        '"emotion" (one of: neutral, friendly, angry, sad, fearful, happy).'
    )


def build_dialogue_prompt(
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


def build_enhanced_dialogue_prompt(
    npc_id: str,
    player_input: str,
    context: str,
    world_context: WorldContext,
    persona: NPCProfile | None,
    goals: list[Goal],
) -> str:
    """Build dialogue generation prompt with enhanced context."""
    context_section = f"\n{context}\n" if context else ""

    goals_section = ""
    if goals:
        goals_section = f"Current goal: {goals[0].description}\n"

    return (
        f"[NPC: {npc_id}]\n"
        f"Time: {world_context.time_of_day:.1f}h | Weather: {world_context.weather.value}\n"
        f"{context_section}"
        f"{goals_section}"
        f"Player: {player_input}\n"
        f"NPC response:"
    )


def extract_emotion(text: str) -> str:
    """Extract emotion tag from generated text."""
    emotion_markers: dict[str, list[str]] = {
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
