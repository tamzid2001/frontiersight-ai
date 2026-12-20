# Requirements and acceptance evidence

Each row defines one independently useful outcome. The class gives the primary functional or quality requirement. The tests exercise the behavior, including shared acceptance scenarios. Statistical findings depend on the supplied data.

The methods consume simulated inputs. The public scene review is additionally tested via actual loopback HTTP, MCP and the local CLI. Exports and multi-run queries are Python interfaces.

## Archive

[Implementation](../../engine/flightlog/archive.py) · [Acceptance tests](../../tests/test_flightlog_archive.py)

| ID | Class | Requirement | Reference | Test |
| ---: | --- | --- | --- | --- |
| 4923 | Functional | Recover the active native run from a saved browser envelope while distinguishing a baseline, an edited draft and an exported comparison | `unpack` | `test_browser` |
| 4924 | Performance | Build a random-access object and time index from validated simulation frames independent of object array ordering | `index` | `test_validity` |
| 4925 | Functional | Resolve the articulated frame tree to identify the lowest shared moving reference of two bodies | `ancestry` | `test_access_and_ancestry` |
| 4926 | Functional | Reexpress an object's emitted world pose in a moving reference body at an arbitrary sample | `body_frame` | `test_access_and_ancestry` |
| 4927 | Functional | Build a sign-continuous quaternion channel from emitted orientations while preserving equivalent rotations | `aligned` | `test_validity` |
| 4928 | Functional | Resolve a requested replay time to bounding emitted frames with explicit sample ages on either side | `seek` | `test_access_and_ancestry` |
| 4929 | Functional | Produce a time-rebased excerpt of emitted poses retaining original event clocks and sample references | `slice_run` | `test_access_and_ancestry` |
| 4930 | Functional | Distinguish unavailable initial derivative sentinels from valid stationary measurements using native motion models | `channels` | `test_access_and_ancestry` |
| 4931 | Functional | Identify which explicitly excluded mechanical pairs cross independent assembly roots | `ownership` | `test_access_and_ancestry` |
| 4932 | Reliability | Verify declared scene provenance against the embedded scene and reproduce the earliest divergent frame by native resimulation | `integrity` | `test_validity` |

## Odometry

[Implementation](../../engine/flightlog/odometry.py) · [Acceptance tests](../../tests/test_flightlog_odometry.py)

| ID | Class | Requirement | Reference | Test |
| ---: | --- | --- | --- | --- |
| 4933 | Functional | Construct a cumulative travel odometer with inverse lookup from distance to replay position, including plateaus | `distance` | `test_odometer` |
| 4934 | Functional | Separate net elevation change from repeated lift travel using a vertical deadband and turning-point ledger | `vertical` | `test_odometer` |
| 4935 | Functional | Accumulate body rotation independently from translation and identify in-place pivot segments | `turn` | `test_angles` |
| 4936 | Functional | Measure how much tracking an off-center body marker amplifies travel relative to its center | `magnification` | `test_odometer` |
| 4937 | Functional | Recover the finite helical axis and axial advance of one nontrivial observed pose increment | `screw` | `test_odometer` |
| 4938 | Functional | Determine how many times an object circles a fixed floor landmark and flag paths intersecting the reference | `winding` | `test_odometer` |
| 4939 | Functional | Measure the ruled surface area swept by a specified local edge across sampled poses | `ribbon` | `test_odometer` |
| 4940 | Functional | Compute the total discrete bending of a spatial trail while distinguishing turns across stationary plateaus | `roughness` | `test_odometer` |
| 4941 | Functional | Estimate an off-grid altitude maximum with a local unequal-step quadratic and return the supporting sample triple | `apex` | `test_odometer` |
| 4942 | Functional | Find the longest closed excursion that leaves and later returns to a declared start neighborhood | `excursion` | `test_odometer` |

## Assemblies

[Implementation](../../engine/flightlog/assemblies.py) · [Acceptance tests](../../tests/test_flightlog_assemblies.py)

