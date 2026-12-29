"""Projects on disk: save, version, duplicate, and the conflict check that
stops two open tabs from quietly overwriting each other.
"""

from __future__ import annotations

import json

import pytest

from figwright import scene as S
from figwright import store
from figwright.config import projects_dir


def test_a_new_project_gets_an_id_and_shows_up_in_the_list(tiny_scene):
    p = store.create_project("My figure", tiny_scene)
    assert len(p["id"]) == 16 and p["name"] == "My figure"
    assert [x["id"] for x in store.list_projects()] == [p["id"]]


def test_an_empty_name_still_gets_something_readable(tiny_scene):
    p = store.create_project("   ", tiny_scene)
    assert p["name"].strip()


def test_loading_gives_the_scene_back(tiny_scene):
    p = store.create_project("x", tiny_scene)
    loaded = store.load_project(p["id"])
    assert S.scene_hash(loaded["scene"]) == S.scene_hash(tiny_scene)


def test_a_missing_project_raises_a_clear_error():
    with pytest.raises(store.StoreError):
        store.load_project("0" * 16)


@pytest.mark.parametrize("pid", ["../../etc/passwd", "nope", "", "A" * 16, "../" * 4 + "x"])
def test_an_id_that_is_not_an_id_is_refused(pid):
    with pytest.raises(store.StoreError):
        store.load_project(pid)


def test_saving_bumps_the_revision(tiny_scene):
    p = store.create_project("x", tiny_scene)
    first = store.load_project(p["id"])["rev"]
    tiny_scene["nodes"][0]["text"] = "Changed"
    after = store.save_project(p["id"], tiny_scene)
    assert after["rev"] == first + 1
    assert store.load_project(p["id"])["scene"]["nodes"][0]["text"] == "Changed"


def test_saving_against_a_stale_revision_is_refused(tiny_scene):
    p = store.create_project("x", tiny_scene)
    store.save_project(p["id"], tiny_scene)  # someone else saved first
    with pytest.raises(store.StoreError) as err:
        store.save_project(p["id"], tiny_scene, base_rev=0)
    assert err.value.code == "conflict"
    assert "saved somewhere else" in str(err.value)


def test_renaming_does_not_touch_the_scene(tiny_scene):
    p = store.create_project("old", tiny_scene)
    store.save_project(p["id"], name="new")
    got = store.load_project(p["id"])
    assert got["name"] == "new" and got["scene"]["nodes"]


def test_snapshots_are_listed_newest_first_and_can_be_loaded(tiny_scene):
    p = store.create_project("x", tiny_scene)
    store.save_project(p["id"], tiny_scene, snapshot=True, label="before the rewrite")
    tiny_scene["nodes"][0]["text"] = "Second"
    store.save_project(p["id"], tiny_scene, snapshot=True, label="after")
    versions = store.list_versions(p["id"])
    assert len(versions) >= 2 and versions[0]["label"] == "after"
    assert [v["index"] for v in versions] == [1, 0]
    old = store.load_version(p["id"], 0)
    assert old["scene"]["nodes"][0]["text"] == "Input"


def test_duplicating_makes_an_independent_copy(tiny_scene):
    p = store.create_project("x", tiny_scene)
    copy = store.duplicate_project(p["id"])
    assert copy["id"] != p["id"]
    store.save_project(copy["id"], S.new_scene())
    assert store.load_project(p["id"])["scene"]["nodes"]  # the original is untouched


def test_deleting_removes_it_from_the_list(tiny_scene):
    p = store.create_project("x", tiny_scene)
    store.delete_project(p["id"])
    assert store.list_projects() == []
    with pytest.raises(store.StoreError):
        store.load_project(p["id"])


def test_a_corrupt_project_file_does_not_break_the_list(tiny_scene):
    store.create_project("good", tiny_scene)
    (projects_dir() / ("b" * 16 + ".json")).write_text("{ not json", "utf-8")
    assert [p["name"] for p in store.list_projects()] == ["good"]


