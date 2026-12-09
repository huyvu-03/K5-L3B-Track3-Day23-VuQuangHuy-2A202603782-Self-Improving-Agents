# Cho sẵn: TraceRow.from_dict (harness/contracts.py) kiểm schema, kiểu và token
# của một dòng trace. paired_bootstrap_ci (harness/stats.py) cố định cách lấy mẫu.
from math import comb

from harness.contracts import TraceRow
from harness.stats import paired_bootstrap_ci


class EvidenceError(ValueError):
    pass


def check_integrity(base: list[dict], cand: list[dict], lock: dict) -> None:
    """Nhận hai trace val và khóa tương ứng, trả None khi bằng chứng hợp lệ.

    lock có tasks (map task_id sang sha256, protected, family), lock_hash,
    base_hash, cand_hash, evaluator_hash, budget_hash. Mọi vi phạm sau, và mọi
    dòng làm TraceRow.from_dict ném lỗi, đều gây EvidenceError:

    1. Mỗi nhánh có đúng tập task_id của lock, không thiếu, trùng hoặc thừa.
    2. split là "val", version là "v0" ở base và "v1" ở cand.
    3. config_hash bằng base_hash hoặc cand_hash theo nhánh; task_hash, family,
       protected khớp mục tác vụ; evaluator_hash, budget_hash, lock_hash khớp.
    4. usage.call_ids là list gồm 1 đến 3 phần tử khác nhau.
    5. Cả hai nhánh cùng một bộ (mode, model, seed, run_id).
    6. pair_order: sắp task_id, cặp thứ i (từ 0) dùng hai số 2i và 2i+1. i chẵn
       thì v0 nhận 2i, i lẻ thì v1 nhận 2i. Ví dụ task a: v0=0, v1=1; task b:
       v1=2, v0=3.

    Ví dụ 39 trong 40 task_id là lỗi, CLI ghi ERROR và thoát 2.

    Xem docs/GUIDE.md § CP4, docs/CONTRACTS.md § Bằng chứng gate.
    """
    try:
        tasks = lock["tasks"]
        if not isinstance(tasks, dict) or not tasks:
            raise EvidenceError("Khóa thiếu danh sách tác vụ val")
        positions = {task_id: index for index, task_id in enumerate(sorted(tasks))}
        shared_run = None
        for rows, version, config_key, branch in (
            (base, "v0", "base_hash", 0),
            (cand, "v1", "cand_hash", 1),
        ):
            seen = set()
            for row in rows:
                trace = TraceRow.from_dict(row)
                task_id = trace.task_id
                if not isinstance(task_id, str) or task_id not in tasks or task_id in seen:
                    raise EvidenceError(f"{version}: task_id thừa, trùng hoặc không hợp lệ: {task_id!r}")
                seen.add(task_id)
                task = tasks[task_id]
                metadata = (
                    (trace.split, "val"),
                    (trace.version, version),
                    (trace.config_hash, lock[config_key]),
                    (trace.task_hash, task["sha256"]),
                    (trace.family, task["family"]),
                    (trace.protected, task["protected"]),
                    (trace.evaluator_hash, lock["evaluator_hash"]),
                    (trace.budget_hash, lock["budget_hash"]),
                    (trace.lock_hash, lock["lock_hash"]),
                )
                if any(actual != expected for actual, expected in metadata):
                    raise EvidenceError(f"{version}: metadata không khớp khóa cho {task_id}")

                call_ids = trace.usage.get("call_ids")
                if (not isinstance(call_ids, list) or not 1 <= len(call_ids) <= 3
                        or not all(isinstance(call_id, str) and call_id.strip() for call_id in call_ids)
                        or len(set(call_ids)) != len(call_ids)):
                    raise EvidenceError(f"{version}: call_ids không hợp lệ cho {task_id}")

                if not all(isinstance(value, str) and value.strip() for value in (trace.model, trace.run_id)):
                    raise EvidenceError(f"{version}: model hoặc run_id không hợp lệ cho {task_id}")
                run = (trace.mode, trace.model, trace.seed, trace.run_id)
                if shared_run is None:
                    shared_run = run
                elif run != shared_run:
                    raise EvidenceError(f"{version}: mode, model, seed hoặc run_id khác lượt ghép cặp")

                index = positions[task_id]
                expected_order = 2 * index + ((index + branch) % 2)
                if type(trace.pair_order) is not int or trace.pair_order != expected_order:
                    raise EvidenceError(f"{version}: pair_order sai cho {task_id}")
            if seen != tasks.keys():
                raise EvidenceError(f"{version}: thiếu {len(tasks.keys() - seen)} tác vụ val đã khóa")
    except EvidenceError:
        raise
    except (ValueError, KeyError, TypeError) as exc:
        raise EvidenceError(f"Trace hoặc khóa không đúng hợp đồng: {exc}") from exc


