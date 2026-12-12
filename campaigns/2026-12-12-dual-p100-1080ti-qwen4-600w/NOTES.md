# Work log

- User requested exactly 200 W per card (600 W combined) and reported a 540 W wall peak in the earlier 500 W three-card run. Same 800 W PSU and previously confirmed appropriate PCIe cabling. Asked the user to monitor AC again; do not infer wattage at the plug from NVIDIA telemetry.
- Rechecked elevation, GPU UUIDs, driver, x8/x8/x4 links and as-found caps (250/250/330 W). Port 8080 and the native service were offline as found. Separate campaign links back to the completed 500 W topology experiment and does not reopen it.
- Used fresh ABBA with same topology, layer placement and conversation workload. Added GPU power-cap and hardware-brake telemetry and wall-clock intervals for timing-aligned board samples; verified cap readback after every change.
- Finished all 16 timed conversation pairs. At 600 W, mixed aggregate improved 3.4% and short aggregate did not improve. Restored and verified 250/250/330 W; original offline state verified. No launch or Startup changes.