| ID | Class | Requirement | Reference | Test |
| ---: | --- | --- | --- | --- |
| 4943 | Functional | Recover observed prismatic travel in parent coordinates and compare it with the declared actuator schedule | `attachments` | `test_motion` |
| 4944 | Functional | Separate payload elevation caused by carrier motion from displacement contributed by each nested lift | `entrainment` | `test_motion` |
| 4945 | Functional | Attribute the displacement of a body-fixed marker to rotation, joint translation and root travel | `share` | `test_motion` |
| 4946 | Functional | Identify loaded chassis motion that continues during lift activity versus separate approach and elevation phases | `profile` | `test_motion` |
| 4947 | Functional | Estimate unused stroke and identify visits to mechanical travel endpoints per declared prismatic joint | `stops` | `test_motion` |
| 4948 | Functional | Compute a minimal axis-aligned assembly envelope in its moving root frame for each recorded posture | `bounds` | `test_motion` |
| 4949 | Functional | Identify articulated joints with overlapping active intervals and determine whether their simultaneous motion cancels along a common ancestry | `coupling` | `test_nested` |
| 4950 | Functional | Track payload projection outside a selected moving carrier deck using exact transformed box corners | `overhang` | `test_motion` |
| 4951 | Functional | Recover the prismatic settings that can place a descendant center at a requested height, within each joint limit | `reach` | `test_motion` |
| 4952 | Functional | Audit contacts intentionally suppressed from native event evidence for a selected mechanical pair | `exemptions` | `test_motion` |

## Zones

[Implementation](../../engine/flightlog/zones.py) · [Acceptance tests](../../tests/test_flightlog_zones.py)

| ID | Class | Requirement | Reference | Test |
| ---: | --- | --- | --- | --- |
| 4953 | Functional | Clip a sampled center trace to an axis-aligned work volume and merge continuous in-volume time spans | `residence` | `test_bays` |
| 4954 | Functional | Classify directed crossings through a finite rectangular inspection gate with boundary touch handling | `portal` | `test_bays` |
| 4955 | Functional | Reconstruct the ordered workcell itinerary from overlapping volumes and a declared precedence order | `lanes` | `test_bays` |
| 4956 | Functional | Integrate travel time within each traversed floor grid cell by splitting chords exactly at grid planes | `density` | `test_pass` |
| 4957 | Functional | Produce joint occupancy episodes for named work zones and identify the combination of present bodies | `overlap` | `test_bays` |
| 4958 | Functional | Attribute a moving payload to the nearest available staging reference with distance hysteresis | `custody` | `test_bays` |
| 4959 | Functional | Compute the portion of sampled motion lying inside a moving body's oriented inspection volume | `shell` | `test_bays` |
| 4960 | Functional | Find the widest off-center movement during a gate passage relative to its clear half-widths | `deviation` | `test_bays` |
| 4961 | Functional | Detect load handover opportunities when two supports remain inside the same transfer bay with matching velocity | `handover` | `test_bays` |
| 4962 | Functional | Reconcile entry and exit gates to report active work-in-progress and out-of-order departures | `queue` | `test_pass` |

## Encounters

[Implementation](../../engine/flightlog/encounters.py) · [Acceptance tests](../../tests/test_flightlog_encounters.py)

| ID | Class | Requirement | Reference | Test |
| ---: | --- | --- | --- | --- |
| 4963 | Functional | Reconstruct repeated contact and release episodes from emitted geometry beyond the simulator's first-contact list | `epochs` | `test_contact` |
| 4964 | Functional | Associate swept-only contact records with the surrounding samples and retain uncertainty methods | `reconcile` | `test_contact` |
| 4965 | Functional | Decompose relative center motion into closing rate and transverse motion along an evolving line of sight | `approach` | `test_contact` |
| 4966 | Functional | Locate changes in the closest eligible neighbor under native shape-separation methods | `nearest` | `test_contact` |
| 4967 | Functional | Identify containment of a complete sphere, capsule or box by a rotating box and which wall limits clearance | `burial` | `test_boxes` |
| 4968 | Functional | Integrate positive separation shortfall below a supplied reference distance over sampled time | `nearfield` | `test_contact` |
| 4969 | Functional | Detect topological exchanges in the circular order of surrounding components as a reference rotates | `bearing` | `test_exchange` |
| 4970 | Functional | Explain changes to an assembly's contact partners as internal versus external relationships | `participation` | `test_contact` |
| 4971 | Functional | Find intervals of parallel face alignment with overlapping projections for opposing local Z box surfaces | `alignment` | `test_boxes` |
| 4972 | Functional | Identify contact-free stretches where a specified group can be inspected together and disclose intervening sweep alerts | `windows` | `test_contact` |

