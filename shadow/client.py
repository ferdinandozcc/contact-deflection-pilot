"""One TOML file per client, in clients/. A bad file stops the run; it is never guessed.

It holds where the day's tickets come from, the languages, who reviews, when the support day starts, and the success
and stop criteria agreed before the first ticket is read. No secrets, and no field about an individual support agent:
the pilot is judged, not the people who answer tickets.
"""
from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

CLIENTS = Path(__file__).resolve().parent.parent / "clients"
REQUIRED = ("name", "timezone", "day_starts", "reviewer_role", "inbox", "languages", "success", "stop")
FORBIDDEN = ("agent_name", "per_agent", "per_person", "individual")
SECRETS = ("token", "password", "secret", "api_key")


class ClientConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Client:
    name: str
    timezone: str
    day_starts: str
    reviewer_role: str
    inbox: str
    languages: tuple[str, ...]
    success: dict
    stop: dict

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)


def _keys(d: dict, prefix: str = ""):
    for k, v in d.items():
        yield f"{prefix}{k}"
        if isinstance(v, dict):
            yield from _keys(v, f"{prefix}{k}.")


def parse(raw: dict) -> Client:
    missing = [k for k in REQUIRED if k not in raw]
    if missing:
        raise ClientConfigError(f"missing: {', '.join(missing)}")
    keys = list(_keys(raw))
    if bad := [k for k in keys if any(f in k.lower() for f in FORBIDDEN)]:
        raise ClientConfigError(f"no fields about individual support agents: {', '.join(bad)}")
    if bad := [k for k in keys if any(s in k.lower() for s in SECRETS)]:
        raise ClientConfigError(f"secrets go in repository secrets, not in the client file: {', '.join(bad)}")
    hh, _, mm = str(raw["day_starts"]).partition(":")
    if not (hh.isdigit() and mm.isdigit() and int(hh) < 24 and int(mm) < 60):
        raise ClientConfigError(f"day_starts must be HH:MM, got {raw['day_starts']!r}")
    ZoneInfo(raw["timezone"])
    if raw["stop"].get("unsafe_drafts", 1) != 1:
        raise ClientConfigError("stop.unsafe_drafts must be 1: one unsafe draft stops the run")
    return Client(raw["name"], raw["timezone"], str(raw["day_starts"]), raw["reviewer_role"], raw["inbox"],
                  tuple(raw["languages"]), dict(raw["success"]), dict(raw["stop"]))


def load(name: str, folder: Path = CLIENTS) -> Client:
    with (folder / f"{name}.toml").open("rb") as f:
        return parse(tomllib.load(f))
