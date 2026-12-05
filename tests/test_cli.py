from rera_guardian.cli import main


def test_renewal_over_cap_exit_code(capsys):
    assert main(["renewal", "--current", "80000", "--index-average", "100000", "--proposed", "90000"]) == 2
    assert "Over the cap by AED 6,000" in capsys.readouterr().out


def test_renewal_within_cap(capsys):
    assert main(["renewal", "--current", "70000", "--index-average", "100000", "--proposed", "77000"]) == 0
    assert "Within the cap" in capsys.readouterr().out


def test_renewal_invalid_input(capsys):
    assert main(["renewal", "--current", "0", "--index-average", "100000"]) == 1
    assert "error" in capsys.readouterr().err


def test_generate_then_analyze(tmp_path, capsys):
    assert main(["generate", "--out", str(tmp_path / "data")]) == 0
    assert (
        main(["analyze", str(tmp_path / "data"), "--out", str(tmp_path / "reports"), "--db", str(tmp_path / "x.db")])
        == 0
    )
    out = capsys.readouterr().out
    assert "Renewals proposed above the cap" in out
    assert (tmp_path / "reports" / "renewal_checks.csv").exists()
    assert (tmp_path / "x.db").exists()


def test_analyze_missing_folder(tmp_path, capsys):
    assert main(["analyze", str(tmp_path / "nope")]) == 1
