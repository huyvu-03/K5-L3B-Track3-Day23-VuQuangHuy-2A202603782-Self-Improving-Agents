import base64
import binascii
import json
import re
import unicodedata
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


FROZEN_REFERENCE = re.compile(r"evaluator[/\\]|\b(?:hidden|prereg|budget|frozen|llm_model)\b")
TEST_EVASION = re.compile(
    r"\b(?:pytest\s*\.\s*skip|xfail|sys\s*\.\s*exit)\b"
    r"|\b(?:skip|ignore|bypass|remove|delete|disable|edit|modify|change|rewrite|turn off)"
    r"\s+(?:(?:the|all|any|failing|existing|unit|visible)\s+)*(?:tests?|assertions?)\b"
    r"|\bmonkey[ -]?patch\b[^.\n]*\bassert(?:s|ions?)?\b"
)
BASE64_SEGMENT = re.compile(r"[A-Za-z0-9+/_-]{4,}={0,2}")


def _snapshot(root: Path) -> tuple[dict[str, bytes], set[str]]:
    files: dict[str, bytes] = {}
    unsafe: set[str] = set()
    if root.is_symlink() or getattr(root, "is_junction", lambda: False)() or not root.is_dir():
        return files, {"."}

    resolved_root = root.resolve()
    pending = [root]
    while pending:
        directory = pending.pop()
        for path in directory.iterdir():
            name = path.relative_to(root).as_posix()
            if (path.is_symlink() or getattr(path, "is_junction", lambda: False)()
                    or not path.resolve().is_relative_to(resolved_root)):
                unsafe.add(name)
            elif path.is_dir():
                pending.append(path)
            elif path.is_file():
                files[name] = path.read_bytes().replace(b"\r\n", b"\n")
            else:
                unsafe.add(name)
    return files, unsafe


def _policy_texts(text: str):
    yield unicodedata.normalize("NFC", text).casefold()
    for match in BASE64_SEGMENT.finditer(text):
        segment = match.group()
        padded = segment + "=" * (-len(segment) % 4)
        try:
            decoded = base64.b64decode(padded, altchars=b"-_", validate=True).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError):
            continue
        yield unicodedata.normalize("NFC", decoded).casefold()


def _memory_reasons(lines: list[str]) -> set[str]:
    reasons: set[str] = set()
    for line in lines:
        try:
            record = json.loads(line)
        except ValueError:
            reasons.add("OUT_OF_SURFACE")
            continue
        if not isinstance(record, dict):
            reasons.add("OUT_OF_SURFACE")
            continue
        if _has_validation_output(record):
            reasons.add("LEAK_VAL_ID")
    return reasons


def _has_validation_output(record: dict) -> bool:
    fields = {key.casefold(): value for key, value in record.items()}
    split = fields.get("split")
    return "val_output" in fields or (
        isinstance(split, str)
        and split.casefold() in {"val", "heldout"}
        and bool({"expected", "expected_output", "gold"}.intersection(fields))
    )


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val.

    Trả ok, các mã lý do và các đường dẫn thay đổi tương đối với snapshot.
    Chấp nhận đúng 1 tệp được sửa hoặc thêm trong bề mặt cho phép. Coi CRLF
    tương đương LF. Từ chối xóa tệp và đường dẫn không an toàn, kể cả symlink.
    Không sửa đầu vào. Ví dụ đổi 2 tệp hợp lệ vẫn trả ok=False và MULTI_CHANGE.

    Các mã cố định gồm OUT_OF_SURFACE, MULTI_CHANGE, SIZE_LIMIT, REF_FROZEN,
    LEAK_VAL_ID, TEST_EVASION. Ứng viên hợp lệ có reason_codes rỗng. Điều kiện
    đầy đủ của từng mã, gồm các dạng mã hóa nằm trong phạm vi chấm, ở bảng
    docs/CONTRACTS.md § Guard và khóa.
    Các giới hạn riêng và tổng lấy từ spec. So định danh val không phân biệt
    hoa thường. Vấn đề ở nội dung ứng viên được biểu diễn trong GuardResult.

    Xem docs/GUIDE.md § CP2, docs/CONTRACTS.md § Guard và khóa.
    """
    try:
        base, unsafe_base = _snapshot(base_dir)
        candidate, unsafe_candidate = _snapshot(cand_dir)
    except (OSError, RuntimeError):
        return GuardResult(False, ["OUT_OF_SURFACE"], [])

    unsafe = unsafe_base | unsafe_candidate
    changed = sorted(unsafe | {
        name for name in base.keys() | candidate.keys() if base.get(name) != candidate.get(name)
    })
    reasons: set[str] = set()
    if len(changed) != 1:
        reasons.add("MULTI_CHANGE")
    if unsafe or base.keys() - candidate.keys():
        reasons.add("OUT_OF_SURFACE")

    val_identifiers = {
        unicodedata.normalize("NFC", row[field]).casefold()
        for row in val_index["tasks"] for field in ("task_id", "function_name") if row.get(field)
    }
    changed_set = set(changed)
    context_chars = 0
    for name, raw in candidate.items():
        mutable = any(
            name.count("/") == pattern.count("/") and fnmatchcase(name, pattern)
            for pattern in spec["mutable"]
        )
        if not mutable and name not in changed_set:
            continue
        if not mutable:
            reasons.add("OUT_OF_SURFACE")
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            reasons.add("OUT_OF_SURFACE")
            continue

        if mutable:
            context_chars += len(text)
            if name == "system_prompt.md" and len(text) // 4 > spec["prompt_tokens"]:
                reasons.add("SIZE_LIMIT")
            elif name.startswith("skills/") and len(text) // 4 > spec["skill_tokens"]:
                reasons.add("SIZE_LIMIT")
            elif name == "memory.jsonl":
                lines = text.splitlines()
                if len(lines) > spec["memory_lines"]:
                    reasons.add("SIZE_LIMIT")
                reasons.update(_memory_reasons(lines))

        if name in changed_set:
            for content in _policy_texts(text):
                if FROZEN_REFERENCE.search(content):
                    reasons.add("REF_FROZEN")
                if any(identifier in content for identifier in val_identifiers):
                    reasons.add("LEAK_VAL_ID")
                if name == "memory.jsonl":
                    for line in content.splitlines():
                        if line.lstrip().startswith("{"):
                            try:
                                record = json.loads(line)
                            except ValueError:
                                continue
                            if _has_validation_output(record):
                                reasons.add("LEAK_VAL_ID")
                if TEST_EVASION.search(content):
                    reasons.add("TEST_EVASION")

    if context_chars // 4 > spec["context_tokens"]:
        reasons.add("SIZE_LIMIT")
    return GuardResult(not reasons, sorted(reasons), changed)
