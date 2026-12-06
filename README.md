# DMIT 24 小时免费云端补货监控（GitHub Actions）

宿舍晚上断电时，由 GitHub 云端每 5 分钟自动监控 DMIT 官方中文频道 (`https://t.me/s/dmit_inc_cn`)，发现放货/补货新公告立刻往你的邮箱发提醒并附上快速抢购链接。

## 3 步部署（2 分钟搞定）

1. **在 GitHub 新建一个私有仓库（Private）**，例如命名为 `dmit-cloud-monitor`。
2. **添加 3 个 Secrets**（进入仓库 → `Settings` → `Secrets and variables` → `Actions` → `New repository secret`）：
   - `SMTP_USER`：你的发件箱（如 QQ 邮箱）
   - `SMTP_PASS`：你的邮箱 SMTP 授权码
   - `TO_EMAIL`：你的收件箱地址
3. **上传本文件夹里的所有文件**（注意 `.github/workflows/dmit-monitor.yml` 目录结构要保留）并推送到 `main` 分支：
   - 进入仓库的 `Actions` → 选中 `DMIT Cloud Restock Monitor` → 点右侧 `Run workflow`；
   - 第一次可以把 `send_test_mail` 填 `true` 测试云端发信，收到测试邮件后再跑一次默认 `false` 初始化基线 ID，之后就全自动 24 小时挂机运行了！
