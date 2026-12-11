import os
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.servers.subscription.fetch import USER_AGENTS, parse_subscription_body

FIELDS = ("protocol", "network", "security", "flow")


def describe_body(text: str) -> str:
    head = text.lstrip()[:1]
    if head in "[{":
        return "JSON"
    if "://" in text[:200]:
        return "link list"
    return "base64 or other"


def main(url: str) -> None:
    for ua in USER_AGENTS:
        print(f"\n=== User-Agent: {ua}")
        resp = requests.get(url, headers={"User-Agent": ua, "Accept": "*/*"}, timeout=15)
        text = resp.text.strip()
        print(f"HTTP {resp.status_code}, {len(text)} bytes, body looks like: {describe_body(text) if text else 'empty'}")
        if not text:
            continue
        servers, fmt = parse_subscription_body(text)
        print(f"recognised format: {fmt or 'NONE'}, servers: {len(servers)}")
        for s in servers:
            values = "  ".join(f"{k}={s.get(k) or '-'}" for k in FIELDS)
            print(f"  {s['remark'][:34]:<34} {values}  {s['address']}:{s['port']}")


if __name__ == "__main__":
    main(sys.argv[1])