def test_structurally_invalid_project_is_skipped(tiny_scene):
    good = store.create_project("good", tiny_scene)
    bad = store.create_project("bad", tiny_scene)
    path = projects_dir() / f"{bad['id']}.json"
    path.write_text(json.dumps({**bad, "scene": tiny_scene, "rev": "corrupt"}), encoding="utf-8")
    assert store.list_projects() == [good]
    with pytest.raises(store.StoreError) as err:
        store.load_project(bad["id"])
    assert err.value.code == "damaged"


def test_legacy_version_id_survives_pruning(monkeypatch, tiny_scene):
    monkeypatch.setattr(store, "MAX_VERSIONS", 2)
    pid = store.create_project("test", tiny_scene)["id"]
    path = projects_dir() / f"{pid}.versions.json"
    path.write_text(json.dumps([
        {"rev": 1, "label": "pruned", "scene": tiny_scene},
        {"rev": 1, "label": "kept", "scene": tiny_scene},
    ]), encoding="utf-8")
    kept, pruned = store.list_versions(pid)
    store.snapshot_project(pid, "new")
    assert store.load_version(pid, kept["index"], kept["version_id"])["label"] == "kept"
    with pytest.raises(store.StoreError) as err:
        store.load_version(pid, pruned["index"], pruned["version_id"])
    assert err.value.code == "not_found"


def test_the_project_file_is_json_we_can_read_by_hand(tiny_scene):
    p = store.create_project("x", tiny_scene)
    raw = json.loads((projects_dir() / f"{p['id']}.json").read_text("utf-8"))
    assert raw["name"] == "x" and raw["scene"]["nodes"]


def test_an_oversized_figure_is_refused_with_a_useful_message(tiny_scene):
    p = store.create_project("x", tiny_scene)
    huge = dict(tiny_scene, nodes=[dict(tiny_scene["nodes"][0], type="image",
                                        href="data:image/png;base64," + "A" * (61 * 1024 * 1024))])
    with pytest.raises(store.StoreError) as err:
        store.save_project(p["id"], huge, snapshot=True)
    assert err.value.code == "too_large"
    assert not store.list_versions(p["id"])


def test_list_projects_uses_warm_index_without_reading_project_files(monkeypatch, tiny_scene):
    p1 = store.create_project("First", tiny_scene)
    p2 = store.create_project("Second", tiny_scene)
    assert (projects_dir() / "index.json").is_file()

    def fail_read(pid: str):
        raise AssertionError(f"_read_project should not be called on warm index (pid={pid})")

    monkeypatch.setattr(store, "_read_project", fail_read)
    # Warm in-memory cache
    listed = store.list_projects()
    assert {p["id"] for p in listed} == {p1["id"], p2["id"]}
    # Cold in-memory cache (reads index.json from disk, still zero project JSON reads)
    store._INDEX_CACHE = None
    listed_cold = store.list_projects()
    assert listed_cold == listed
    assert set(listed_cold[0].keys()) == {"id", "name", "kind", "created", "updated", "rev", "width", "height", "nodes"}


def test_list_projects_rereads_only_modified_file_when_mtime_or_size_changes(monkeypatch, tiny_scene):
    import os

    p1 = store.create_project("Unchanged", tiny_scene)
    p2 = store.create_project("WillEdit", tiny_scene)

    # Modify p2 on disk (size change)
    p2_path = projects_dir() / f"{p2['id']}.json"
    doc = json.loads(p2_path.read_text("utf-8"))
    doc["name"] = "Edited On Disk"
    p2_path.write_text(json.dumps(doc), encoding="utf-8")

    read_pids: list[str] = []
    real_read = store._read_project

    def tracked_read(pid: str):
        read_pids.append(pid)
        return real_read(pid)

    monkeypatch.setattr(store, "_read_project", tracked_read)
    listed = store.list_projects()
    assert read_pids == [p2["id"]]
    assert next(p for p in listed if p["id"] == p2["id"])["name"] == "Edited On Disk"
    assert next(p for p in listed if p["id"] == p1["id"])["name"] == "Unchanged"

    # Modify p1 mtime_ns only (same size)
    read_pids.clear()
    p1_path = projects_dir() / f"{p1['id']}.json"
    st = p1_path.stat()
    os.utime(p1_path, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))
    store.list_projects()
    assert read_pids == [p1["id"]]


