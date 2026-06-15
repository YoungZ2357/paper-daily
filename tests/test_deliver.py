"""Deliver node: per-channel error isolation + status recording."""

from digest.nodes import make_deliver_node

STATE = {
    "run_date": "2026-06-15",
    "report_markdown": "# 论文日报\n\n正文",
    "report_plaintext": "论文日报\n正文",
}


class _Recorder:
    def __init__(self, fail=False):
        self.fail = fail
        self.received = None

    def send(self, **kwargs):
        self.received = kwargs
        if self.fail:
            raise RuntimeError("boom")


def test_one_channel_failure_does_not_block_other():
    ok, bad = _Recorder(), _Recorder(fail=True)
    node = make_deliver_node([("email", ok), ("ilink", bad)])
    out = node(dict(STATE))
    status = out["delivery_status"]
    assert status["email"] == "ok"
    assert status["ilink"].startswith("err:")
    # the healthy channel still received the digest
    assert ok.received["plaintext"] == STATE["report_plaintext"]


def test_attachment_path_is_provided_to_channels():
    ok = _Recorder()
    node = make_deliver_node([("email", ok)])
    node(dict(STATE))
    assert ok.received["attachment_path"].endswith("paper-daily-2026-06-15.md")


def test_no_channels_configured_is_not_an_error():
    node = make_deliver_node([])
    out = node(dict(STATE))
    assert out["delivery_status"] == {}
