# Chat2Local 浏览器扩展隐私政策

**更新日期：** 2026 年 12 月
**开源仓库：** https://github.com/umbrellayusan/Chat2Local
**官网控制台：** https://crypto-winter.xyz/portal/

## 1. 纯本机回环通信架构（`127.0.0.1:18923`）
Chat2Local 采用本地优先（Local-First）架构。浏览器扩展本身**不申请任何外部公网域名主机权限**（`host_permissions` 严格限定为 `http://127.0.0.1:18923/*`）。所有文件读取、全库 `grep_search`、文件写入、`.bridge_backup/` 写前备份及本地测试执行，均仅发生在扩展与你本机自行启动的纯 Python 3.10+ 开源沙箱之间。

## 2. 绝不上传源代码、私钥或敏感凭证
- Chat2Local **绝不**向任何开发者服务器或第三方统计接口上传你的项目源码、目录结构、命令日志、`.env` 文件、私钥或助记词。
- 本机 Python 沙箱在返回任何结果给浏览器之前，会硬锁单一工作目录并拦截 `.env`、私钥、钱包 keystore 及助记词特征。
- 你在网页 AI 标签页（Gemini / ChatGPT / Claude / DeepSeek）中提交的对话内容，仅受对应 AI 平台自身隐私条款约束。

## 3. 可选 Pro 授权校验（仅由本地伴随服务按需触发）
- 开源本地沙箱与网页版 Gemini 手动执行模式完全不向 `crypto-winter.xyz` 发起任何网络请求。
- 仅当你主动激活可选 Pro 授权码时，你本机的 Python 服务才会向 `https://crypto-winter.xyz` 发送最简授权状态校验请求（仅含授权码与设备标识，**绝不包含**源码、路径、提示词或命令日志）。

## 4. 浏览器本地存储
扩展仅申请 `storage` 权限，用于在本地保存本机连接 Token（`X-Bridge-Token`）、悬浮窗位置与界面偏好，不收集任何浏览历史。

## 5. 无追踪、无广告、不出售数据
本扩展不集成任何第三方广告或埋点 SDK，不出售或共享用户数据。

## 6. 联系方式
如有隐私或安全疑问，请在 https://github.com/umbrellayusan/Chat2Local 提交 Issue 或联系 `umbrellayusan@protonmail.com`。
