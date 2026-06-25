from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GroundTruthCase:
    case_id: str
    description: str
    repo_dir: str
    changed_entity_name: str
    changed_entity_file: str
    true_callers: frozenset[tuple[str, int]]


GROUND_TRUTH_CASES: list[GroundTruthCase] = [
    GroundTruthCase(
        case_id="01_simple_same_file_call",
        description="foo() is called once by another function in the same file.",
        repo_dir="01_simple_same_file_call/repo",
        changed_entity_name="foo",
        changed_entity_file="main.py",
        true_callers=frozenset({("main.py", 6)}),
    ),
    GroundTruthCase(
        case_id="02_cross_file_import_call",
        description="module_b imports foo directly from module_a and calls it once.",
        repo_dir="02_cross_file_import_call/repo",
        changed_entity_name="foo",
        changed_entity_file="module_a.py",
        true_callers=frozenset({("module_b.py", 5)}),
    ),
    GroundTruthCase(
        case_id="03_module_qualified_call",
        description="module_b imports module_a and calls module_a.foo() once.",
        repo_dir="03_module_qualified_call/repo",
        changed_entity_name="foo",
        changed_entity_file="module_a.py",
        true_callers=frozenset({("module_b.py", 5)}),
    ),
    GroundTruthCase(
        case_id="04_aliased_import_call",
        description="module_b imports module_a as ma and calls ma.foo() once.",
        repo_dir="04_aliased_import_call/repo",
        changed_entity_name="foo",
        changed_entity_file="module_a.py",
        true_callers=frozenset({("module_b.py", 5)}),
    ),
    GroundTruthCase(
        case_id="05_self_method_call",
        description="Service.run calls self.foo() inside the same class.",
        repo_dir="05_self_method_call/repo",
        changed_entity_name="Service.foo",
        changed_entity_file="service.py",
        true_callers=frozenset({("service.py", 6)}),
    ),
    GroundTruthCase(
        case_id="06_instance_method_call",
        description="consumer.py instantiates Service and calls service.foo().",
        repo_dir="06_instance_method_call/repo",
        changed_entity_name="Service.foo",
        changed_entity_file="service.py",
        true_callers=frozenset({("consumer.py", 6)}),
    ),
    GroundTruthCase(
        case_id="07_inherited_method_call",
        description="Child inherits Parent.foo, and consumer.py calls child.foo().",
        repo_dir="07_inherited_method_call/repo",
        changed_entity_name="Parent.foo",
        changed_entity_file="parent.py",
        true_callers=frozenset({("consumer.py", 6)}),
    ),
    GroundTruthCase(
        case_id="08_name_shadowing_false_positive",
        description="real_module.foo has one true caller; unrelated_module.foo is a shadowing trap.",
        repo_dir="08_name_shadowing_false_positive/repo",
        changed_entity_name="foo",
        changed_entity_file="real_module.py",
        true_callers=frozenset({("real_module.py", 6)}),
    ),
    GroundTruthCase(
        case_id="09_comment_string_false_positive",
        description="foo has one true call plus comment/string/docstring traps mentioning foo.",
        repo_dir="09_comment_string_false_positive/repo",
        changed_entity_name="foo",
        changed_entity_file="module_a.py",
        true_callers=frozenset({("module_b.py", 10)}),
    ),
    GroundTruthCase(
        case_id="10_substring_name_false_positive",
        description="foo has one true call; foo_helper() is a substring-name trap.",
        repo_dir="10_substring_name_false_positive/repo",
        changed_entity_name="foo",
        changed_entity_file="module_a.py",
        true_callers=frozenset({("module_b.py", 5)}),
    ),
]