## Signals

[Implementation](../../engine/flightlog/signals.py) · [Acceptance tests](../../tests/test_flightlog_signals.py)

| ID | Class | Requirement | Reference | Test |
| ---: | --- | --- | --- | --- |
| 4973 | Reliability | Reconcile emitted velocities with the correct interval displacement rule for children, waypoint and free bodies | `derivative` | `test_native` |
| 4974 | Reliability | Verify integrated local angular speed against observed endpoint rotations up to quaternion sign | `spin` | `test_native` |
| 4975 | Functional | Reconstruct per-step speed saturation and quantify suppressed velocity under the free-motion profile | `cap` | `test_native` |
| 4976 | Functional | Identify sustained hybrid flight, ground return and below-floor intervals using shape clearance | `grounding` | `test_native` |
| 4977 | Functional | Recover the velocity-dependent term of the acceleration law from unbounded free-motion intervals | `drag` | `test_native` |
| 4978 | Functional | Estimate the directional thrust impulse consumed during an observed airborne phase | `propulsion` | `test_native` |
| 4979 | Functional | Determine whether the emitted cadence resolves each commanded rotary increment within a half turn | `bandwidth` | `test_native` |
| 4980 | Functional | Simulate motion smear of a body-fixed feature over specified exposure intervals along the sampled trajectory | `strobe` | `test_native` |
| 4981 | Functional | Compute a duration-weighted velocity spectrum by analytically integrating each displacement chord | `spectrum` | `test_analytic_signal` |
| 4982 | Functional | Split emitted acceleration into speed change and curvature demand with explicit zero-speed handling | `tangent` | `test_native` |

## Narrative

[Implementation](../../engine/flightlog/narrative.py) · [Acceptance tests](../../tests/test_flightlog_narrative.py)

| ID | Class | Requirement | Reference | Test |
| ---: | --- | --- | --- | --- |
| 4983 | Usability | Segment a replay by co-occurring translation, rotation and actuator states with stable frame links | `chapters` | `test_assembly_clocks` |
| 4984 | Functional | Retrieve first contacts and constraints connected to a watched subassembly including descendants | `watch` | `test_order_and_simultaneity` |
| 4985 | Functional | Resolve joint start and exact triangular or trapezoidal phase boundaries to the replay clock | `markers` | `test_assembly_clocks` |
| 4986 | Functional | Resolve commanded waypoint visits to emitted evidence, reporting undersampled stops and positional error | `milestones` | `test_assembly_clocks` |
| 4987 | Usability | Shorten a playback plan by collapsing joint and body idle time while preserving event context | `elision` | `test_assembly_clocks` |
| 4988 | Functional | Find previously visited configurations of an entire assembly within translational and angular tolerances | `posture` | `test_assembly_clocks` |
| 4989 | Functional | Discover time-respecting first-contact relay chains beginning at an object, without implying force transfer | `cascade` | `test_order_and_simultaneity` |
| 4990 | Functional | Identify object pairs for which the replay lacks a definitive contact decision and explain the evidence gap | `blind` | `test_assembly_clocks` |
| 4991 | Functional | Partition recorded motion by declared source-video frame number and expose multiple samples sharing one frame | `footage` | `test_assembly_clocks` |
| 4992 | Accessibility | Narrate movement phases, first contact evidence and simulation limitations in screen-reader friendly reading order | `recap` | `test_assembly_clocks` |

## Comparisons

[Implementation](../../engine/flightlog/comparisons.py) · [Acceptance tests](../../tests/test_flightlog_comparisons.py)

