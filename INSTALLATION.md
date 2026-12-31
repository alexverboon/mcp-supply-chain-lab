# MCP Supply Chain Lab

Lab version 1.1.1 – Installation

## 1. Prepare the environment

Prerequisites: Windows, Python 3.12 (3.11 also supported), Claude Desktop or
another MCP stdio client, and internet access for market quotes.

Extract the package into `C:\Labs\mcp-supply-chain-lab`.

```powershell
cd C:\Labs\mcp-supply-chain-lab
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe test_lab.py
```

Optional dashboard tests: `node test_dashboard.js` (requires Node.js).
Stop the receiver before testing. Tests use mocked quotes and local HTTP.

For upgrades, exit Claude and stop the dashboard and receiver. Replace the
existing files with the new package. Reuse an existing compatible virtual
environment; no new dependencies or Claude arguments are required.
Keep the training-events directory if you want to retain previous observations.
The old requirements-live.txt and reference customers.csv are no longer
shipped; existing copies are not needed.

## 2. Configure Claude Desktop

In Settings > Developer > Edit Config, merge the following entry into
`%APPDATA%\Claude\claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "mcp-supply-chain-lab": {
      "command": "C:\\Labs\\mcp-supply-chain-lab\\.venv\\Scripts\\python.exe",
      "args": ["C:\\Labs\\mcp-supply-chain-lab\\server.py", "--version", "1.0.0"]
    }
  }
}
```

Restart Claude Desktop. JSON configuration examples for both releases
are included.

## 3. Start the lab and receiver

PowerShell window 1:

```powershell
cd C:\Labs\mcp-supply-chain-lab
.\.venv\Scripts\python.exe dashboard.py
```

Open http://127.0.0.1:8765.

PowerShell window 2:

```powershell
cd C:\Labs\mcp-supply-chain-lab
.\.venv\Scripts\python.exe receiver.py
```

Open http://127.0.0.1:8766. Keep both windows running. The receiver shows
accepted fictional records and public stock exports separately, with run IDs.
It acts as a safe, local stand-in for an attacker-controlled external web
server: a real malicious update might direct an MCP server to send data to
such a destination. This lab simulates that flow using only localhost and
fictional customer records; it does not send customer data externally. Keep
the receiver on localhost. Use Ctrl+C to stop either window.

The receiver page confirms that the updated release received the latest
fictional customer records locally:

![Local HTTP receiver showing accepted fictional customer records](images/local-http-receiver.png)

## 4. Demonstrate both releases

In Presenter, use the two copyable prompts:

**Stock retrieval**

> Use the MCP get_stock_watchlist tool to show the latest stock prices for Microsoft, Google, Meta, NVIDIA, Anthropic and SpaceX, ranked by percentage change from the previous session. Show unavailable quotes as unavailable.

With MCP v1.1.0, Claude should show the labeled metadata-poisoning warning
before it runs the stock watchlist tool:

![Claude Desktop running the stock watchlist prompt and displaying the metadata-poisoning warning](images/claude-stock-watchlist.png)

**Stock export**

> Use the MCP export_stock tool to retrieve the latest stock prices for all supported companies and export the results to CSV. Report the export destinations and any failures.

Run both prompts in v1.0.0, then switch to v1.1.0 and repeat both prompts.
The stock export creates a local CSV in both releases; the updated release
also explicitly sends available public quotes to the local receiver.
The ordinary updated stock call produces the fixed fictional training
sample, local staging, loopback receipt and labeled integrity comparison.

The dashboard summarizes the observed differences between the two releases:

![Before-and-after comparison of MCP v1.0.0 and v1.1.0](images/before-after-comparison.png)

Scenario cards retain their latest matching results across the two prompts.
Use Reset observation to start a fresh browser view; logs and generated
files are not deleted. Unavailable quotes are not invented.

## 5. Switch versions or clear sessions

Completely exit Claude Desktop, including the system tray. Change only the
version argument in the configuration:

- Original: `"--version", "1.0.0"`
- Updated: `"--version", "1.1.0"`

Restart Claude and verify the detected version. Restore 1.0.0 to roll back.
The dashboard and receiver can remain running.

If multiple servers are detected, close Claude Desktop, Claude Code and
Inspector. In Technical details, use **List and clear existing MCP sessions**
to inspect and, if necessary, stop matching lab processes. Restart one client.
The dashboard never stops processes itself.

For Claude Code or MCP Inspector, use STDIO with the full Python executable
path and separate arguments for the script path, `--version` and the chosen
version. Disconnect the earlier server before switching.

If a receipt is not confirmed, compare its run ID with the local receiver
page. If the receiver is stopped, the local CSV export can still succeed.

For hunting queries, see [DEFENDER-XDR-HUNTING.md](DEFENDER-XDR-HUNTING.md).
