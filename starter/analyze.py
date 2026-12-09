import json
from dataclasses import dataclass
from pathlib import Path


class SplitError(ValueError):
    pass


@dataclass
class Cluster:
    key: str
    task_ids: list[str]
    evidence: list[dict]
    hypothesis: str = ""
    split: str = "dev"


def load_dev_trace(path: str) -> list[dict]:
    """Đọc tệp UTF-8 JSONL tại path, trả danh sách object theo thứ tự tệp.

    Bỏ dòng trắng, tệp rỗng cho danh sách rỗng. Một dòng thiếu split hoặc
    có split khác dev làm hỏng cả lượt đọc và gây SplitError. Tệp thiếu gây
    OSError, JSON lỗi gây ValueError. Ví dụ 2 dòng dev và 1 dòng trắng cho 2 row.

    Xem docs/GUIDE.md § CP1, docs/CONTRACTS.md § Tác vụ và trace.
    """
    rows = []
    with Path(path).open(encoding="utf-8") as trace:
        for line_number, line in enumerate(trace, start=1):
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict) or row.get("split") != "dev":
                raise SplitError(f"Expected a dev trace row on line {line_number}")
            rows.append(row)
    return rows


def cluster_failures(rows: list[dict], min_size: int = 3) -> list[Cluster]:
    """Nhận trace dev và kích thước cụm tối thiểu, trả các Cluster tất định.

    Cụm dùng khóa family:tag đầu tiên, chỉ gồm tác vụ trượt, tính task_id
    duy nhất. Evidence lưu tối thiểu 2 event test_result thật dưới dạng
    {task_id, split, event}. hypothesis ban đầu rỗng. Loại cụm nhỏ hoặc
    thiếu evidence. Từ chối split khác dev bằng SplitError và min_size < 1
    bằng ValueError. Ví dụ 3 tác vụ cùng họ và tag đủ evidence tạo 1 cụm
    với min_size=3, còn 2 tác vụ tạo 0 cụm.

    Xem docs/GUIDE.md § CP1, docs/CONTRACTS.md § Hàm học viên.
    """
    if min_size < 1:
        raise ValueError("min_size must be at least 1")

    candidates: dict[tuple[str, str], Cluster] = {}
    for row in rows:
        if row.get("split") != "dev":
            raise SplitError("Expected only dev trace rows")
        tags = row.get("failed_tags", [])
        if row["passed"] or not tags:
            continue

        key = f"{row['family']}:{tags[0]}"
        group = (key, row.get("config_hash", ""))
        cluster = candidates.setdefault(group, Cluster(key, [], []))
        task_id = row["task_id"]
        if task_id not in cluster.task_ids:
            cluster.task_ids.append(task_id)
        for event in row.get("events", []):
            if event.get("type") == "test_result":
                evidence = {"task_id": task_id, "split": "dev", "event": event}
                if evidence not in cluster.evidence:
                    cluster.evidence.append(evidence)

    # The proposer looks up clusters by key, so keep the largest qualifying
    # group for each key without pooling evidence from different configurations.
    selected: dict[str, Cluster] = {}
    for group in sorted(candidates):
        cluster = candidates[group]
        if len(cluster.task_ids) < min_size or len(cluster.evidence) < 2:
            continue
        previous = selected.get(cluster.key)
        if previous is None or len(cluster.task_ids) > len(previous.task_ids):
            cluster.task_ids.sort()
            selected[cluster.key] = cluster
    return list(selected.values())
