"""Hetzner deployment files (ADR 0022): only Caddy faces the VPN, nothing faces the internet."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from cri.cli import _parser as build_parser

ROOT = Path(__file__).resolve().parents[2]
DEPLOY = ROOT / "tools" / "deploy"
VPN_ADDRESS = "10.8.0.1"


def test_engine_api_listens_only_locally_by_default() -> None:
    args = build_parser().parse_args(["serve"])
    assert args.host == "127.0.0.1"


@pytest.mark.parametrize("unit", ["cri-api", "cri-web"])
def test_services_bind_loopback_only(unit: str) -> None:
    text = (DEPLOY / "systemd" / f"{unit}.service").read_text("utf-8")
    exec_start = next(line for line in text.splitlines() if line.startswith("ExecStart="))
    assert "127.0.0.1" in exec_start
    assert "0.0.0.0" not in text and VPN_ADDRESS not in text


def test_metabase_binds_loopback_only() -> None:
    start = (ROOT / "tools" / "metabase" / "start.sh").read_text("utf-8")
    assert "export MB_JETTY_HOST=127.0.0.1" in start


def test_caddy_binds_only_the_vpn_address() -> None:
    caddy = (DEPLOY / "Caddyfile").read_text("utf-8")
    sites = re.findall(r"^(http\S*) \{", caddy, flags=re.MULTILINE)
    assert sites, "no site in Caddyfile"
    assert all(site.startswith(f"http://{VPN_ADDRESS}:") for site in sites)
    assert caddy.count(f"bind {VPN_ADDRESS}") == len(sites)
    upstreams = re.findall(r"reverse_proxy (\S+)", caddy)
    assert upstreams and all(u.startswith("127.0.0.1:") for u in upstreams)


def test_services_need_the_encrypted_data_volume() -> None:
    for unit in ("cri-api", "cri-web", "cri-metabase", "cri-backup"):
        text = (DEPLOY / "systemd" / f"{unit}.service").read_text("utf-8")
        assert "RequiresMountsFor=/srv/cri" in text, unit


def test_example_config_holds_no_secret() -> None:
    env = (DEPLOY / "cri.env.example").read_text("utf-8")
    assert re.search(r"^ANTHROPIC_API_KEY=$", env, flags=re.MULTILINE)
    assert "sk-ant" not in env
    wg = (DEPLOY / "wg0.conf.example").read_text("utf-8")
    assert all(v.strip().startswith("<") for v in re.findall(r"Key = (.*)", wg))


@pytest.mark.parametrize("script", sorted(p.name for p in DEPLOY.glob("*.sh")))
def test_shell_scripts_parse(script: str) -> None:
    subprocess.run(["bash", "-n", str(DEPLOY / script)], check=True)
    if shutil.which("shellcheck"):
        subprocess.run(["shellcheck", str(DEPLOY / script)], check=True)
