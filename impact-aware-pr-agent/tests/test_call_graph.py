from __future__ import annotations

from impact.call_graph_builder import build_call_graph, find_call_graph_for_entity
from schema import ChangedEntity


def test_top_level_call_graph_edge(tmp_path):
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

    edges = build_call_graph(tmp_path)

    assert any(
        edge.caller == "checkout"
        and edge.callee == "calculate_price"
        and edge.caller_file == "src/checkout.py"
        and edge.callee_file == "src/pricing.py"
        and edge.confidence == 1.0
        for edge in edges
    )


def test_changed_entity_finds_direct_caller(tmp_path):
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

    result = find_call_graph_for_entity(entity, tmp_path)

    assert [(edge.caller, edge.caller_file) for edge in result.callers] == [
        ("checkout", "src/checkout.py")
    ]


def test_changed_entity_finds_direct_callee(tmp_path):
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "pricing.py").write_text(
        "def apply_tax(amount):\n"
        "    return amount + 1\n"
        "\n"
        "def calculate_price(amount):\n"
        "    return apply_tax(amount)\n"
    )
    entity = ChangedEntity(
        name="calculate_price",
        entity_type="function",
        file_path="src/pricing.py",
        line_number=4,
        end_line_number=5,
    )

    result = find_call_graph_for_entity(entity, tmp_path)

    assert [(edge.caller, edge.callee, edge.callee_file) for edge in result.callees] == [
        ("calculate_price", "apply_tax", "src/pricing.py")
    ]


def test_method_call_graph_finds_method_caller(tmp_path):
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "services.py").write_text(
        "class PaymentService:\n"
        "    def calculate_price(self, amount):\n"
        "        return amount * 2\n"
        "\n"
        "class CheckoutService:\n"
        "    def checkout(self, amount):\n"
        "        payment = PaymentService()\n"
        "        return payment.calculate_price(amount)\n"
    )
    entity = ChangedEntity(
        name="PaymentService.calculate_price",
        entity_type="method",
        file_path="src/services.py",
        line_number=2,
        end_line_number=3,
    )

    result = find_call_graph_for_entity(entity, tmp_path)

    assert [(edge.caller, edge.callee, edge.confidence) for edge in result.callers] == [
        ("CheckoutService.checkout", "calculate_price", 1.0)
    ]


def test_self_method_call_resolves_to_current_class_method(tmp_path):
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "services.py").write_text(
        "class PaymentService:\n"
        "    def calculate_price(self, amount):\n"
        "        return self.apply_tax(amount)\n"
        "\n"
        "    def apply_tax(self, amount):\n"
        "        return amount + 1\n"
    )
    entity = ChangedEntity(
        name="PaymentService.calculate_price",
        entity_type="method",
        file_path="src/services.py",
        line_number=2,
        end_line_number=3,
    )

    result = find_call_graph_for_entity(entity, tmp_path)

    assert [(edge.caller, edge.callee, edge.callee_file) for edge in result.callees] == [
        ("PaymentService.calculate_price", "PaymentService.apply_tax", "src/services.py")
    ]
