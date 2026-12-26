import pytest

from ai_mcp_gateway import main


def test_main(capsys: pytest.CaptureFixture[str]) -> None:
    main()

    captured = capsys.readouterr()
    assert captured.out == "Hello from ai-mcp-gateway!\n"
