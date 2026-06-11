"""
Utilities for cleaning and validating LLM-generated Python code.
"""
from __future__ import annotations

from typing import Any, Dict, List, Tuple


ZERO_WIDTH_CHARS = {
    "\u200b": "zero width space",
    "\u200c": "zero width non-joiner",
    "\u200d": "zero width joiner",
    "\ufeff": "byte order mark",
}

FULLWIDTH_OPERATOR_CHARS = set("（）［］｛｝＋－＊／＝＜＞，；：＃“”‘’")

REQUIRED_RESULT_SNIPPETS = [
    "STRUCTURE_RESULT_JSON:",
    "node_displacements",
    "support_reactions",
    "stiffness_checks",
]
FORCE_RESULT_SNIPPETS = ["member_forces", "element_end_forces"]


def clean_code_block(text: str) -> str:
    """Extract Python code from a possible Markdown code block."""
    code = text or ""
    if "```python" in code:
        code_start = code.find("```python") + 9
        code_end = code.find("```", code_start)
        code = code[code_start:] if code_end == -1 else code[code_start:code_end]
    elif "```" in code:
        code_start = code.find("```") + 3
        code_end = code.find("```", code_start)
        code = code[code_start:] if code_end == -1 else code[code_start:code_end]

    return code.replace("\r\n", "\n").replace("\r", "\n").strip()


def validate_generated_code(raw_code: str) -> Tuple[str, Dict[str, Any]]:
    """
    Clean and validate generated Python code before execution.

    Zero-width characters are removed because they are invisible and usually
    accidental. Full-width operators/brackets fail validation because replacing
    them automatically can change Python semantics.
    """
    errors: List[str] = []
    warnings: List[str] = []
    checks: Dict[str, bool] = {}

    code = clean_code_block(raw_code)
    checks["markdown_removed"] = "```" not in code

    removed = [name for char, name in ZERO_WIDTH_CHARS.items() if char in code]
    if removed:
        for char in ZERO_WIDTH_CHARS:
            code = code.replace(char, "")
        warnings.append("已移除不可见控制字符: " + ", ".join(sorted(set(removed))))
    checks["zero_width_free"] = not removed

    fullwidth_found = sorted({char for char in code if char in FULLWIDTH_OPERATOR_CHARS})
    checks["fullwidth_operator_free"] = not fullwidth_found
    if fullwidth_found:
        errors.append("代码包含异常全角符号: " + " ".join(fullwidth_found))

    checks["mixed_indent_free"] = True
    for line_no, line in enumerate(code.splitlines(), start=1):
        indent = line[: len(line) - len(line.lstrip(" \t"))]
        if " " in indent and "\t" in indent:
            checks["mixed_indent_free"] = False
            errors.append(f"第 {line_no} 行存在空格和Tab混合缩进")
            break

    try:
        compile(code, "<generated>", "exec")
        checks["syntax_valid"] = True
    except SyntaxError as exc:
        checks["syntax_valid"] = False
        errors.append(f"Python语法错误: 第 {exc.lineno} 行，{exc.msg}")

    missing_snippets = [snippet for snippet in REQUIRED_RESULT_SNIPPETS if snippet not in code]
    if "STRUCTURE_RESULT_JSON:" in missing_snippets and "TRUSS_RESULT_JSON:" in code:
        missing_snippets.remove("STRUCTURE_RESULT_JSON:")
    force_output_present = any(snippet in code for snippet in FORCE_RESULT_SNIPPETS)
    if not force_output_present:
        missing_snippets.append("member_forces 或 element_end_forces")
    checks["required_result_output"] = not missing_snippets
    if missing_snippets:
        errors.append("缺少结构化验证输出片段: " + ", ".join(missing_snippets))

    error_type = None
    if errors:
        error_type = "syntax_error" if not checks.get("syntax_valid", False) else "generated_code_invalid"
        if checks.get("syntax_valid", False) and "STRUCTURE_RESULT_JSON:" in missing_snippets:
            error_type = "missing_json_output"

    return code, {
        "passed": not errors,
        "error_type": error_type,
        "errors": errors,
        "warnings": warnings,
        "checks": checks,
        "feedback": "；".join(errors) if errors else "生成代码静态检查通过",
    }
