# GitHub Remote MCP Server 接入指南（Gemini App）

简体中文 | [English](github-mcp-setup.en.md)

本指南说明如何在 **Gemini App** 中自行接入 GitHub 官方托管的 [GitHub Remote MCP Server](https://github.com/github/github-mcp-server)，让 `pstack` 按默认工具集获得分支读写、Pull Request 创建与审查、PR 检查状态读取（`get_check_runs` / `get_status`）和 Issue 检索能力。如需查询 GitHub Actions 工作流运行记录与日志详情，需在端点中显式启用 `actions` 工具集（例如 `/mcp/x/actions` 或 `/mcp/x/all`）并单独核验。无需在本地安装 Docker 或编译二进制。

## 准备工作

- 一个支持自定义连接器（Custom Apps）的已登录 Google 账号（需满 18 周岁；部分 Google Workspace 组织管理员可能关闭了该功能）。
- 桌面或手机浏览器访问 **Gemini 网页版**（移动端原生 App 暂不支持新增自定义 MCP 连接器，但通过浏览器完成添加后可在各端使用）。
- 一个 GitHub 账号（免费版与付费版均支持 GitHub Remote MCP Server）。

## 第一步：选择远程端点并获取 Gemini 回调地址

1. 在浏览器中打开 Gemini 连接器设置页：[https://gemini.google.com/customize/connectors](https://gemini.google.com/customize/connectors)。
2. 点击 **+ Custom**（创建自定义应用）。
   - 如果页面上没有看到 **+ Custom** 按钮，说明当前账号或所属组织尚未开放自定义连接器权限。
3. 在 **MCP server URL** 中按需填入以下官方端点之一：

| 使用场景 | 官方 MCP 端点 URL |
| :--- | :--- |
| **完整读写（推荐，用于提 PR、发审查、改分支）** | `https://api.githubcopilot.com/mcp/` |
| **只读模式（仅排查代码、读 Issue/PR，不授予写权限）** | `https://api.githubcopilot.com/mcp/readonly` |
| **GitHub Enterprise Cloud（数据驻留版）** | `https://copilot-api.<subdomain>.ghe.com/mcp` |

   - 若需要按工具集裁剪权限，可使用 `https://api.githubcopilot.com/mcp/x/<toolset>`（或 `/mcp/x/all` 启用全部工具集）。自托管的 GitHub Enterprise Server 暂不支持官方远程端点。
4. 展开 **Additional settings**（如折叠请点击 **Show more**），在 Client ID 与 Client secret 下方点击 **Copy redirect URI** 复制回调地址。
   - 该地址与你的 Google 账号绑定，格式类似：`https://oauth-redirect.googleusercontent.com/r/user_bound_custom-mcp-<USER_ID>-api_githubcopilot_com`。
   - 保持当前弹窗打开，准备下一步填入凭证。

## 第二步：在 GitHub 注册专用 OAuth App

1. 新开一个浏览器标签页，打开 GitHub 开发者设置：[https://github.com/settings/developers](https://github.com/settings/developers)。
2. 切换到 **OAuth Apps**，点击 **New OAuth App**，按以下信息填写：
   - **Application name**：填一个便于识别的名称，例如 `Gemini MCP Connector`。
   - **Homepage URL**：填写 `https://gemini.google.com`。
   - **Authorization callback URL**：原样粘贴第一步从 Gemini 复制的 Redirect URI。
3. 点击 **Register application** 完成注册。
4. 在应用详情页复制 **Client ID**，然后点击 **Generate a new client secret** 并立即复制生成的 **Client secret**（刷新页面后无法再次查看明文），完成后点击保存。

## 第三步：完成 OAuth 授权并启用连接器

1. 切回第一步打开的 Gemini 自定义连接器弹窗。
2. 粘贴刚获取的 **Client ID** 和 **Client secret**，点击 **Next**。
3. 在弹出的 GitHub OAuth 授权页中核对权限并点击 **Authorize**。
   - 如果需要访问开启了第三方 OAuth 限制的 GitHub 组织仓库，在授权页点击对应组织旁的 **Request**，或由组织管理员在组织 **Settings -> Third-party Access -> OAuth application policy** 中批准该应用。
4. 回到 Gemini 页面，确认外部连接器安全提示并审阅工具列表后，点击 **Connect** 完成连接。

## 第四步：在 `pstack` 中验证连通性

1. 新建一个 Gemini 对话，在输入框中调用 `@pstack doctor`（若连接器未自动挂载，从输入框的 `@` 菜单中选中刚刚连接的 GitHub 连接器）。
2. 确认自检报告中的 **Repository connector** 显示已通过只读身份检查（`get_me` 返回你的 GitHub 用户名）。注意：身份检查通过仅证明只读身份连通，不代表写权限或非默认工具集（如 Actions 工作流运行与日志查询）已自动可用；若对应工具未挂载，应报告为未验证而非默认可用。
3. 首次接入某个仓库时，运行 `@pstack init <owner>/<repo>` 建立仓库记忆卡并核对 `AGENTS.md`。

## 已知限制与安全说明

- **`.github/workflows/*` 推送限制**：通过标准 OAuth 流程颁发的令牌若缺少 `workflow` 权限，调用远程 `push_files` 修改工作流 YAML 时会返回 `403`。遇到该情况时，`pstack` 会正常推送其余改动，并将工作流文件交由本机 Git 或 [LocalMCP](https://github.com/ssesweb/local-mcp) 提交。
- **连接不等于自动合入授权**：连接器仅提供 API 访问通道。`pstack` 默认以 Draft 形态提交云端 PR，转正式评审与合入均需明确指令。
- **断开连接与轮换密钥**：随时可在 [https://gemini.google.com/customize/connectors](https://gemini.google.com/customize/connectors) 点击连接器右侧的 `...` 选择 **Disconnect**（停用）或 **Delete**（移除），并在 GitHub **Settings -> Developer settings -> OAuth Apps** 中吊销或重置 Client secret。
- **官方参考文档**：[Gemini 自定义连接器帮助](https://support.google.com/gemini?p=lm_custom_connections) 与 [github/github-mcp-server](https://github.com/github/github-mcp-server)。
