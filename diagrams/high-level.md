# High level: fruits

Who and what talk to each other. Matches use cases UC1 to UC5.

```mermaid
flowchart LR
    eli(["Eli (phone app)"])
    sched["05:37 scheduled task (Claude account)"]
    evening["22:27 evening task (Claude account)"]
    runner["Fruit runner (backend)"]
    manifests[("Fruit manifests, YAML")]
    conns[("connections: encrypted secrets")]
    atlas[("MongoDB Atlas: issues, plans, tasks")]

    subgraph fruits ["Fruits"]
        bible["Bible fruit (USCCB script)"]
        cal["Calendar fruit (read)"]
        gmail["Gmail fruit (read)"]
        gh["GitHub fruit (read)"]
        course["Coursework fruit (stub)"]
    end

    gemini["Gemini API (later)"]

    manifests --> runner
    conns -.->|"secret_ref"| runner
    runner --> bible
    runner --> cal
    runner --> gmail
    runner --> gh
    runner -.-> course
    sched -->|"asks runner for read fruits"| runner
    runner -->|"fruit output plus ask"| sched
    sched -->|"writes issue, blurb, plan, tasks"| atlas
    atlas --> eli
    eli -->|"voice note"| evening
    evening -.->|"approved write"| cal
    gemini -.->|"later: calls fruits"| runner
```