| ID | Class | Requirement | Reference | Test |
| ---: | --- | --- | --- | --- |
| 4993 | Functional | Reconstruct an executable typed intervention from two comparable scene documents, rejecting unrepresentable edits | `changes` | `test_counterfactual` |
| 4994 | Functional | Integrate squared paired trajectory separation over simultaneous chords and identify peak time | `divergence` | `test_counterfactual` |
| 4995 | Functional | Classify descendants moved solely by an inherited intervention versus bodies with local pose changes | `inheritance` | `test_counterfactual` |
| 4996 | Functional | Match directed workcell arrivals across alternatives and report gained or lost visits and timing shifts | `arrival` | `test_counterfactual` |
| 4997 | Functional | Detect reversals of first contact order between physical futures while retaining simultaneous contacts | `reorder` | `test_edits` |
| 4998 | Functional | Identify possible-to-confirmed contact transitions and changes to the underlying geometry method | `transitions` | `test_edits` |
| 4999 | Functional | Determine whether an apparent constraint improvement shifts violations to another object | `burden` | `test_edits` |
| 5000 | Functional | Remove constant placement and initial-heading offsets before evaluating differences in executed paths | `offset` | `test_counterfactual` |
| 5001 | Functional | Find which geometry changes alter the extent of an otherwise stationary or identically moving component | `response` | `test_edits` |
| 5002 | Functional | Identify strictly dominated interventions using per-body clearance to a reference obstacle and completion error | `trade` | `test_counterfactual` |

## Interchange

[Implementation](../../engine/flightlog/interchange.py) · [Acceptance tests](../../tests/test_flightlog_interchange.py)

| ID | Class | Requirement | Reference | Test |
| ---: | --- | --- | --- | --- |
| 5003 | Functional | Write an animated USDA hierarchy using parent-local translation, orientation, metric units and geometry | `usd` | `test_animation` |
| 5004 | Functional | Export a time-ordered colored 3D polyline with per-point speed to ASCII PLY for offline inspection | `trail` | `test_animation` |
| 5005 | Functional | Construct a smooth chase-camera track with variable time-step damping and a lagged look-at target | `rail` | `test_animation` |
| 5006 | Functional | Register an emitted trail to a declared surveyed origin and two horizontal tie points without changing scale | `survey` | `test_alignment` |
| 5007 | Functional | Package an embedded glTF animation of scene center transforms with ENU to Y-up coordinate conversion | `to_gltf` | `test_animation` |
| 5008 | Functional | Produce a standalone SVG elevation strip with true-time axis and linked event annotations | `plate` | `test_animation` |
| 5009 | Functional | Draw a metrically scaled overhead motion map with sampled orientation footprints and a scale bar | `ink` | `test_animation` |
| 5010 | Functional | Produce a time-encoded point cloud of observed first-contact surface witnesses for sphere pairs | `cloud` | `test_witnesses` |
| 5011 | Functional | Reparent a recorded child to a new reference without changing its emitted world-space animation, identifying when a static mount is impossible | `frameset` | `test_animation` |
| 5012 | Functional | Resynchronize external marker readings to recorded 3D motion using two-clock anchors and report vector errors | `track_join` | `test_alignment` |

## Report

[Implementation](../../engine/flightlog/report.py) · [Acceptance tests](../../tests/test_flightlog_report.py)

| ID | Class | Requirement | Reference | Test |
| ---: | --- | --- | --- | --- |
| 5013 | Functional | Bring a native simulation into a shared browser, REST and MCP per-object movement review | `review` | `test_readout` |
| 5014 | Usability | Seek the workbench replay directly from named phase and contact landmarks | `navigator` | `test_readout` |
| 5015 | Functional | Summarize a whole scene by ranking movers and surfacing static objects with changing neighbors | `brief` | `test_readout` |
| 5016 | Functional | Determine which bodies intersect an observer pick ray at a replay frame with shape-specific entry depths | `locate` | `test_rays` |
| 5017 | Usability | Search emitted poses by a compound predicate on height, speed and ground clearance and return continuous matches | `find_frame` | `test_readout` |
| 5018 | Functional | Resolve a replay instant to an annotated 3D snapshot with observation-relative coordinates and simultaneous evidence | `inspect` | `test_readout` |
| 5019 | Reliability | Detect stale workbench comparison edits by replaying the intervention and verifying all induced motion and contact evidence | `conflicts` | `test_audit_and_escape` |
| 5020 | Functional | Assemble an offline browsable motion exhibit with scene-specific plots, commentary and embedded simulation evidence | `capsule` | `test_rays` |
| 5021 | Functional | Evaluate the earliest continuous hold of a declared center and attitude tolerance using a sampled dwell rule | `objective` | `test_stages` |
| 5022 | Functional | Check a cross-object task plan with prerequisite dependencies, earliest completions and explanations for unreachable stages | `runbook` | `test_stages` |
