import warnings
import pytest
warnings.filterwarnings("ignore")
from tef import config, cadparts, cadexport


@pytest.fixture(scope="module")
def lib():
    l = cadparts.Lib(config.get("A"))
    l.build()
    return l


def test_all_solids_valid_and_positive(lib):
    for p in lib.parts:
        assert p.shape.isValid(), p.name
        assert abs(p.shape.Volume()) > 1.0, p.name


def test_every_option_has_parts(lib):
    for slot, ops in cadparts.SLOTS.items():
        for o in ops:
            assert any(p.slot == slot and p.opt == o for p in lib.parts), (slot, o)


def test_defaults_resolve(lib):
    cfg = cadexport.active(lib.parts, cadexport.DEFAULTS["A"])
    assert 100 <= len(cfg) <= 160
    assert all(0 <= p.stage < len(cadparts.STAGES) for p in cfg)


def test_mirror_pairs_equal_volume(lib):
    by = {p.name: p for p in lib.parts}
    for n, p in by.items():
        if n.endswith(" RH"):
            q = by[n[:-3] + " LH"]
            assert abs(p.shape.Volume() - q.shape.Volume()) < 1e-6 * abs(p.shape.Volume()) + 1e-3, n


def test_mass_positive_and_plausible(lib):
    cfg = cadexport.active(lib.parts, cadexport.DEFAULTS["A"])
    m = sum(cadexport.props(p)["mass"] for p in cfg)
    assert 8000 < m < 16000
