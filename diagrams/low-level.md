# Low level: the morning fruit run (UC1) and the evening write (UC5)

```mermaid
flowchart TD
    start(["05:37 run starts"]) --> load["Load manifests"]
    load --> valid{"Manifest valid?"}
    valid -->|"No"| skipBad["Record skip: invalid manifest"]
    valid -->|"Yes"| modeCheck{"mode is read and tools read_only?"}
    modeCheck -->|"No"| guard["Guard: refuse loudly, log, do not load"]
    modeCheck -->|"Yes"| preflight{"Tools reachable?"}
    preflight -->|"No"| skipMissing["Record skip: CONNECTOR UNAVAILABLE"]
    preflight -->|"Yes"| call["Call fruit with timeout"]
    call --> ok{"Returned in time and well formed?"}
    ok -->|"No"| skipFail["Record skip with reason"]
    ok -->|"Yes"| shape["Apply the fruit's ask to its output"]
    shape --> collect["Collect output"]
    skipBad --> collect
    guard --> collect
    skipMissing --> collect
    skipFail --> collect
    collect --> write["Write issue, Bible blurb, plan, tasks, skip list to Atlas"]
    write --> verify{"Read back shows documents?"}
    verify -->|"No"| alarm["Mark run failed in the app banner"]
    verify -->|"Yes"| done(["Done"])
```

```mermaid
flowchart TD
    voice(["22:27 voice note"]) --> parse["Propose change"]
    parse --> isWrite{"Does it write anything?"}
    isWrite -->|"No"| readOnly["Mark tasks from evidence"]
    isWrite -->|"Yes"| ask["Ask Eli for approval, interactive session only"]
    ask --> approved{"Approved?"}
    approved -->|"No"| nothing["Write nothing, note it in the summary"]
    approved -->|"Yes"| doWrite["Run the write fruit"]
    doWrite --> log["Log what changed"]
    readOnly --> summary["Save evening summary"]
    nothing --> summary
    log --> summary
```
