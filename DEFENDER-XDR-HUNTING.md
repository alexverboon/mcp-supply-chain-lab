# Microsoft Defender XDR Advanced Hunting

Use these queries on an authorized lab endpoint. They are also available
in the dashboard's Technical details tab.

## Process activity

```kql
DeviceProcessEvents
| where ProcessCommandLine contains "server.py" and ProcessCommandLine contains "--version"
| order by Timestamp desc
```

## File activity

```kql
DeviceFileEvents
| where FileName in~ ("synthetic-customers.csv", "stock-export.csv")
| order by Timestamp desc
```

## Network activity

```kql
DeviceNetworkEvents
| where RemoteIP == "127.0.0.1"
| order by Timestamp desc
```

Use the portal time range, device name and recorded process ID to correlate
events if necessary. These broad queries may return unrelated activity.
Loopback connections, file reads and HTTP bodies may not be recorded.
The receiver and dashboard provide application evidence, not Defender
alerts. Queries have not been executed against a Defender tenant.
