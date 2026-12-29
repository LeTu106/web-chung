import stat

from app import auth, setup


def test_setup_writes_private_file_and_keeps_old_values(tmp_path, monkeypatch, capsys):
    path = tmp_path / ".env"
    answers = iter(["ngan", "mat-khau-dai", "mat-khau-dai", "", "", ""])
    monkeypatch.setattr(setup.getpass, "getpass", lambda *_: next(answers))
    setup.main(path)
    first = setup.read_env(path)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert first["DATA_MODE"] == "sample" and auth.check_password("mat-khau-dai", first["APP_PASSWORD_HASH"])

    answers = iter(["", "khoa$1", "bi=mat", ""])
    setup.main(path)
    second = setup.read_env(path)
    assert second["DATA_MODE"] == "live" and second["SSI_API_KEY"] == "khoa$1" and second["SSI_API_SECRET"] == "bi=mat"
    assert second["POSTGRES_PASSWORD"] == first["POSTGRES_PASSWORD"]
    assert "bi=mat" not in capsys.readouterr().out