def paired_table(base, cand, protected: set[str]) -> dict:
    """Nhận hai trace đã kiểm và tập ID protected, trả bảng kết quả ghép cặp.

    Khóa kết quả gồm n11, b, c, n00, c_protected và flips. Ghép theo task_id
    dù thứ tự list khác nhau. Không có cặp đổi kết quả thì flips rỗng.
    Ví dụ 2 cặp từ trượt thành đạt và 1 cặp protected từ đạt thành trượt
    cho b=2, c=1, c_protected=1. Bằng chứng lỗi thuộc check_integrity.

    Xem docs/STATS.md § Bảng ghép cặp.
    """
    after = {row["task_id"]: row for row in cand}
    table = {"n11": 0, "b": 0, "c": 0, "n00": 0, "c_protected": 0, "flips": []}
    for before in sorted(base, key=lambda row: row["task_id"]):
        task_id = before["task_id"]
        candidate = after[task_id]
        if before["passed"] == candidate["passed"]:
            table["n11" if before["passed"] else "n00"] += 1
            continue
        direction = "b" if candidate["passed"] else "c"
        is_protected = task_id in protected
        table[direction] += 1
        if direction == "c" and is_protected:
            table["c_protected"] += 1
        table["flips"].append({
            "task_id": task_id, "family": before["family"],
            "direction": direction, "protected": is_protected,
        })
    return table


def mcnemar_exact(b: int, c: int) -> float:
    """Nhận số nguyên không âm b, c và trả xác suất McNemar exact hai phía.

    Giá trị nằm trong [0, 1]. Không có cặp bất đồng thì p=1. Đầu vào ngoài
    miền gây ValueError. Ví dụ b=10, c=4 cho p xấp xỉ 0,1796.

    Xem docs/STATS.md § McNemar exact.
    """
    if any(type(count) is not int or count < 0 for count in (b, c)):
        raise ValueError("b và c phải là số nguyên không âm")
    discordant = b + c
    tail = sum(comb(discordant, i) for i in range(min(b, c) + 1))
    return min(1.0, 2 * tail / (1 << discordant))


def decide(stats: dict, prereg: dict) -> tuple[str, list[str]]:
    """Nhận thống kê val hợp lệ và ngưỡng khóa, trả quyết định cùng lý do.

    ACCEPT khi thỏa mọi ngưỡng gate, danh sách lý do khi đó rỗng hoặc chứa
    ghi chú. REJECT trả đúng một chuỗi tiếng Việt cho mỗi ngưỡng bị vi phạm,
    chỉ áp alpha nếu require_significance bật. Giá trị bằng
    ngưỡng được chấp nhận. Ví dụ gain=3 với min_net_gain=4 cho REJECT,
    CLI thoát 1. EvidenceError và ERROR thuộc bước kiểm bằng chứng.

    Xem docs/BENCHMARK.md § Ngưỡng, docs/CONTRACTS.md § Bằng chứng gate.
    """
    gain = stats["b"] - stats["c"]
    reasons = []
    if gain < prereg["min_net_gain"]:
        reasons.append(f"Tăng ròng {gain} < {prereg['min_net_gain']} (min_net_gain)")
    upper_bounds = (
        ("c", "max_broken", "Số tác vụ hồi quy"),
        ("c_protected", "max_protected_broken", "Số tác vụ protected hồi quy"),
        ("critical", "max_critical", "Số lỗi critical"),
        ("token_increase_pct", "max_token_increase_pct", "Mức tăng token (%)"),
    )
    for stat, threshold, label in upper_bounds:
        if stats[stat] > prereg[threshold]:
            reasons.append(f"{label} {stats[stat]:g} > {prereg[threshold]:g} ({threshold})")
    if prereg["require_significance"] and stats["p_value"] > prereg["alpha"]:
        reasons.append(f"p-value {stats['p_value']:g} > {prereg['alpha']:g} (alpha)")
    return ("REJECT" if reasons else "ACCEPT"), reasons
