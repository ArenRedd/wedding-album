import pytest

from wedding_album.cli import main
from wedding_album.config import AlbumConfig
from wedding_album.store import PLAN_FILE, read_json


@pytest.fixture(scope="module")
def demo_project(tmp_path_factory):
    root = tmp_path_factory.mktemp("album-e2e")
    source = root / "source"
    project = root / "project"

    import importlib

    mdd = importlib.import_module("scripts.make_demo_data")
    mdd.generate(source, seed=5, max_photos=24)

    assert main(["init", str(project), "--name", "E2E Test"]) == 0
    assert main(["ingest", str(project), str(source)]) == 0
    assert main(["analyze", str(project)]) == 0
    assert main(["select", str(project)]) == 0
    assert main(["design", str(project)]) == 0
    assert main(["render", str(project), "--formats", "jpg,pdf"]) == 0
    return project


def test_steps_produce_expected_outputs(demo_project):
    assert (demo_project / "analysis.json").exists()
    assert (demo_project / "selected.json").exists()
    assert (demo_project / "plan.json").exists()
    pages = sorted((demo_project / "album").glob("page-*.jpg"))
    assert 1 <= len(pages) <= 8
    assert (demo_project / "album" / "album.pdf").exists()
    assert (demo_project / "album" / "review" / "index.html").exists()
    assert (demo_project / "manifest.json").exists()


def test_pages_are_print_size(demo_project):
    from PIL import Image

    img = Image.open(next((demo_project / "album").glob("page-01.jpg")))
    assert img.size == (10800, 3600)
    assert img.info.get("dpi", (None,))[0] == 300


def test_slots_clear_of_spine(demo_project):
    plan = read_json(demo_project / PLAN_FILE)
    W = plan["meta"]["canvas"][0]
    cx = W // 2
    spine = AlbumConfig.load(demo_project).spine_half_px()
    for sp in plan["spreads"]:
        for s in sp["slots"]:
            x, y, w, h = s["rect"]
            assert (x + w) <= (cx - spine) or x >= (cx + spine)


def test_status_and_report(tmp_path, demo_project):
    assert main(["status", str(demo_project)]) == 0
    assert main(["report", str(demo_project)]) == 0
    assert (demo_project / "album" / "report.md").exists()
    assert main(["review", str(demo_project)]) == 0