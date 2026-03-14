# kernel_pcg/extraction.py
# O-R-O Triple Extraction Pipeline for Semantic PCG Parser.
# Implements extraction, parsing, and validation per TDD-4-PCG.md Section 3.

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from kernel_pcg.schemas import (
    Context,
    Directionality,
    EntityType,
    Object,
    Relation,
    RelationType,
    Subject,
    Triple,
    ValidationStatus,
)

if TYPE_CHECKING:
    from kernel_genesis.inference import LLMEngine


class ExtractionError(Exception):
    """Raised when triple extraction fails."""

    pass


class ValidationError(Exception):
    """Raised when triple validation fails."""

    pass


EXTRACTION_PROMPT_TEMPLATE = """SYSTEM PROMPT:
You are a semantic extraction engine specialized in parsing narrative text into structured Object-Relation-Object (O-R-O) triplets. Extract all meaningful spatial, temporal, causal, and descriptive relationships from the provided narrative.

OUTPUT FORMAT:
Return a JSON array of triplets with the following structure:
{{
  "triples": [
    {{
      "subject": {{
        "entity_name": "<entity name>",
        "entity_type": "<location|structure|npc|item|faction|event|biome>",
        "properties": {{
          "size": "<tiny|small|medium|large|huge>",
          "age": "<ancient|old|mature|young|new>",
          "condition": "<pristine|good|fair|poor|ruined>"
        }}
      }},
      "relation": {{
        "action": "<relationship verb>",
        "relation_type": "<Spatial|Temporal|Causal|Descriptive|Relational|Attributive|Comparative|Compositional>",
        "directionality": "<unidirectional|bidirectional>",
        "strength": <0.0-1.0>
      }},
      "object": {{
        "entity_name": "<entity name>",
        "entity_type": "<location|structure|npc|item|faction|event|biome>",
        "properties": {{...}}
      }},
      "context": {{
        "location_name": "<location reference>",
        "conditions": [
          {{"type": "<weather|time|season|event>", "value": "<condition value>"}}
        ],
        "spatial_reference": {{
          "distance": "<adjacent|near|far|distant>",
          "direction": "<north|south|east|west|above|below>"
        }}
      }}
    }}
  ]
}}

EXTRACTION RULES:
1. Extract only explicit relationships stated in the text
2. Infer entity types from context when not explicitly stated
3. Assign confidence levels based on extraction certainty
4. Preserve all descriptive properties mentioned
5. Include spatial context when available
6. Mark inferred information with lower confidence scores

NARRATIVE TEXT:
{narrative_text}

RESPONSE:"""


