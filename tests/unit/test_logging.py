import json
import logging

from netrix.app.logging_setup import configure_logging


def test_logs_are_json_lines_with_extra_fields(tmp_path):
    path = configure_logging(tmp_path)
    logging.getLogger("netrix.test").info("hello", extra={"device": "R1"})
    for handler in logging.getLogger("netrix").handlers:
        handler.flush()
    record = json.loads(path.read_text(encoding="utf-8").splitlines()[-1])
    assert record["message"] == "hello"
    assert record["device"] == "R1"
    assert record["level"] == "INFO"
