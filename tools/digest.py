#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AI 自媒体选题清单 —— 单文件版，只依赖 Python 标准库。

用法：
    python3 digest.py            # 打印清单
    python3 digest.py --mail     # 打印清单 + 发邮件（需要 MAIL_PASS 环境变量）
"""

import json
import os
import re
import smtplib
import sys
import urllib.request
from datetime import datetime
from email.header import Header
from email.mime.text import MIMEText

API = "https://newsnow.busiyi.world/api/s?id={}&latest"

SOURCES = [
    ("douyin", "抖音"),
    ("toutiao", "今日头条"),
    ("baidu", "百度热搜"),
    ("weibo", "微博"),
    ("zhihu", "知乎"),
    ("bilibili-hot-search", "B站"),
    ("thepaper", "澎湃"),
]

# 分组正则。改选题方向只需要改这里。
# 每组第三个数是该组最多显示几条；想把某组座位让给别的组，就调小它。
GROUPS = [
    ("AI 大模型",
     r"(?<![a-zA-Z])ai(?![a-zA-Z])|大模型|deepseek|深度求索|豆包|即梦|可灵|通义|千问|kimi|文心|混元|智谱|glm|minimax|chatgpt|openai|claude|gemini|gpt|sora", 4),
    ("AI 做内容",
     r"ai\s*写作|ai写作|ai\s*绘画|ai绘画|ai\s*视频|ai视频|数字人|ai\s*配音|智能体|提示词|扣子|coze|剪映|runway|midjourney", 6),
    ("平台与流量",
     r"(抖音|视频号|小红书|公众号|快手|b站|bilibili|平台).{0,14}(限流|封号|违规|新规|规则|算法|整改|处罚|治理)"
     r"|(限流|封号|禁言|下架).{0,10}(账号|博主|创作者|直播间)", 6),
    ("变现与副业",
     r"自媒体|副业|变现|涨粉|直播带货|私域|知识付费|接单", 6),
    ("内容创作",
     r"爆款|选题|脚本|口播|剪辑|涨粉|起号|流量密码", 6),
    ("AI 与就业",
     r"(ai|人工智能|大模型).{0,12}(失业|替代|裁员|抢饭碗|岗位)|(裁员|失业).{0,12}(ai|人工智能)", 6),
]

# 全局过滤：命中就不出现
BLOCK = re.compile(r"震惊|彩票|星座|生肖运势|绯闻|出轨")

DEFAULT_MAX = 6


def fetch(pid, timeout=15):
    req = urllib.request.Request(
        API.format(pid),
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8", "ignore"))
    return data.get("items") or []


def build():
    rows = []          # (title, platform_name, url)
    seen = set()
    ok, fail = [], []

    for pid, name in SOURCES:
        try:
            items = fetch(pid)
            ok.append(name)
        except Exception as exc:                      # noqa: BLE001
            fail.append(f"{name}({type(exc).__name__})")
            continue
        for it in items:
            title = (it.get("title") or "").strip()
            url = it.get("url") or it.get("mobileUrl") or ""
            if not title or title in seen:
                continue
            seen.add(title)
            rows.append((title, name, url))

    buckets = []
    used = set()
    for gname, pat, cap in GROUPS:
        rx = re.compile(pat, re.I)
        hits = [r for r in rows if r[0] not in used and rx.search(r[0]) and not BLOCK.search(r[0])]
        # 同一条只归入第一个命中的分组
        taken = hits[:cap]
        for r in taken:
            used.add(r[0])
        if taken:
            buckets.append((gname, taken))

    total = sum(len(b[1]) for b in buckets)
    now = datetime.now()

    lines = []
    lines.append(f"【AI 自媒体选题清单】{now:%Y-%m-%d}")
    lines.append(f"抓取 {len(ok)}/{len(SOURCES)} 个平台、{len(rows)} 条热榜，筛出 {total} 条")
    if fail:
        lines.append(f"（抓取失败：{', '.join(fail)}）")
    lines.append("")

    for gname, items in buckets:
        lines.append(f"■ {gname}（{len(items)}）")
        for i, (title, plat, url) in enumerate(items, 1):
            lines.append(f"{i}. {title}　— {plat}")
            if url:
                lines.append(f"   {url}")
        lines.append("")

    if not buckets:
        lines.append("今天没有命中关键词的热点。可以考虑放宽 digest.py 里的分组正则。")

    return "\n".join(lines), len(ok), len(rows), total, fail


def send_mail(text):
    user = os.environ.get("MAIL_USER", "")
    pwd = os.environ.get("MAIL_PASS", "")
    to = os.environ.get("MAIL_TO", user)
    if not (user and pwd):
        print("[mail] 未配置 MAIL_USER / MAIL_PASS，跳过发信")
        return False
    host = "smtp." + user.split("@")[-1]
    msg = MIMEText(text, "plain", "utf-8")
    msg["Subject"] = Header("AI 自媒体选题清单 " + datetime.now().strftime("%m-%d"), "utf-8")
    msg["From"] = user
    msg["To"] = to
    try:
        with smtplib.SMTP_SSL(host, 465, timeout=30) as s:
            s.login(user, pwd)
            s.sendmail(user, [to], msg.as_string())
        print("[mail] 已发送到", to)
        return True
    except Exception as exc:                          # noqa: BLE001
        print("[mail] 发送失败:", exc)
        return False


if __name__ == "__main__":
    body, n_ok, n_all, n_hit, fails = build()
    print(body)
    if "--mail" in sys.argv:
        send_mail(body)