class TripleExtractor:
    """O-R-O triple extraction pipeline with LLM-based extraction and validation."""

    def __init__(self, llm_engine: LLMEngine | None = None) -> None:
        self._llm_engine = llm_engine
        self._validation_errors: list[dict[str, Any]] = []

    def extract(self, narrative: str, source_id: UUID) -> list[Triple]:
        """Extract O-R-O triples from narrative text.

        Args:
            narrative: Raw narrative text to extract from
            source_id: UUID of source document

        Returns:
            List of validated Triple objects

        Raises:
            ExtractionError: If extraction pipeline fails
        """
        self._validation_errors = []

        preprocessed = self.preprocess(narrative)
        prompt = self.build_prompt(preprocessed)

        try:
            raw_response = self._call_llm(prompt)
            triple_dicts = self.parse_response(raw_response)
        except Exception as e:
            raise ExtractionError(f"Failed to extract triples: {e}") from e

        valid_triples: list[Triple] = []
        for triple_dict in triple_dicts:
            try:
                triple = self.validate_triple(triple_dict, source_id)
                valid_triples.append(triple)
            except ValidationError as e:
                self._validation_errors.append(
                    {
                        "triple": triple_dict,
                        "error": str(e),
                    }
                )

        return valid_triples

    def preprocess(self, text: str) -> str:
        """Clean and normalize narrative text for extraction.

        Args:
            text: Raw narrative text

        Returns:
            Preprocessed text ready for LLM extraction
        """
        text = re.sub(r"\s+", " ", text)
        text = text.strip()
        text = re.sub(r"^\s*[-*]\s*", "", text, flags=re.MULTILINE)
        return text

    def build_prompt(self, narrative: str) -> str:
        """Build LLM extraction prompt from narrative.

        Args:
            narrative: Preprocessed narrative text

        Returns:
            Complete prompt string for LLM
        """
        return EXTRACTION_PROMPT_TEMPLATE.format(narrative_text=narrative)

    def parse_response(self, response: str) -> list[dict[str, Any]]:
        """Parse LLM JSON response into triple dictionaries.

        Args:
            response: Raw LLM response string

        Returns:
            List of triple dictionaries

        Raises:
            ExtractionError: If JSON parsing fails
        """
        json_match = re.search(r"\{[\s\S]*\}", response)
        if not json_match:
            raise ExtractionError("No valid JSON found in LLM response")

        try:
            data = json.loads(json_match.group())
        except json.JSONDecodeError as e:
            raise ExtractionError(f"Invalid JSON in LLM response: {e}") from e

        if "triples" not in data:
            raise ExtractionError("Missing 'triples' key in LLM response")

        if not isinstance(data["triples"], list):
            raise ExtractionError("'triples' must be a list")

        return data["triples"]

    def validate_triple(self, triple: dict[str, Any], source_id: UUID) -> Triple:
        """Validate triple dictionary and convert to Triple model.

        Args:
            triple: Parsed triple dictionary
            source_id: Source document UUID

        Returns:
            Validated Triple model instance

        Raises:
            ValidationError: If validation fails
        """
        try:
            subject = self._validate_subject(triple.get("subject", {}))
            obj = self._validate_object(triple.get("object", {}))
            relation = self._validate_relation(triple.get("relation", {}))
            context = self._validate_context(triple.get("context"))
            confidence = self._validate_confidence(triple.get("confidence"))
            validation_status = self._validate_status(triple.get("validation_status"))

            return Triple(
                triple_id=uuid4(),
                subject=subject,
                relation=relation,
                object=obj,
                context=context,
                confidence=confidence,
                source_id=source_id,
                extraction_timestamp=datetime.now(timezone.utc),
                validation_status=validation_status,
            )
        except Exception as e:
            raise ValidationError(str(e)) from e

    def _validate_subject(self, entity: dict[str, Any]) -> Subject:
        """Validate subject entity fields.

        Implements TV-002, TV-003.
        """
        entity_name = entity.get("entity_name", "")
        if not entity_name or not entity_name.strip():
            raise ValidationError("subject.entity_name is empty (TV-002)")

        entity_type_str = entity.get("entity_type", "location")
        try:
            entity_type = EntityType(entity_type_str.lower())
        except ValueError:
            raise ValidationError(
                f"subject.entity_type '{entity_type_str}' is invalid (TV-003)"
            )

        properties = entity.get("properties", {})
        properties = self._validate_properties(properties)

        return Subject(
            entity_id=uuid4(),
            entity_name=entity_name[:128],
            entity_type=entity_type,
            properties=properties,
        )

    def _validate_object(self, entity: dict[str, Any]) -> Object:
        """Validate object entity fields.

        Implements TV-002, TV-007.
        """
        entity_name = entity.get("entity_name", "")
        if not entity_name or not entity_name.strip():
            raise ValidationError("object.entity_name is empty (TV-002)")

        entity_type_str = entity.get("entity_type", "location")
        try:
            entity_type = EntityType(entity_type_str.lower())
        except ValueError:
            raise ValidationError(
                f"object.entity_type '{entity_type_str}' is invalid (TV-007)"
            )

        properties = entity.get("properties", {})
        properties = self._validate_properties(properties)

        return Object(
            entity_id=uuid4(),
            entity_name=entity_name[:128],
            entity_type=entity_type,
            properties=properties,
        )

    def _validate_properties(self, properties: dict[str, Any]) -> dict[str, Any]:
        """Validate entity properties.

        Implements TV-012, TV-013, TV-014.
        """
        valid_props: dict[str, Any] = {}
        valid_sizes = {"tiny", "small", "medium", "large", "huge"}
        valid_ages = {"ancient", "old", "mature", "young", "new"}
        valid_conditions = {"pristine", "good", "fair", "poor", "ruined"}

        if "size" in properties:
            size = str(properties["size"]).lower()
            if size in valid_sizes:
                valid_props["size"] = size

        if "age" in properties:
            age = str(properties["age"]).lower()
            if age in valid_ages:
                valid_props["age"] = age

        if "condition" in properties:
            condition = str(properties["condition"]).lower()
            if condition in valid_conditions:
                valid_props["condition"] = condition

        if "material" in properties:
            valid_props["material"] = str(properties["material"])[:64]

        return valid_props

    def _validate_relation(self, relation: dict[str, Any]) -> Relation:
        """Validate relation fields.

        Implements TV-004, TV-005, TV-008, TV-015, TV-016.
        """
        action = relation.get("action", "")
        if not action or not str(action).strip():
            raise ValidationError("relation.action is empty (TV-004)")

        relation_type_str = relation.get("relation_type", "Spatial")
        try:
            relation_type = RelationType(relation_type_str)
        except ValueError:
            try:
                relation_type = RelationType(str(relation_type_str).capitalize())
            except ValueError:
                raise ValidationError(
                    f"relation.relation_type '{relation_type_str}' is invalid (TV-005)"
                )

        directionality_str = relation.get("directionality", "unidirectional")
        try:
            directionality = Directionality(str(directionality_str).lower())
        except ValueError:
            directionality = Directionality.UNIDIRECTIONAL

        strength = relation.get("strength", 0.5)
        if not isinstance(strength, (int, float)):
            strength = 0.5
        strength = max(0.0, min(1.0, float(strength)))

        return Relation(
            relation_id=uuid4(),
            relation_type=relation_type,
            action=str(action)[:64],
            directionality=directionality,
            strength=strength,
        )

    def _validate_context(self, context: dict[str, Any] | None) -> Context | None:
        """Validate context fields.

        Implements TV-011, TV-017, TV-018.
        """
        if context is None:
            return None

        location_name = context.get("location_name")
        time_period = context.get("time_period")

        conditions: list[dict[str, str]] = []
        raw_conditions = context.get("conditions", [])
        if isinstance(raw_conditions, list):
            valid_types = {"weather", "time", "season", "event"}
            for cond in raw_conditions[:10]:
                if isinstance(cond, dict):
                    cond_type = str(cond.get("type", ""))
                    cond_value = str(cond.get("value", ""))
                    if cond_type.lower() in valid_types and cond_value:
                        conditions.append(
                            {
                                "type": cond_type.lower(),
                                "value": cond_value[:64],
                            }
                        )

        spatial_ref = context.get("spatial_reference", {})
        valid_distances = {"adjacent", "near", "far", "distant"}
        valid_directions = {"north", "south", "east", "west", "above", "below"}

        distance: str | None = None
        direction: str | None = None
        if isinstance(spatial_ref, dict):
            dist_str = str(spatial_ref.get("distance", ""))
            if dist_str.lower() in valid_distances:
                distance = dist_str.lower()
            dir_str = str(spatial_ref.get("direction", ""))
            if dir_str.lower() in valid_directions:
                direction = dir_str.lower()

        return Context(
            time=str(time_period)[:64] if time_period else None,
            location=str(location_name)[:128] if location_name else None,
            conditions={
                "conditions": conditions,
                "spatial_reference": {
                    "distance": distance,
                    "direction": direction,
                },
            },
        )

    def _validate_confidence(self, confidence: Any) -> float:
        """Validate confidence field.

        Implements TV-006, TV-008.
        """
        if confidence is None:
            return 0.5
        if not isinstance(confidence, (int, float)):
            return 0.5
        return max(0.0, min(1.0, float(confidence)))

    def _validate_status(self, status: Any) -> ValidationStatus:
        """Validate validation_status field.

        Implements TV-009, TV-020.
        """
        if status is None:
            return ValidationStatus.PENDING
        if isinstance(status, ValidationStatus):
            return status
        if isinstance(status, str):
            try:
                return ValidationStatus(status.lower())
            except ValueError:
                return ValidationStatus.PENDING
        return ValidationStatus.PENDING

    def _call_llm(self, prompt: str) -> str:
        """Call LLM for extraction.

        Args:
            prompt: Complete extraction prompt

        Returns:
            Raw LLM response string
        """
        if self._llm_engine is None:
            return '{"triples": []}'

        from kernel_genesis.schemas import InferenceRequest

        request = InferenceRequest(
            prompt=prompt,
            max_tokens=2048,
            temperature=0.3,
            top_p=0.9,
            top_k=40,
            request_id=str(uuid4()),
        )

        try:
            response = self._llm_engine.generate(request)
            return response.generated_text
        except Exception:
            return '{"triples": []}'

    @property
    def validation_errors(self) -> list[dict[str, Any]]:
        """Return list of validation errors from last extraction."""
        return self._validation_errors.copy()
