# Dispatch Guide

How FleetMind dispatchers plan and assign freight.

## Assignment Principles
When choosing a driver for a load, consider in this order:
1. Legal capacity — the driver must have enough Hours of Service (11-hour, 14-hour and 70-hour clocks) to reach pickup and make meaningful progress.
2. Proximity — minimise empty (deadhead) miles from the driver's current location to the pickup.
3. Safety — prefer drivers with safety scores above 90 for high-value, hazmat or critical-priority loads.
4. Service — prefer drivers with strong on-time delivery history for appointment-sensitive customers.
5. Equipment — the trailer type must match the load (dry van, reefer, flatbed, etc.) and its rated capacity must exceed the load weight.

FleetMind's AI dispatch recommendation engine scores drivers using these same factors: proximity (35%), HOS sufficiency (25%), safety (20%), on-time rate (15%) and cycle time (5%).

## Load Priorities
- Critical: same-day or production-line freight. Assign within 30 minutes.
- High: assign within 2 hours.
- Normal: assign by end of shift.
- Low: may be held for better lane balance.

## Deadhead Targets
Keep deadhead under 15% of loaded miles. Deadhead over 150 miles requires team lead approval.

## Rate Benchmarks
FleetMind targets an average linehaul revenue of at least $2.40 per loaded mile. Loads below $2.00 per mile should only be accepted to reposition equipment.

## ETA Planning
Plan at an average of 55 mph including traffic. Add a 30-minute break after 8 hours of driving, and a 10-hour rest whenever the 11-hour or 14-hour limit is reached. FleetMind's ETA prediction applies exactly these rules plus delays from open incidents.

## Load Lifecycle
pending → assigned → at pickup → loaded → in transit → at delivery → delivered. A load can be unassigned only before it is loaded. Cancelled and delivered loads are locked.
