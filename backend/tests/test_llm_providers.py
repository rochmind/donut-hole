"""Tests for LLM providers."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock


class TestOllamaProvider:
    """Tests for Ollama LLM provider."""

    @pytest.mark.asyncio
    async def test_parse_json_response_valid(self):
        """Test parsing valid JSON from Ollama response."""
        from app.llm.ollama import OllamaProvider

        provider = OllamaProvider(base_url="http://localhost:11434", model="llama2")

        # Valid JSON response from Ollama
        content = """
        {
            "category": "AD_TRACKING",
            "confidence": 85,
            "reasoning": "This domain serves ads"
        }
        """

        result = provider._parse_response(content)

        assert result["category"] == "AD_TRACKING"
        assert result["confidence"] == 85
        assert result["reasoning"] == "This domain serves ads"

    @pytest.mark.asyncio
    async def test_parse_json_response_with_extra_data(self):
        """Test parsing JSON with extra data after valid JSON (the bug case)."""
        from app.llm.ollama import OllamaProvider

        provider = OllamaProvider(base_url="http://localhost:11434", model="llama2")

        # This is the problematic case - extra data after JSON
        content = """
        {
            "category": "AD_TRACKING",
            "confidence": 85,
            "reasoning": "This domain serves ads"
        }
        Extra data: line 2 column 1 (char 92)
        """

        result = provider._parse_response(content)

        assert result["category"] == "AD_TRACKING"
        assert result["confidence"] == 85
        assert result["reasoning"] == "This domain serves ads"

    @pytest.mark.asyncio
    async def test_parse_json_response_invalid(self):
        """Test parsing invalid JSON raises appropriate error."""
        from app.llm.ollama import OllamaProvider

        provider = OllamaProvider(base_url="http://localhost:11434", model="llama2")

        # Invalid JSON
        content = "This is not JSON at all"

        with pytest.raises(ValueError, match="Failed to parse LLM response"):
            provider._parse_response(content)

    @pytest.mark.asyncio
    async def test_classify_domain_success(self):
        """Test successful domain classification via Ollama."""
        from app.llm.ollama import OllamaProvider

        provider = OllamaProvider(base_url="http://localhost:11434", model="llama2")

        mock_response_data = {
            "response": '{"category": "AD_TRACKING", "confidence": 85, "reasoning": "Test reasoning"}'
        }

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json = lambda: mock_response_data
        mock_response.raise_for_status = MagicMock()

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
            mock_post.return_value = mock_response

            result = await provider.classify("test-ads.example.com")

            assert result.category == "AD_TRACKING"
            assert result.confidence == 85
            assert result.provider == "ollama"
