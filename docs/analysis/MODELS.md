# System models

The existing scene service emits deterministic ENU frames, constraints and first contacts. The new review uses those same results. The viewer can seek to a selected sample using an explicit request. Local Python users can also compare or export a saved trace without a server.

## Context

```mermaid
flowchart LR
    E["Simulation engineer"]
    V["Workbench reviewer"]
    D["Integration developer"]
    A["Animation editor"]
    subgraph Local system boundary
    S("3D motion evidence")
    end
    E -->|validated scene or run| S
    S -->|trajectory evidence| E
    V -->|component selection| S
    S -->|motion cues| V
    D -->|typed input| S
    S -->|review object| D
    A -->|requested transforms| S
    S -->|interchange assets| A
```

## Data flow diagram, Level 0

```mermaid
flowchart TB
    E["Simulation engineer"]
    V["Workbench reviewer"]
    D["Integration developer"]
    A["Animation editor"]
    P1("1. Read saved simulation")
    E -->|evidence document| P1
    P1 -->|time index| E
    D1[("Saved evidence")]
    D1 -->|document| P1
    P2("2. Measure motion")
    E -->|pose series| P2
    P2 -->|travel evidence| E
    P3("3. Explain attached motion")
    E -->|tree and poses| P3
    P3 -->|contributions| E
    P4("4. Inspect work volumes")
    E -->|bounds and tracks| P4
    P4 -->|visits| E
    P5("5. Reconstruct contact")
    E -->|selected pair| P5
    P5 -->|contact phases| E
    P6("6. Check measured channels")
    E -->|signal series| P6
    P6 -->|diagnostics| E
    P7("7. Navigate a run")
    V -->|component| P7
    P7 -->|linked events| V
    D7[("Active simulation")]
    D7 -->|frame table| P7
    P8("8. Compare physical futures")
    E -->|two runs| P8
    P8 -->|contrast| E
    P9("9. Exchange an animation")
    A -->|trace and format| P9
    P9 -->|asset data| A
    D9[("Editor files")]
    P9 -->|stage or animation| D9
    P10("10. Request motion review")
    D -->|v2 request| P10
    P10 -->|structured review| D
```

All stores shown are logical. A process can use in-memory state or a caller-owned file as described in the design.

## Level 1 data flow for read saved simulation

```mermaid
flowchart LR
    E["Simulation engineer"]
    E -->|evidence document| S1("1.1 Resolve active run")
    S1 -->|native data| S2("1.2 Validate clocks and identities")
    S2 -->|consistent frames| S3("1.3 Index each pose")
    S3 -->|time index| E
    D[("Saved evidence")]
    D -->|document| S1
```


## Level 1 data flow for reconstruct contact

```mermaid
flowchart LR
    E["Simulation engineer"]
    E -->|selected pair| S1("5.1 Resolve eligible pair")
    S1 -->|shape pair| S2("5.2 Calculate sampled gaps")
    S2 -->|gap series| S3("5.3 Group observed states")
    S3 -->|intervals| S4("5.4 Bracket sweep times")
    S4 -->|contact phases| E
```


## Level 1 data flow for request motion review

```mermaid
flowchart LR
    D["Integration developer"]
    D -->|v2 request| S1("10.1 Validate request")
    S1 -->|scene and ID| S2("10.2 Simulate")
    S2 -->|result| S3("10.3 Index states")
    S3 -->|series| S4("10.4 Locate landmarks")
    S4 -->|cues| S5("10.5 Package review")
    S5 -->|structured review| D
```


## Logical entity relationships

```mermaid
erDiagram
    RUN ||--|{ BODY : defines
    BODY o|--o{ BODY : parents
    RUN ||--|{ FRAME : samples
    FRAME ||--|{ POSE : contains
    BODY ||--|{ POSE : occupies
    RUN ||--o{ EVENT : records
    BODY ||--o| REVIEW : summarizes
    REVIEW ||--|{ CUE : contains
    FRAME ||--o{ CUE : supports
    RUN {
      string source_digest PK
      float duration_s
      string provenance
    }
    BODY {
      string source_digest PK,FK
      string id PK
      string parent_id FK
      json physics
      json geometry
    }
    FRAME {
      string source_digest PK,FK
      int ordinal PK
      float t_s
    }
    POSE {
      string source_digest PK,FK
      int ordinal PK,FK
      string body_id PK,FK
      vector position_m
      quaternion orientation_wxyz
    }
    EVENT {
      string source_digest PK,FK
      string pair PK
      string kind PK
      float t_s
      string method
    }
    REVIEW {
      string source_digest PK,FK
      string body_id PK,FK
      float travel_m
      float rotation_rad
    }
    CUE {
      string source_digest PK,FK
      string body_id PK,FK
      int sequence PK
      int frame FK
      float t_s
      string label
    }
```

## Use cases

```mermaid
flowchart LR
    E["Simulation engineer"]
    V["Workbench reviewer"]
    D["Integration developer"]
    A["Animation editor"]
    subgraph 3D motion evidence
    U1(["Read saved simulation"])
    U2(["Measure motion"])
    U3(["Explain attached motion"])
    U4(["Inspect work volumes"])
    U5(["Reconstruct contact"])
    U6(["Check measured channels"])
    U7(["Navigate a run"])
    U8(["Compare physical futures"])
    U9(["Exchange an animation"])
    U10(["Request motion review"])
    end
    E --> U1
    E --> U2
    E --> U3
    E --> U4
    E --> U5
    E --> U6
    V --> U7
    E --> U8
    A --> U9
    D --> U10
```

