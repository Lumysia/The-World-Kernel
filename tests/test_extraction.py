# tests/test_extraction.py
# Unit tests for kernel_pcg.extraction.py

import pytest
from unittest.mock import MagicMock
from uuid import uuid4

from kernel_pcg.extraction import (
    TripleExtractor,
    ExtractionError,
    ValidationError,
)
from kernel_pcg.schemas import (
    Triple,
    Subject,
    Object,
    Relation,
    Context,
    ValidationStatus,
    EntityType,
    RelationType,
    Directionality,
)


class TestTripleExtractor:
    """Unit tests for TripleExtractor."""

    @pytest.fixture
    def extractor(self) -> TripleExtractor:
        """Fixture for TripleExtractor instance."""
        mock_llm = MagicMock()
        return TripleExtractor(llm_engine=mock_llm)

    @pytest.fixture
    def mock_narrative(self) -> str:
        """Mock narrative text."""
        return "The ancient castle is located near the river."

    @pytest.fixture
    def mock_llm_response(self) -> str:
        """Mock LLM response."""
        return """
        {
            "triples": [
                {
                    "subject": {
                        "entity_name": "castle",
                        "entity_type": "structure",
                        "properties": {
                            "size": "large",
                            "age": "ancient",
                            "condition": "pristine"
                        }
                    },
                    "relation": {
                        "action": "is located near",
                        "relation_type": "Spatial",
                        "directionality": "unidirectional",
                        "strength": 0.9
                    },
                    "object": {
                        "entity_name": "river",
                        "entity_type": "location",
                        "properties": {}
                    },
                    "context": {
                        "location_name": "forest",
                        "conditions": [
                            {"type": "weather", "value": "sunny"}
                        ],
                        "spatial_reference": {
                            "distance": "near",
                            "direction": "north"
                        }
                    }
                }
            ]
        }
        """

    def test_preprocess(self, extractor):
        """Test preprocess method."""
        raw_text = "  The castle is located near the river.  "
        processed_text = extractor.preprocess(raw_text)
        assert processed_text == "The castle is located near the river."

    def test_build_prompt(self, extractor, mock_narrative):
        """Test build_prompt method."""
        prompt = extractor.build_prompt(mock_narrative)
        assert "NARRATIVE TEXT:" in prompt
        assert mock_narrative in prompt

    def test_parse_response_valid(self, extractor, mock_llm_response):
        """Test parse_response with valid JSON response."""
        triples = extractor.parse_response(mock_llm_response)
        assert len(triples) == 1
        assert triples[0]["subject"]["entity_name"] == "castle"
        assert triples[0]["relation"]["action"] == "is located near"
        assert triples[0]["object"]["entity_name"] == "river"

    def test_parse_response_invalid(self, extractor):
        """Test parse_response with invalid JSON response."""
        invalid_response = "Invalid JSON"
        with pytest.raises(ExtractionError, match="No valid JSON found in LLM response"):
            extractor.parse_response(invalid_response)

    def test_extract_valid(self, extractor, mock_narrative, mock_llm_response):
        """Test extract method with valid narrative."""
        extractor._call_llm = MagicMock(return_value=mock_llm_response)
        source_id = uuid4()
        triples = extractor.extract(mock_narrative, source_id)

        assert len(triples) == 1
        assert isinstance(triples[0], Triple)
        assert triples[0].subject.entity_name == "castle"
        assert triples[0].relation.action == "is located near"
        assert triples[0].object.entity_name == "river"

    def test_extract_invalid(self, extractor):
        """Test extract method with invalid narrative."""
        extractor._call_llm = MagicMock(return_value="Invalid JSON")
        source_id = uuid4()

        with pytest.raises(ExtractionError, match="Failed to extract triples"):
            extractor.extract("Invalid narrative", source_id)

    def test_validate_triple_valid(self, extractor):
        """Test validate_triple with valid triple dictionary."""
        source_id = uuid4()
        triple_dict = {
            "subject": {
                "entity_name": "castle",
                "entity_type": "structure",
                "properties": {"size": "large", "age": "ancient"},
            },
            "relation": {
                "action": "is located near",
                "relation_type": "Spatial",
                "directionality": "unidirectional",
                "strength": 0.9,
            },
            "object": {
                "entity_name": "river",
                "entity_type": "location",
                "properties": {},
            },
            "context": {
                "location_name": "forest",
                "conditions": [{"type": "weather", "value": "sunny"}],
                "spatial_reference": {"distance": "near", "direction": "north"},
            },
            "confidence": 0.95,
            "validation_status": "valid",
        }

        triple = extractor.validate_triple(triple_dict, source_id)
        assert isinstance(triple, Triple)
        assert triple.subject.entity_name == "castle"
        assert triple.object.entity_name == "river"

    def test_validate_triple_invalid(self, extractor):
        """Test validate_triple with invalid triple dictionary."""
        source_id = uuid4()
        invalid_triple_dict = {
            "subject": {"entity_name": "", "entity_type": "structure"},
            "relation": {"action": "", "relation_type": "Spatial"},
            "object": {"entity_name": "river", "entity_type": "location"},
        }

        with pytest.raises(ValidationError, match="subject.entity_name is empty"):
            extractor.validate_triple(invalid_triple_dict, source_id)

    def test_validation_errors(self, extractor, mock_narrative):
        """Test validation errors are logged correctly."""
        extractor._call_llm = MagicMock(return_value='{"triples": [{}]}')
        source_id = uuid4()

        extractor.extract(mock_narrative, source_id)
        assert len(extractor.validation_errors) > 0