def test_corrupt_index_rebuilds_cleanly(tiny_scene):
    p = store.create_project("Good", tiny_scene)
    idx_path = projects_dir() / "index.json"
    idx_path.write_text("{ corrupt json", encoding="utf-8")
    store._INDEX_CACHE = None
    listed = store.list_projects()
    assert listed == [p]
    rebuilt = json.loads(idx_path.read_text("utf-8"))
    assert p["id"] in rebuilt


def test_delete_project_removes_index_and_thumbnail(tiny_scene):
    p = store.create_project("Temp", tiny_scene)
    idx_path = projects_dir() / "index.json"
    thumb_path = projects_dir() / "thumbs" / f"{p['id']}.svg"
    assert thumb_path.is_file()
    assert p["id"] in json.loads(idx_path.read_text("utf-8"))

    store.delete_project(p["id"])
    assert not thumb_path.exists()
    assert p["id"] not in json.loads(idx_path.read_text("utf-8"))


def test_externally_deleted_project_is_pruned_from_index(tiny_scene):
    p1 = store.create_project("Keep", tiny_scene)
    p2 = store.create_project("RemoveExternally", tiny_scene)
    (projects_dir() / f"{p2['id']}.json").unlink()
    listed = store.list_projects()
    assert [p["id"] for p in listed] == [p1["id"]]
    idx = json.loads((projects_dir() / "index.json").read_text("utf-8"))
    assert p1["id"] in idx and p2["id"] not in idx


def test_get_thumbnail_uses_cache_and_rebuilds_on_miss(monkeypatch, tiny_scene):
    p = store.create_project("ThumbTest", tiny_scene)
    real_read = store._read_project
    real_render = store.render_svg

    monkeypatch.setattr(store, "_read_project", lambda pid: (_ for _ in ()).throw(AssertionError("should not parse JSON")))
    monkeypatch.setattr(store, "render_svg", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("should not re-render SVG")))
    svg_bytes, etag, rev = store.get_thumbnail(p["id"])
    assert svg_bytes is not None and b"<svg" in svg_bytes
    assert etag.startswith('"') and etag.endswith('"')
    assert rev == p["rev"]
    not_mod, etag2, rev2 = store.get_thumbnail(p["id"], if_none_match=etag)
    assert not_mod is None and etag2 == etag and rev2 == rev

    # Delete cached thumb -> rebuilds automatically
    monkeypatch.setattr(store, "_read_project", real_read)
    monkeypatch.setattr(store, "render_svg", real_render)
    (projects_dir() / "thumbs" / f"{p['id']}.svg").unlink()
    rebuilt_bytes, rebuilt_etag, _ = store.get_thumbnail(p["id"])
    assert rebuilt_bytes == svg_bytes and rebuilt_etag == etag
    assert (projects_dir() / "thumbs" / f"{p['id']}.svg").is_file()


