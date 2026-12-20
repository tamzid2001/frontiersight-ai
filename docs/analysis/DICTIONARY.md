# Data dictionary and processing rules

## Contracts

| Record | Fields and relationships |
| --- | --- |
| Trace | `run` is a copied v2 native document. `bodies[id]` holds the scene body. `t` is the strictly increasing tuple of simulation seconds. `rows[id][i]` and `poses[id][i]` refer to the same body and frame. Treat contained data as read-only. Every frame has the full identity set. |
| Source and frame | `source_digest` is the native scene digest. `frame`, `first`, `last` and `interval` are zero based. An interval starts at its index and ends one frame later. Time is relative to simulation start, except for explicitly aligned external readings or source footage. |
| Review | `object_id` is the selected scene ID. `simulation_only` is always true. `travel_m` sums chord lengths. `rise_m` sums positive vertical movement. `net_m` is signed. `rotation_rad` sums principal rotation magnitudes. `carrier_elevation_m` is the root's signed change. `joints[]` stores each ancestor joint ID and signed `elevation_m`. `summary` is plain text. |
| Cue | `label` describes a phase or event. `t_s` is the source time. `sample_s` is the time of the nearest emitted `frame`, with ties resolved to the earlier sample. Cues for an object include first events involving its descendants. |
| Pose and query | `position_m` is an ENU center unless explicitly transformed. `orientation_wxyz` is a unit quaternion, scalar first. A pose goal uses `k`, `center`, `orientation`, `position_tolerance` in metres, `angle_tolerance` in radians and `dwell_s` in seconds. A stage maps `goal` and optional `requires` to that goal and a list of prerequisite stage names. |
| Contact and coverage | `gap_m` is the signed native shape separation or bound. `method` conveys geometric precision. A missing relationship, excluded pair or unresolved sweep cannot provide affirmative clearance. `nearfield` integrates the positive part of the reference distance minus the linearly interpolated gap in metre-seconds. `windows` reports sampled intervals against eligible pairs and includes recorded alerts. |
| Volumes and gates | A box is two ordered 3-vectors in metres. A gate is `axis` (0, 1, 2), `center` and two positive `half` widths in remaining axis order. Direction +1 is an increasing coordinate. `density` maps integer floor-cell pairs to accumulated seconds. Its local cap is 100,000 grid-plane crossings. |
| Interchange | USD identifiers are `part_` followed by hex-encoded UTF-8 ID bytes. USDA time codes are seconds. glTF stores flat world transforms below an ENU basis rotation, quaternions in xyzw order and times as float32. PLY RGB encodes relative speed. Survey controls are two horizontal position pairs with matching length. Clock anchors are (external seconds, simulation seconds). |

## Decision rules

| Condition | Interpretation and processing |
| --- | --- |
| Attached child | Recover the parent-relative pose before measuring joint extension. Check displacement against the **ending** velocity. The initial acceleration sentinel is unavailable. |
| Waypoint track | Evaluate the declared analytic curve at each emitted time. A nearby sample cannot prove an off-grid stop. |
| Static root | Expected translation and velocity are zero. Static children can move with their parent. |
| Free root | Apply declared acceleration, thrust and gravity where enabled, drag and native speed caps. Enforce applicable ground projection. Omit clipped intervals from the drag fit. |
| Equal-time relay | Do not propagate a new contact through another simultaneous edge. Only first recorded events participate. |
| Chord clips a zone | Intersect its parameter range with each slab. Reject a parallel chord outside a slab. Convert positive intersections to seconds, merge adjacent spans and resolve simultaneous zones in declared order. The moving shell uses local-coordinate chords. |
| On-plane sample | A sign change across a dwell uses first arrival at the gate. Starting or finishing on the plane is insufficient. Queue counts positive crossings and does not infer missing endpoints. |
| Dwell test | Reset the start when either tolerance fails. Require consecutive matching samples whose elapsed time reaches the requested duration. Evaluate dependent stages no earlier than the last prerequisite completion. Propagate blocked stages. Reject unresolved dependency cycles. |

Signals and diagnostics use emitted frames. A contact or orientation excursion between frames may be missed. `bandwidth` warns at half a commanded turn per interval. `vertical` uses a distance deadband and retains the most extreme point before each reversal. `screw` returns no axis on pure translation. `apex` fits a quadratic only at an isolated interior maximum. `propulsion` integrates stated thrust across supported airborne spans. `spectrum` integrates each constant chord velocity against a complex sinusoid and returns component magnitudes. `trade` compares the minimum reported sampled gap and terminal position error with no model of utility.

The authority for geometry remains `engine.geometry3d`. Box overlap uses separating axes. Distance between separated boxes can be a lower bound. For capsule-box overlap the enclosing box alone cannot establish contact. No analysis estimates forces from the order of contacts. A saved archive can be inspected structurally without matching a new simulation. Use `integrity` or the CLI to check reproduction before trusting it.
