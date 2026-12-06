"""
DMIT 官方中文公告频道 (https://t.me/s/dmit_inc_cn) 云端监控脚本（零第三方依赖）
配合 GitHub Actions 每 5 分钟运行一次，发现新放货/补货公告立刻发邮件提醒。
"""

from email.header import Header
from email.mime.text import MIMEText
import html
import os
from pathlib import Path
import re
import smtplib
import ssl
import urllib.request

CHANNEL_URL = "https://t.me/s/dmit_inc_cn"
STATE_FILE = Path(__file__).with_name("last_seen_id.txt")

QUICK_LINKS = """
快速直达抢购链接（按便宜优先）：
- LAX.EB.WEE ($39.9 移动CMIN2): https://www.dmit.io/cart.php?a=add&pid=188
- LAX.Pro.WEE ($36.9~$39.9 GIA): https://www.dmit.io/cart.php?a=add&pid=183
- LAX.Pro.MALIBU ($49.9 GIA): https://www.dmit.io/cart.php?a=add&pid=186
- DMIT 官方频道: https://t.me/s/dmit_inc_cn
""".strip()

HOT_KEYWORDS = (
    "lax", "eb", "pro", "wee", "malibu", "corona",
    "restock", "christmas", "xmas", "special", "promo",
    "补货", "補貨", "放货", "放貨", "上新", "圣诞", "聖誕", "活动", "活動", "cart.php", "pid=",
)


def fetch_latest_posts() -> list[tuple[int, str]]:
    req = urllib.request.Request(
        CHANNEL_URL,
        headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        page = resp.read().decode("utf-8", errors="replace")

    # 按消息卡片分块解析，兼容大小写 (DMIT_INC_CN / dmit_inc_cn)
    wraps = page.split("tgme_widget_message_wrap")
    posts: list[tuple[int, str]] = []
    for chunk in wraps[1:]:
        m_id = re.search(r'data-post="dmit_inc_cn/(\d+)"', chunk, flags=re.IGNORECASE)
        m_txt = re.search(r'<div class="tgme_widget_message_text[^"]*"[^>]*>([\s\S]*?)</div>', chunk)
        if not m_id:
            continue
        raw_html = m_txt.group(1) if m_txt else ""
        clean = re.sub(r"<br\s*/?>", "\n", raw_html)
        clean = re.sub(r"<[^>]+>", "", clean)
        clean = html.unescape(clean).strip()
        if clean:
            posts.append((int(m_id.group(1)), clean))
    posts.sort(key=lambda x: x[0])
    return posts


def send_ntfy(subject: str, body: str, urgent: bool = True) -> None:
    ntfy_url = os.environ.get("NTFY_URL", "").strip()
    if not ntfy_url:
        return
    if not ntfy_url.startswith("http"):
        ntfy_url = "https://" + ntfy_url
    headers = {
        "Content-Type": "text/plain; charset=utf-8",
        "Title": "DMIT Cloud Alert",
        "Priority": "5" if urgent else "3",
        "Tags": "rotating_light,rocket" if urgent else "loudspeaker",
        "Click": "https://www.dmit.io/cart.php?a=add&pid=188",
    }
    req = urllib.request.Request(ntfy_url, data=f"{subject}\n{body}".encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=15) as resp:
        print(f"[ntfy推送成功] HTTP {resp.status} | {subject}")


def send_mail(subject: str, body: str) -> None:
    smtp_host = os.environ.get("SMTP_HOST", "smtp.qq.com")
    smtp_port = int(os.environ.get("SMTP_PORT", "465"))
    smtp_user = os.environ.get("SMTP_USER", "").strip()
    smtp_pass = os.environ.get("SMTP_PASS", "").strip()
    to_email = os.environ.get("TO_EMAIL", "").strip()

    if not smtp_user or not smtp_pass or not to_email:
        raise RuntimeError("缺少 SMTP_USER / SMTP_PASS / TO_EMAIL 环境变量（请在 GitHub Secrets 中配置）")

    msg = MIMEText(body, "plain", "utf-8")
    msg["From"] = smtp_user
    msg["To"] = to_email
    msg["Subject"] = Header(subject, "utf-8")

    ctx = ssl.create_default_context()
    if hasattr(ssl, "OP_IGNORE_UNEXPECTED_EOF"):
        ctx.options |= ssl.OP_IGNORE_UNEXPECTED_EOF

    with smtplib.SMTP_SSL(smtp_host, smtp_port, context=ctx, timeout=20) as server:
        server.login(smtp_user, smtp_pass)
        server.sendmail(smtp_user, [to_email], msg.as_string())
    print(f"[发信成功] -> {to_email} | {subject}")


def main() -> None:
    test_mode = os.environ.get("SEND_TEST_MAIL", "").lower() == "true"
    dry_run = os.environ.get("DRY_RUN", "").lower() == "true"

    posts = fetch_latest_posts()
    if not posts:
        print("[警告] 未解析到任何频道消息，跳过本轮。")
        return

    latest_id, latest_text = posts[-1]
    print(f"[抓取成功] 共 {len(posts)} 条，最新 ID={latest_id}")

    if test_mode:
        subj = "[云端测试成功] DMIT GitHub Actions 监控已接通 ntfy + 邮件"
        msg = f"云端 24 小时监控运行正常！\n\n当前频道最新一条公告 (#{latest_id})：\n{latest_text[:400]}\n\n{QUICK_LINKS}"
        send_ntfy(subj, msg, urgent=True)
        send_mail(subj, msg)
        return

    if dry_run:
        print(f"[DRY_RUN] 最新公告预览:\n{latest_text[:300]}")
        return

    last_seen = 0
    if STATE_FILE.exists():
        raw = STATE_FILE.read_text(encoding="utf-8").strip()
        if raw.isdigit():
            last_seen = int(raw)

    # 首次运行只记录基线 ID，避免发送历史旧消息
    if last_seen == 0:
        STATE_FILE.write_text(str(latest_id), encoding="utf-8")
        print(f"[初始化] 已记录基线 ID={latest_id}，后续新公告将自动发邮件提醒。")
        return

    new_posts = [(pid, txt) for pid, txt in posts if pid > last_seen]
    if not new_posts:
        print(f"[无新公告] 仍停留在 ID={last_seen}")
        return

    for pid, txt in new_posts:
        is_hot = any(k in txt.lower() for k in HOT_KEYWORDS)
        prefix = "🔥 [DMIT疑似补货/放货]" if is_hot else "📢 [DMIT官方新公告]"
        subject = f"{prefix} 频道新消息 #{pid}"
        body = f"DMIT 官方中文频道发布新消息（#{pid}）：\n\n{txt}\n\n---\n{QUICK_LINKS}"
        send_ntfy(subject, body, urgent=is_hot)
        send_mail(subject, body)

    STATE_FILE.write_text(str(latest_id), encoding="utf-8")
    print(f"[已更新基线] last_seen_id -> {latest_id}")


if __name__ == "__main__":
    main()