def test_a_figure_is_saved_although_another_program_holds_the_list(monkeypatch, tiny_scene):
    """A virus scanner may hold index.json or a thumbnail. Both can be made again, the figure cannot."""
    replace, held = store.os.replace, []

    def blocked(tmp, path):
        if path.name == "index.json" or path.parent.name == "thumbs":
            held.append(path.name)
            raise PermissionError(13, "in use")
        replace(tmp, path)

    monkeypatch.setattr("figwright.config.time.sleep", lambda _s: None)
    monkeypatch.setattr(store.os, "replace", blocked)
    pid = store.create_project("First", tiny_scene)["id"]
    changed = {**tiny_scene, "title": "Changed"}
    assert store.save_project(pid, changed, base_rev=1)["rev"] == 2
    assert [p["rev"] for p in store.list_projects()] == [2]
    assert "index.json" in held and len(set(held)) > 1

    monkeypatch.setattr(store.os, "replace", replace)
    svg, _etag, rev = store.get_thumbnail(pid)
    assert rev == 2 and svg.startswith(b"<svg")
    assert [p["rev"] for p in store.list_projects()] == [2]


def test_a_file_held_for_a_moment_is_only_a_delay(monkeypatch, tiny_scene):
    replace, tries = store.os.replace, []

    def busy_once(tmp, path):
        tries.append(path.name)
        if len(tries) == 1:
            raise PermissionError(13, "in use")
        replace(tmp, path)

    monkeypatch.setattr("figwright.config.time.sleep", lambda _s: None)
    monkeypatch.setattr(store.os, "replace", busy_once)
    pid = store.create_project("First", tiny_scene)["id"]
    assert tries[:2] == [f"{pid}.json"] * 2 and store.load_project(pid)["rev"] == 1


@pytest.mark.parametrize("raw", ['[{"scene":', '{"not": "a list"}', '"text"', "null"])
def test_damaged_versions_file_fails_closed_and_is_preserved(tiny_scene, raw):
    pid = store.create_project("KeepHistory", tiny_scene)["id"]
    vpath = projects_dir() / f"{pid}.versions.json"
    vpath.write_text(raw, encoding="utf-8")

    for op in (
        lambda: store.snapshot_project(pid, "new"),
        lambda: store.save_project(pid, {**tiny_scene, "title": "Edited"}, snapshot=True),
        lambda: store.list_versions(pid),
        lambda: store.load_version(pid, 0),
    ):
        with pytest.raises(store.StoreError) as err:
            op()
        assert err.value.code == "damaged"
        assert vpath.read_text(encoding="utf-8") == raw

    assert store.load_project(pid)["rev"] == 1
    assert store.save_project(pid, {**tiny_scene, "title": "NoSnap"}, snapshot=False)["rev"] == 2
    assert vpath.read_text(encoding="utf-8") == raw


def test_unreadable_versions_file_fails_closed_without_overwriting(monkeypatch, tiny_scene):
    pid = store.create_project("LockedHistory", tiny_scene)["id"]
    store.snapshot_project(pid, "v1")
    vpath = projects_dir() / f"{pid}.versions.json"
    original = vpath.read_text(encoding="utf-8")
    real_read_text = store.Path.read_text

    def fail_versions(self, *args, **kwargs):
        if self == vpath:
            raise OSError("disk read failed")
        return real_read_text(self, *args, **kwargs)

    monkeypatch.setattr(store.Path, "read_text", fail_versions)
    for op in (
        lambda: store.snapshot_project(pid, "v2"),
        lambda: store.save_project(pid, tiny_scene, snapshot=True),
        lambda: store.list_versions(pid),
        lambda: store.load_version(pid, 0),
    ):
        with pytest.raises(store.StoreError) as err:
            op()
        assert err.value.code == "damaged"

    monkeypatch.setattr(store.Path, "read_text", real_read_text)
    assert vpath.read_text(encoding="utf-8") == original


def test_missing_versions_file_initializes_cleanly(tiny_scene):
    pid = store.create_project("FreshHistory", tiny_scene)["id"]
    vpath = projects_dir() / f"{pid}.versions.json"
    assert not vpath.exists()
    assert store.list_versions(pid) == []
    versions = store.snapshot_project(pid, "first")
    assert len(versions) == 1 and versions[0]["label"] == "first"
    assert vpath.is_file()
