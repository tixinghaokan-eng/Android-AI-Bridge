"""A local, allow-listed MacroDroid client. No listener, stored URL or arbitrary actions."""
import argparse
import getpass
import http.client
import json
from pathlib import Path
import re
import secrets
import sys
import time
import warnings

HOME = Path(__file__).resolve().parent
HOST = "trigger.macrodroid.com"
ACTION = "bili.dynamics.up"
PLAN = "打开哔哩哔哩，等待 5 秒，点动态，再上滑一次"
HOOK = re.compile(r"https://trigger\.macrodroid\.com/([a-zA-Z0-9_-]{8,100})/(Bili[a-f0-9]{16})")


def macro():
    doc = json.loads((HOME / "template.json").read_text(encoding="utf-8"))

    def renew(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key in ("m_GUID", "m_SIGUID"):
                    node[key] = -(1 + secrets.randbelow(2**52))
                else:
                    renew(value)
        elif isinstance(node, list):
            for item in node:
                renew(item)
    renew(doc)
    config = doc["macro"]
    config["lastEditedTimestamp"] = int(time.time() * 1000)
    config["m_triggerList"][0]["identifier"] = "Bili" + secrets.token_hex(8)
    return doc


def export(directory):
    doc = macro()
    ident = doc["macro"]["m_triggerList"][0]["identifier"]
    path = directory / ("Bili-" + ident[-6:] + ".macro")
    with path.open("x", encoding="utf-8") as stream:
        json.dump(doc, stream, ensure_ascii=False, separators=(",", ":"))
    return path


def validate(plan):
    if type(plan) is not dict or plan != {"action": ACTION}:
        raise ValueError("仅允许已声明的 B 站动作")
    return PLAN


def deliver(url, connection=http.client.HTTPSConnection):
    match = HOOK.fullmatch(url)
    if not match:
        raise ValueError("地址格式错误。请核对刚生成的宏所显示的 HTTPS Webhook。")
    # One request. Do not follow a redirect, send arbitrary query strings or retry.
    client = connection(HOST, timeout=12)
    try:
        client.request("GET", "/" + "/".join(match.groups()))
        response = client.getresponse()
        if not 200 <= response.status < 300:
            raise ValueError("服务未接受请求，HTTP " + str(response.status))
    finally:
        client.close()


def main():
    parser = argparse.ArgumentParser(description=PLAN)
    parser.add_argument("command", choices=("make", "preview", "send"), nargs="?")
    parser.add_argument("--plan", type=Path, help="本机 JSON 动作文件")
    args = parser.parse_args()
    choice = args.command or {"1": "make", "2": "preview", "3": "send"}.get(
        input("1 生成手机宏   2 预览动作   3 确认并发送\n输入序号 > ").strip())
    if choice == "make":
        print("已生成", export(HOME).name, "。传到自己的手机，在 MacroDroid 中导入并检查触发器。")
        return 0
    if choice not in ("preview", "send"):
        print("已取消。")
        return 1
    plan = {"action": ACTION}
    if args.plan:
        with args.plan.open("rb") as stream:
            raw = stream.read(1025)
        if len(raw) > 1024:
            raise ValueError("动作文件超过 1 KiB")
        try:
            plan = json.loads(raw)
        except (ValueError, RecursionError) as exc:
            raise ValueError("无法解析 JSON 动作") from exc
    print(validate(plan))
    if choice == "preview":
        print("仅预览，没有访问网络。")
        return 0
    if not sys.stdin.isatty() or input("请先解锁自己的手机并停在首页。输入 SEND 仅发送一次 > ") != "SEND":
        print("已取消。")
        return 1
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        url = getpass.getpass("粘贴宏里显示的完整地址（输入不会显示）> ").strip()
    deliver(url)
    print("服务已接受请求。请在手机核对界面，客户端收不到屏幕或完成回执。")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)
    except (OSError, http.client.HTTPException, getpass.GetPassWarning, KeyboardInterrupt, EOFError):
        print("操作未完成。请检查终端、文件权限或手机状态，网络中断时先核对是否已执行。", file=sys.stderr)
        sys.exit(3)
