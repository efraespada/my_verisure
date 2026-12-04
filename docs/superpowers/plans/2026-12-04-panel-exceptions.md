# Reported panel exceptions

1. Extend the existing status poll with the optional official exception selection. Preserve alarm state on diagnostic-only resolver errors and cache the removal of selections rejected by the provider schema. Keep command preflight on its mandatory status selection.
2. Classify bounded exception rows with the official codes. Move the result out of the alarm zones into an expiring in-memory receipt tied to the installation and current provider session. Keep missing, stale, partial and explicitly empty readings distinguishable.
3. Use a private, uncacheable Home Assistant response for the existing receipt. Expose one view through the panel and native installation card. Keep diagnostics out of recorder state, automation payloads, the management catalog and logs.
4. Verify the policy and request shape, Home Assistant admission and time limits, and the compiled panel using synthetic data. Record official contract evidence separately from household measurements.
