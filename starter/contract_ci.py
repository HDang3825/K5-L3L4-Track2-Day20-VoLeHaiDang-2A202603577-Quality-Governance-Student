from typing import Literal

from lib.contracts import (contract_columns, contract_primary_key, enum, fixture_valid, logical_type,
                           migration_matches, valid_contract, version)
from lib.types import Approval, Change, CiResult, Contract, Migration, Ownership


def classify_changes(base: Contract, proposed: Contract) -> list[Change]:
    """Nhận hợp đồng ODCS base và candidate đã đọc.
    Trả danh sách Change có trường, dạng thay đổi và mức tương thích.
    Đổi tên được biểu diễn bằng hai thay đổi. Xét cả enum, khóa chính và mô tả.
    Đổi status thành order_status từ 1.4.0 lên 1.5.0 tạo 2 thay đổi phá tương thích.
    kind thuộc REMOVE, ADD, TYPE, REQUIRED, ENUM, DESCRIPTION, CLASSIFICATION, PRIMARY_KEY.
    classification là BREAKING hoặc COMPATIBLE theo docs/CONTRACT_RULES.md.
    Phần cột mất và cột thêm đã cấp sẵn. Cần bổ sung cột chung và khóa chính.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s32–s44, Ch6 s59–s66 và s95.
    """
    old, new = contract_columns(base), contract_columns(proposed)
    changes = []
    for field in sorted(old.keys() - new.keys()):
        changes.append(Change(field, "REMOVE", "BREAKING", old[field]))
    for field in sorted(new.keys() - old.keys()):
        classification = "BREAKING" if new[field].get("required") else "COMPATIBLE"
        changes.append(Change(field, "ADD", classification, after=new[field]))
    for field in sorted(old.keys() & new.keys()):
        o_col, n_col = old[field], new[field]
        o_type, n_type = logical_type(o_col), logical_type(n_col)
        if o_type != n_type:
            cls = "COMPATIBLE" if (o_type in ("int", "integer") and n_type == "bigint") else "BREAKING"
            changes.append(Change(field, "TYPE", cls, o_type, n_type))
        o_req, n_req = bool(o_col.get("required")), bool(n_col.get("required"))
        if o_req != n_req:
            cls = "BREAKING" if n_req else "COMPATIBLE"
            changes.append(Change(field, "REQUIRED", cls, o_req, n_req))
        o_enum, n_enum = enum(o_col), enum(n_col)
        if o_enum != n_enum:
            cls = "COMPATIBLE" if (o_enum is not None and n_enum is not None and set(o_enum).issubset(n_enum)) else "BREAKING"
            changes.append(Change(field, "ENUM", cls, o_enum, n_enum))
        o_desc, n_desc = o_col.get("description"), n_col.get("description")
        if o_desc != n_desc:
            changes.append(Change(field, "DESCRIPTION", "COMPATIBLE", o_desc, n_desc))
        o_cls, n_cls = o_col.get("classification"), n_col.get("classification")
        if o_cls != n_cls:
            changes.append(Change(field, "CLASSIFICATION", "COMPATIBLE", o_cls, n_cls))
    o_pk, n_pk = contract_primary_key(base), contract_primary_key(proposed)
    if o_pk != n_pk:
        changes.append(Change("primary_key", "PRIMARY_KEY", "BREAKING", o_pk, n_pk))
    return changes


def required_bump(changes: list[Change]) -> Literal["major", "minor", "patch"]:
    """Nhận danh sách Change từ phép so hợp đồng.
    Trả major, minor hoặc patch tối thiểu theo thay đổi nghiêm trọng nhất.
    Danh sách rỗng có mức tối thiểu patch.
    Thêm 1 cột optional và sửa 1 mô tả yêu cầu minor, ví dụ 1.4.0 lên 1.5.0.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s32–s44, Ch6 s59–s66 và s95.
    """
    if not changes:
        return "patch"
    if any(c.classification == "BREAKING" for c in changes):
        return "major"
    if any(c.kind != "DESCRIPTION" for c in changes):
        return "minor"
    return "patch"


def contract_gate(base: Contract, proposed: Contract, migration: Migration | None,
                  trusted_approvals: list[Approval], ownership: Ownership,
                  rows: list[dict[str, object]]) -> CiResult:
    """Nhận base, candidate, migration tùy chọn, registry phê duyệt tin cậy, ownership và các hàng fixture.
    Trả CiResult(decision, reason, fixture_check, changes). decision là PASS hoặc BLOCK.
    reason theo bảng "Thứ tự quyết định" trong docs/CONTRACT_RULES.md. Hai reason khi PASS là
    COMPATIBLE_CHANGE (không tăng major) và MIGRATION_VERIFIED (tăng major).
    fixture_check là SKIPPED khi chưa chạy fixture, PASS hoặc FAIL khi đã chạy.
    version(contract) trả bộ số (major, minor, patch). migration_matches và fixture_valid
    được cấp sẵn trong lib/contracts.py.
    Kiểm hình dạng và phiên bản trước khi kiểm phê duyệt, migration và fixture. Fixture rỗng không xác nhận migration.
    Đổi cột ở 1.5.0 bị BLOCK. Candidate 2.0.0 cần đủ phê duyệt khớp digest và fixture đạt.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s32–s44, Ch6 s59–s66 và s95.
    """
    if (not valid_contract(base) or not valid_contract(proposed)
            or base.document["id"] != proposed.document["id"]):
        return CiResult("BLOCK", "INVALID_CONTRACT")
    changes = classify_changes(base, proposed)
    req = required_bump(changes)
    v_base, v_prop = version(base), version(proposed)
    is_major = v_prop[0] > v_base[0]
    if req == "major" and not is_major:
        return CiResult("BLOCK", "BREAKING_REQUIRES_MAJOR", "SKIPPED", changes)
    if req == "minor":
        actual_bump_ok = is_major or (v_prop[0] == v_base[0] and v_prop[1] > v_base[1])
    elif req == "patch":
        actual_bump_ok = v_prop > v_base
    else:
        actual_bump_ok = is_major
    if not actual_bump_ok:
        return CiResult("BLOCK", "VERSION_BUMP_TOO_SMALL", "SKIPPED", changes)
    if not is_major:
        return CiResult("PASS", "COMPATIBLE_CHANGE", "SKIPPED", changes)
    prop_ver_str = proposed.document["version"]
    approved_consumers = {
        a.consumer_id for a in trusted_approvals
        if a.to_version == prop_ver_str
        and a.candidate_sha256 == proposed.sha256
    }
    if not set(ownership.required_consumers).issubset(approved_consumers):
        return CiResult("BLOCK", "MISSING_CONSUMER_APPROVAL", "SKIPPED", changes)
    if not migration_matches(base, proposed, migration):
        return CiResult("BLOCK", "MIGRATION_MISMATCH", "SKIPPED", changes)
    if not rows or not fixture_valid(proposed, rows, migration):
        return CiResult("BLOCK", "FIXTURE_FAILED", "FAIL", changes)
    return CiResult("PASS", "MIGRATION_VERIFIED", "PASS", changes)
