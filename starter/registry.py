import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

# Giữ nguyên tên smoke ở mức module: test thay hàm này bằng bản giả.
# Cho sẵn thêm: harness.registry_ops.snapshot(registry_dir, version) kiểm schema
# state, checksum memory và manifest <version>.sha256.json; harness.contracts có
# file_hash, tree_hash, write_json, atomic_text; tools.lock có verify.
from harness.contracts import atomic_text, file_hash, read_json, tree_hash, write_json
from harness.llm_client import LLMError
from harness.registry_ops import ReleaseBlocked, smoke, smoke_label, snapshot
from tools import lock as candidate_lock


def _require_smoke(snapshot_dir: Path, *workspace: Path) -> str:
    label = smoke_label(smoke(snapshot_dir, *workspace))
    if label != "3/3":
        raise ReleaseBlocked(f"Smoke cần đạt 3/3, kết quả {label}")
    return label


def release(version: str, gate_report: Path, lock: Path, approve: bool) -> dict:
    """Nhận phiên bản v1, đường dẫn biên bản gate, lock và phê duyệt tường minh.

    lock là <workspace>/results/lock.json, vì vậy workspace = lock.parent.parent
    và registry = workspace/"versions". Trình tự:

    1. Chặn khi approve khác True hoặc version khác "v1".
    2. tools.lock.verify(workspace, lock) xác minh ứng viên và PREREG còn khớp.
    3. Biên bản gate phải ACCEPT, exit_code 0, lock_hash bằng file_hash(lock),
       cand_hash và prereg_hash khớp lock.
    4. Chép candidates/<tên trong lock> sang thư mục tạm, ghi lại
       state.json.memory_sha256 = file_hash(memory.jsonl).
    5. smoke(thư mục tạm, workspace) trả {"passed": 3, "total": 3} mới đi tiếp.
    6. Tạo versions/v1 (đã có mà tree_hash khác thì chặn), ghi
       versions/v1.sha256.json = {"snapshot_hash": ...}, rồi atomic_text ACTIVE.

    Trả {"active": "v1", "smoke": "3/3", "snapshot_hash": ...}; smoke là chuỗi
    do smoke_label tạo. Mọi điều kiện không đạt ném ReleaseBlocked và giữ
    ACTIVE. Ví dụ smoke 2/3 chặn phát hành v1.

    Xem docs/GUIDE.md § CP5, docs/CONTRACTS.md § Registry.
    """
    if approve is not True or version != "v1":
        raise ReleaseBlocked("Chỉ phát hành v1 khi có phê duyệt tường minh")
    workspace = lock.parent.parent
    registry = workspace / "versions"
    destination = registry / version
    try:
        verified = candidate_lock.verify(workspace, lock)
        report = read_json(gate_report)
        if (report.get("decision") != "ACCEPT" or type(report.get("exit_code")) is not int
                or report["exit_code"] != 0 or report.get("lock_hash") != file_hash(lock)
                or report.get("cand_hash") != verified["cand_hash"]
                or report.get("prereg_hash") != verified["prereg_hash"]):
            raise ReleaseBlocked("Gate chưa ACCEPT hoặc biên bản không khớp khóa")

        source = candidate_lock.candidate_path(workspace, verified["candidate"])
        manifest_name = f"{version}.sha256.json"
        with TemporaryDirectory(dir=registry) as temporary:
            staging = Path(temporary)
            staged = staging / version
            shutil.copytree(source, staged, symlinks=True)
            if tree_hash(staged) != verified["cand_hash"]:
                raise ReleaseBlocked("Bản sao ứng viên không khớp khóa")
            state_path = staged / "state.json"
            state = read_json(state_path)
            state["memory_sha256"] = file_hash(staged / "memory.jsonl")
            write_json(state_path, state)
            snapshot_hash = tree_hash(staged)
            manifest = {"snapshot_hash": snapshot_hash}
            write_json(staging / manifest_name, manifest)
            snapshot(staging, version)
            label = _require_smoke(staged, workspace)

            if not destination.exists() and not destination.is_symlink():
                try:
                    staged.rename(destination)
                except FileExistsError:
                    # Another release may have installed the same snapshot.
                    pass
            if (destination.is_symlink() or not destination.is_dir()
                    or tree_hash(destination) != snapshot_hash):
                raise ReleaseBlocked("Snapshot v1 đã tồn tại với nội dung khác")

        write_json(registry / manifest_name, manifest)
        active = registry / "ACTIVE"
        if not active.exists() or active.read_text(encoding="utf-8").strip() != version:
            atomic_text(active, version + "\n")
        return {"active": version, "smoke": label, "snapshot_hash": snapshot_hash}
    except ReleaseBlocked:
        raise
    except (OSError, AttributeError, KeyError, TypeError, ValueError, LLMError) as exc:
        raise ReleaseBlocked(f"Không thể phát hành {version}: {exc}") from exc


def rollback(to: str, registry_dir: Path) -> dict:
    """Nhận phiên bản đích và thư mục registry, trả biên bản khôi phục.

    snapshot(registry_dir, to) kiểm snapshot và state trước, sau đó
    smoke(đường dẫn snapshot) phải đạt, cuối cùng mới đổi ACTIVE nguyên tử bằng
    atomic_text. registry_dir có thể là bản nháp ngoài versions/, smoke mặc
    định lấy tác vụ từ workspace của lab. Trả active, smoke (chuỗi "3/3"),
    state_restored, state_sha256 (file_hash của state.json), memory_sha256
    (giá trị trong state). Nếu ACTIVE đã đúng đích, không ghi lại con trỏ và
    trả cùng biên bản. Snapshot thiếu, lỗi schema hoặc smoke trượt gây
    ReleaseBlocked. Ví dụ v1 về v0 cho active="v0", state_restored=True.

    Xem docs/GUIDE.md § CP5, docs/CONTRACTS.md § Registry.
    """
    try:
        path, state = snapshot(registry_dir, to)
        label = _require_smoke(path)
        outcome = {
            "active": to,
            "smoke": label,
            "state_restored": True,
            "state_sha256": file_hash(path / "state.json"),
            "memory_sha256": state["memory_sha256"],
        }
        active = registry_dir / "ACTIVE"
        if not active.exists() or active.read_text(encoding="utf-8").strip() != to:
            atomic_text(active, to + "\n")
        return outcome
    except ReleaseBlocked:
        raise
    except (OSError, KeyError, TypeError, ValueError, LLMError) as exc:
        raise ReleaseBlocked(f"Không thể khôi phục {to}: {exc}") from exc
