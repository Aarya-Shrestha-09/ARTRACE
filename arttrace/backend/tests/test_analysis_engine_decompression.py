import pytest
from unittest.mock import patch
from PIL import Image
from analysis_engine.analyzer import _preprocess_image, analyze_artwork

def test_decompression_bomb_rejection():
    # Mock Image.open to simulate a decompression bomb
    with patch("PIL.Image.open") as mock_open:
        mock_open.side_effect = Image.DecompressionBombError("Image size (100000000 pixels) exceeds limit of 89478485 pixels, could be decompression bomb DOS attack.")

        with pytest.raises(ValueError) as excinfo:
            _preprocess_image("fake_path.png")

        assert "Image exceeds maximum allowed size" in str(excinfo.value)
        assert "decompression bomb DOS attack" in str(excinfo.value)

def test_analyze_artwork_catches_decompression_bomb():
    # analyzer catches all exceptions and returns a mock result
    with patch("PIL.Image.open") as mock_open:
        mock_open.side_effect = Image.DecompressionBombError("Image size exceeds limit")

        result = analyze_artwork("fake_path.png", "oil", "human")

        # Should return fallback result
        assert result["scores"]["overallAssessment"] == "mixed_or_uncertain"
        assert "[FALLBACK]" in result["explanation"]["summary"]