| Use case | Preconditions | Main flow | Alternate flow | Postconditions |
| --- | --- | --- | --- | --- |
| Read saved simulation | Complete v2 result or v1 envelope | Resolve active run, validate references and build identity maps | Reject duplicate timestamps or stale comparisons | Trace available |
| Measure motion | Selected component and time span | Accumulate chords and relative rotations | Undefined screw axis for pure translation | Supported motion totals |
| Explain attached motion | Parent chain and joint records | Compare local travel with actuator profile | Reject nonjoint stroke queries | Carrier and joint deltas |
| Inspect work volumes | Declared volume or gate | Split chords at planes and merge sustained occupancy | Ignore isolated touches | Ordered visit spans |
| Reconstruct contact | Two components | Evaluate sampled geometry, then associate sweep records | Keep bounding uncertainty separate | Episodes with methods |
| Check measured channels | Motion model and clock | Select integration law and reconcile state | Mark unsupported initial derivatives missing | Interval residuals |
| Navigate a run | Current computed scene | Request a review for the current selection and jump to recorded frame | Discard stale or foreign response | Paused replay with evidence |
| Compare physical futures | Aligned runs and typed interventions | Separate inherited effects and contact changes | Reject unmatched timelines or trees | Paired measurements |
| Exchange an animation | Validated trace | Resolve local or world transforms and encode timed channels | Reject collapsed float32 clocks | Animation in caller storage |
| Request motion review | Scene and valid ID | Compute native frames, summarize motion and identify landmarks | Fail on unknown IDs or excessive work | Read only result |

## Classes and module dependencies

```mermaid
classDiagram
    class archive {
      <<module>>
      +unpack()
      +aligned()
      +integrity()
    }
    class odometry {
      <<module>>
      +distance()
      +screw()
      +excursion()
    }
    class assemblies {
      <<module>>
      +attachments()
      +stops()
      +exemptions()
    }
    class zones {
      <<module>>
      +residence()
      +overlap()
      +queue()
    }
    class encounters {
      <<module>>
      +epochs()
      +burial()
      +windows()
    }
    class signals {
      <<module>>
      +derivative()
      +drag()
      +tangent()
    }
    class narrative {
      <<module>>
      +chapters()
      +elision()
      +recap()
    }
    class comparisons {
      <<module>>
      +changes()
      +reorder()
      +trade()
    }
    class interchange {
      <<module>>
      +usd()
      +to_gltf()
      +track_join()
    }
    class report {
      <<module>>
      +review()
      +find_frame()
      +runbook()
    }
    class Trace {
      +dict run
      +dict bodies
      +tuple t
      +dict rows
      +dict poses
      +chain()
      +subtree()
      +path()
      +vel()
    }
    class Pose3D {
      +Vector3 position
      +Quaternion orientation
      +compose()
      +document()
    }
    class physical {
      <<module>>
      +dict ROUTES
      +execute()
      +handle()
    }
    archive ..> Trace : builds
    Trace *-- Pose3D : samples
    odometry ..> Trace
    assemblies ..> archive
    zones ..> archive
    encounters ..> archive
    signals ..> encounters
    narrative ..> assemblies
    comparisons ..> zones
    interchange ..> odometry
    report ..> narrative
    report ..> interchange
    physical ..> report
```

## Request and navigate

```mermaid
sequenceDiagram
    actor Reviewer
    Reviewer->>Browser: Choose object and request review
    Browser->>physical: POST scene and ID
    physical->>world3d: simulate
    world3d-->>physical: Frames and events
    physical->>archive: index
    archive-->>physical: Trace
    physical->>report: review
    report-->>physical: Digest and cues
    physical-->>Browser: Review JSON
    alt workspace and simulation current
    Browser-->>Reviewer: Show review
    Reviewer->>Browser: Select cue
    Browser->>Browser: Pause at frame and update readout
    else stale
    Browser->>Browser: Discard
    end
```

## Replay a saved comparison

```mermaid
sequenceDiagram
    actor Analyst
    Analyst->>CLI: Provide comparison envelope
    CLI->>archive: unpack
    CLI->>report: conflicts
    report->>world3d: compare baseline with edits
    world3d-->>report: Replayed results
    report-->>CLI: Changed fields
    alt mismatch
    CLI-->>Analyst: Reject evidence
    else consistent
    CLI->>archive: Verify digest and replay
    CLI->>report: Render verified review
    CLI-->>Analyst: JSON or exhibit
    end
```

## State transitions

```mermaid
stateDiagram-v2
    [*] --> Unloaded
    Unloaded --> Computed : run simulation
    Computed --> Requested : request review
    Requested --> Computed : reject stale data
    Requested --> Reviewed : match request and scene
    Reviewed --> Paused : jump
    Paused --> Paused : next cue
    Paused --> Computed : change component
    Reviewed --> Computed : change component
    Computed --> Unloaded : clear workspace
    Reviewed --> Unloaded : clear workspace
    Requested --> Unloaded : clear workspace
```

## Activity flow

```mermaid
flowchart TD
    A[Read frame pair] --> B{Attached body?}
    B -->|yes| C[Compare displacement to backward difference]
    B -->|no| D{Waypoint law?}
    D -->|yes| E[Evaluate analytic pose and velocity]
    D -->|no| F{Static?}
    F -->|yes| G[Check position and zero velocity]
    F -->|no| H[Apply acceleration drag and caps]
    H --> I[Honor ground model]
    C --> J[Record residual]
    E --> J
    G --> J
    I --> J
    J --> K{More frames?}
    K -->|yes| A
    K -->|no| L[Return series]
```

The logical keys use a run digest within one simulator version. Array indices supply frame and cue ordinals. The scene digest identifies inputs and is not a signature. No database migration or inheritance hierarchy is introduced.
