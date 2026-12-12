import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from warnings_store import WarningStore  # noqa: E402


def make_store(tmp_path):
    return WarningStore(tmp_path / "w.db")


def test_add_returns_running_count(tmp_path):
    s = make_store(tmp_path)
    assert s.add(1, 10, 99, "spam") == 1
    assert s.add(1, 10, 99, "spam again") == 2


def test_counts_are_per_member_and_per_server(tmp_path):
    s = make_store(tmp_path)
    s.add(1, 10, 99, "a")
    assert s.add(1, 11, 99, "b") == 1
    assert s.add(2, 10, 99, "c") == 1


def test_list_is_newest_first(tmp_path):
    s = make_store(tmp_path)
    s.add(1, 10, 99, "first")
    s.add(1, 10, 99, "second")
    rows = s.list(1, 10)
    assert [r[2] for r in rows] == ["second", "first"]


def test_remove_only_works_in_the_same_server(tmp_path):
    s = make_store(tmp_path)
    s.add(1, 10, 99, "x")
    warning_id = s.list(1, 10)[0][0]
    assert s.remove(2, warning_id) is False
    assert s.remove(1, warning_id) is True
    assert s.list(1, 10) == []


def test_clear_removes_all_for_member(tmp_path):
    s = make_store(tmp_path)
    s.add(1, 10, 99, "a")
    s.add(1, 10, 99, "b")
    s.add(1, 11, 99, "c")
    assert s.clear(1, 10) == 2
    assert len(s.list(1, 11)) == 1
