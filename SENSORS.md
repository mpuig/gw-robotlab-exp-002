# EXP-002 synthetic sensors (development)

`sensors.sample(tool, view, seed, index, xyz_m) -> dict` is a stateless, standard-library simulation. The caller supplies the current **part center** `(x, y, z)` in world meters, an integer episode seed and a zero-based integer call index **for that tool**. Start both counters at zero each episode; advance only the called tool's counter, even on occlusion. The caller adds the timestamp. Do not pass simulator inputs, counters or seed to the observer.

## JSON readings

`observe` reports the pickup camera, for example:

```json
{"pickup_area_mm":{"x":[-100,60],"y":[-200,0]},"occluded":false,"part_xy_mm":[0,-121]}
```

The pickup area is the front half of the stage's XY travel, in world millimeters. It is a synthetic crop, not an XML camera projection. A visible measured center in this rectangle yields `[x,y]` in integer millimeters, regardless of height. Otherwise `part_xy_mm` is `null`: `occluded: true` means no usable look; `false` means no detection in the crop. The area is always reported.

`check_bin` reports a separate occupancy reading, for example:

```json
{"occluded":false,"occupied":true}
```

`occupied` is `null` on occlusion. Otherwise it is a boolean indicating whether the measured center lies inside the `interior` site from `../gw-robotlab-exp-001/assets/workcell.xml`: world X `[-60,60]`, Y `[70,170]`, Z `[5,65]` mm. All area and site bounds are inclusive. A center inside does not establish full containment, release, rest or successful delivery.

## Fixed measurement model

- Each axis receives independent uniform noise in `[-2,2]` mm before rounding to the nearest millimeter (ties to even). Maximum per-axis error is 2.5 mm. Both tests use these quantized coordinates; near an edge the reading can change between looks.
- `clear` never masks a reading. `partial` masks alternating calls, with a fixed starting parity per seed and tool. A second consecutive look with the same tool after a mask is unmasked, not necessarily a detection. This is a synthetic obstruction schedule, not ray tracing.
- Local `random.Random` instances use separate phase and noise keys. Noise depends on seed, tool and index, not view or call order. Replaying the same inputs on the same Python runtime gives the same JSON values. Interleaving the other tool cannot move this schedule; the physical part can still move between samples.
- Freeze the model before evaluation. Do not tune noise, crop, masking, thresholds or seeds on run outcomes.

Run `python3 -B -m unittest test_sensors` from this directory.
