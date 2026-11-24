---
name: 3d_visual_experience
description: Use when designing interactive maps, 3D globe, route animation, port visualization, shipment timelines, geospatial layers or customer presentation mode.
---

# 3D Visual Experience Skill

Create visual experiences that explain logistics, not decorative 3D scenes.

## Core visual components

1. Interactive globe for global route context.
2. Detailed 2D map for road and port-area analysis.
3. Animated route with origin, destination and transshipment points.
4. Planned versus actual route comparison.
5. Time-synchronized shipment timeline.
6. Event markers with expandable evidence.
7. Scenario comparison with alternative routes.
8. Presentation mode optimized for customer meetings.

## Visual encoding

Use consistent visual language for:
- Planned route.
- Actual route.
- Proposed alternative.
- Confirmed disruption.
- Potential risk.
- Unknown or unavailable information.

Include legends and accessible labels.

## 3D port visualization

Only render operationally accurate details when reliable geometry or terminal data is available. Do not fabricate berth occupancy, container yard status, truck queues or port infrastructure.

If detailed data is unavailable, use a clearly labeled illustrative scene.

## Technology guidance

Evaluate MapLibre GL for 2D maps and Three.js / React Three Fiber for 3D scenes. Use deck.gl when large geospatial datasets or animated layers justify it.

Do not force every screen into 3D. Use 3D for global context and 2D for precise operational investigation.

## Performance

- Lazy-load 3D modules.
- Provide 2D fallback.
- Limit geometry and animation complexity.
- Avoid blocking the main interface.
- Support laptop and meeting-room displays.
- Make map layers independently toggleable.
