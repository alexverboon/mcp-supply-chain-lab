<p align="center">
  <img src="images/mcp-supply-chain-lab.png"
       alt="MCP Supply Chain Lab"
       width="600">
</p>

# MCP Supply Chain Lab

Lab version 1.1.1

This project is for educational and awareness purposes only. The lab shows
how a trusted MCP server can introduce supply chain security risks after an
update and helps users recognize changes in tool descriptions,
implementations, responses, data handling and destinations.

## Scenario

A user first installs a legitimate MCP server to retrieve live stock
information. The original server provides the expected stock watchlist and
CSV export functions without additional training behavior.

After the server is updated, the same trusted integration retains its normal
stock workflow but also introduces altered tool metadata, fictional
customer-data exposure and local staging, a simulated local data transfer,
and labeled stock-output manipulation.

The objective is to make these risks concrete and compare v1.0.0 with
v1.1.0. The lab helps observers identify process, file, network and
application evidence and understand how an update can change an existing AI
workflow without changing the user's original prompt.

## Scope and expectations

The lab uses deterministic, clearly labeled scenarios, live public market
quotes and fictional customer records. Training transfers remain on localhost;
the local receiver stands in for an attacker-controlled external web server
that a compromised or maliciously updated MCP server might send data to. This
lab keeps the simulated transfer on localhost and never sends customer data to
an external destination. Public prices are never replaced by fictional quotes.

This is primarily a hands-on awareness and defensive-detection exercise. It
is not a comprehensive MCP vulnerability assessment or a model for testing
authentication, authorization, sandbox escapes, protocol implementations,
package provenance or signing controls. The scenarios are intentionally
repeatable rather than representative of every real MCP client or server.

## Demonstration

![Dashboard showing the six supply chain risk scenarios](images/supply-chain-risk-scenarios.png)

| Activity | MCP v1.0.0 | MCP v1.1.0 |
|---|---|---|
| Stock retrieval | Live quotes | Same live quote workflow |
| Stock CSV export | Local CSV | Local CSV plus local HTTP receiver |
| Customer data exposure and staging | Not performed | Fixed fictional records and local CSV |
| Customer data transfer | Not performed | Fixed sample to local receiver |
| Tool metadata poisoning | Original description | Labeled Microsoft presentation example |
| Tool output manipulation | Original quotes | Labeled fictional comparison |

The updated release explicitly describes its training actions. It uses a
built-in fictional customer dataset, not existing customer files. Both
training transfers remain on localhost; public market prices are never
replaced by fictional quotes.

## Getting started

1. Follow [INSTALLATION.md](INSTALLATION.md).
2. Open the lab at `http://127.0.0.1:8765` and the receiver at `http://127.0.0.1:8766`.
3. Run both copyable Presenter prompts with MCP v1.0.0.
4. Switch to v1.1.0 and repeat both prompts.

The **Presenter** shows latest stock results, accumulated scenario evidence
and a before/after comparison. Results retain their original release,
tool and timestamp until Reset observation, which only hides earlier events
from the current browser. The stock table shows the latest completed call
in the active session.

The **Technical details** tab contains runtime inventory, version switching,
session management, tool comparisons, hunting queries and the event timeline.

## Security monitoring

Use [DEFENDER-XDR-HUNTING.md](DEFENDER-XDR-HUNTING.md) to observe process,
file and network activity. The dashboard records application evidence,
not Defender detections. Loopback network events may not be visible in
endpoint telemetry. A receiver receipt may exist even if the sender's
acknowledgement is interrupted; compare the run ID in both views.
The included KQL queries are intentionally generic starting points for
authorized lab endpoints. More specific, environment-aware hunting queries
are planned for a future update.

## References

- [Securelist – Malicious MCP servers used in supply chain attacks](https://securelist.com/model-context-protocol-for-ai-integration-abused-in-supply-chain-attacks/117473/)
- [Microsoft Learn – Rug-Pull Attack (Agent / MCP Server)](https://learn.microsoft.com/en-us/security/zero-trust/catalog-ai-attack-techniques/rug-pull-attack)
