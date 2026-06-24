from __future__ import annotations

import asyncio

import pytest

from impact.reference_finder import find_references, find_references_async
from schema import ChangedEntity


@pytest.mark.skipif(
    not hasattr(asyncio, "to_thread"),
    reason="asyncio.to_thread requires Python 3.9 or later",
)
def test_find_references_async_matches_synchronous_result(tmp_path):
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "pricing.py").write_text(
        "def calculate_price(amount):\n"
        "    return amount * 2\n"
    )
    (src_dir / "checkout.py").write_text(
        "from src.pricing import calculate_price\n"
        "\n"
        "def checkout(amount):\n"
        "    return calculate_price(amount)\n"
    )
    entity = ChangedEntity(
        name="calculate_price",
        entity_type="function",
        file_path="src/pricing.py",
        line_number=1,
        end_line_number=2,
    )

    expected = find_references(entity, tmp_path)
    actual = asyncio.run(find_references_async(entity, tmp_path))

    assert actual == expected
