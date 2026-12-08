"""Turns server/packet_app.js into server/packet_code.js, a plain text copy the Cloudflare function sends.
Run after every change to packet_app.js:  python server/build_packet_code.py
(Cloudflare rewrites function code when it bundles it, so the function sends this text copy instead.)"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def build() -> str:
    src = (HERE / "packet_app.js").read_text()
    assert src.count("export function packetApp(") == 1
    src = src.replace("export function packetApp(", "function packetApp(")
    return "/* Made by build_packet_code.py from packet_app.js. Do not edit. */\nexport const PACKET_CODE=" + json.dumps(src) + ";\n"


if __name__ == "__main__":
    (HERE / "packet_code.js").write_text(build())
