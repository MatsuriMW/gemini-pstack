# GitHub Remote MCP Server Setup Guide (Gemini App)

[简体中文](github-mcp-setup.md) | English

This guide explains how to connect GitHub's hosted [GitHub Remote MCP Server](https://github.com/github/github-mcp-server) to **Gemini App** so `pstack` can use the default toolset to read repositories, push branches, open and review Pull Requests, read PR check status (`get_check_runs` / `get_status`), and triage Issues. Querying GitHub Actions workflow runs and job logs is outside the default toolset and requires explicitly enabling the `actions` toolset (for example `/mcp/x/actions` or `/mcp/x/all`) and verifying it separately. No local Docker container or binary build is required.

## Prerequisites

- An eligible signed-in Google account (18+) with Custom Apps enabled (some Google Workspace administrators disable custom connectors).
- A desktop or mobile web browser to open **Gemini Web** (native mobile apps do not yet support adding new custom MCP connectors, though connectors added on the web work across clients).
- A GitHub account (GitHub Remote MCP Server works on both free and paid plans).

## Step 1: Pick the Remote Endpoint and Copy Gemini's Redirect URI

1. Open Gemini's connector settings in a browser: [https://gemini.google.com/customize/connectors](https://gemini.google.com/customize/connectors).
2. Select **+ Custom** (Create custom app).
   - If **+ Custom** is missing, custom connectors are not enabled for your account or organization yet.
3. Paste one of GitHub's official remote endpoints into **MCP server URL**:

| Use Case | Official MCP Endpoint URL |
| :--- | :--- |
| **Read and write (recommended for PRs, branches, reviews)** | `https://api.githubcopilot.com/mcp/` |
| **Read-only (code investigation and read-only audits)** | `https://api.githubcopilot.com/mcp/readonly` |
| **GitHub Enterprise Cloud with data residency** | `https://copilot-api.<subdomain>.ghe.com/mcp` |

   - To scope toolsets, append `/x/<toolset>` (or `/x/all` for every toolset) to `https://api.githubcopilot.com/mcp`. Self-hosted GitHub Enterprise Server is not supported by the hosted remote endpoint.
4. Expand **Additional settings** (select **Show more** if collapsed) and select **Copy redirect URI** under Client ID and Client secret.
   - The URI is bound to your Google account and looks like `https://oauth-redirect.googleusercontent.com/r/user_bound_custom-mcp-<USER_ID>-api_githubcopilot_com`.
   - Keep this dialog open while you register the GitHub OAuth App.

## Step 2: Register a Dedicated GitHub OAuth App

1. Open a second browser tab and go to GitHub Developer Settings: [https://github.com/settings/developers](https://github.com/settings/developers).
2. Open **OAuth Apps**, select **New OAuth App**, and fill in:
   - **Application name**: a clear label such as `Gemini MCP Connector`.
   - **Homepage URL**: `https://gemini.google.com`.
   - **Authorization callback URL**: the exact Redirect URI copied from Gemini in Step 1.
3. Select **Register application**.
4. Copy the **Client ID**, select **Generate a new client secret** and copy the **Client secret** immediately (GitHub hides it after you leave the page), then save the app.

## Step 3: Complete OAuth Authorization in Gemini

1. Return to the Gemini **+ Custom** dialog from Step 1.
2. Paste your **Client ID** and **Client secret**, then select **Next**.
3. Review permissions in the GitHub OAuth popup and select **Authorize**.
   - If you need access to a GitHub organization that restricts third-party OAuth Apps, select **Request** next to that organization during authorization, or ask an org admin to approve the app under **Settings -> Third-party Access -> OAuth application policy**.
4. Back in Gemini, review the external connector notice and exposed actions, then select **Connect**.

## Step 4: Verify with `pstack`

1. Open a new Gemini chat and run `@pstack doctor` (if the connector is not mounted automatically, select your newly connected GitHub app from the `@` menu).
2. Confirm **Repository connector** passes the read-only identity check (`get_me` returns your GitHub username). Passing `get_me` proves read-only identity only, not write permissions or non-default toolsets such as Actions workflow run/job queries; report any unmounted capability as unverified rather than assuming it is available.
3. When onboarding a repository for the first time, run `@pstack init <owner>/<repo>` to create its memory card and align `AGENTS.md`.

## Known Limits and Security Notes

- **`.github/workflows/*` push returns `403`**: standard OAuth tokens without the `workflow` scope cannot push workflow YAML changes via remote `push_files`. When blocked, `pstack` pushes the remaining files cleanly and hands off the workflow file for local Git or [LocalMCP](https://github.com/ssesweb/local-mcp).
- **Connection grants no merge authority**: connecting the server enables API access only. `pstack` still defaults cloud-authored PRs to Draft and requires explicit user authorization to mark ready or merge.
- **Disconnecting or rotating secrets**: manage or remove the connector at [https://gemini.google.com/customize/connectors](https://gemini.google.com/customize/connectors) (`...` -> **Disconnect** or **Delete**), and revoke or rotate the secret under GitHub **Settings -> Developer settings -> OAuth Apps**.
- **Official references**: [Gemini Custom Connections Help](https://support.google.com/gemini?p=lm_custom_connections) and [github/github-mcp-server](https://github.com/github/github-mcp-server).
