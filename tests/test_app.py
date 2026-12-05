import pytest

pytest.importorskip("dash")

from rera_guardian.app import create_app  # noqa: E402
from rera_guardian.data import write_dir  # noqa: E402
from rera_guardian.synthetic import generate  # noqa: E402


def test_app_builds(tmp_path):
    write_dir(generate(seed=1).tables(), tmp_path)
    app = create_app(tmp_path)
    assert app.layout is not None
