# SentinelOS AI/ML Smart OS TODO

This is the implementation roadmap for the 40-feature AI/ML Smart OS concept. The `AI/ML OS Lab` now calls `core.smart_os.SmartOSManager`, which performs real safe local OS/file/process/hardware probes and real local actions where appropriate. Privileged or destructive operations remain guarded plans unless explicit operator approval is added.

## Milestone 1 - PyQt6 Showcase Features

- [x] 1. Context-Aware Virtual Assistant - AI rail can inspect the current SentinelOS desktop state and answer with that context.
- [x] 2. Cross-App Intelligence - AI rail can reason over demo Notes, Calendar, and Mail context for scheduling and smart replies.
- [x] 3. Semantic Search - AI rail supports `find ...` / `search ...` over local docs, logs, reports, and config files.
- [x] 4. Dynamic Layouts & Suggestions - Smart OS Lab suggests app layouts for exhibition, scan, report, and recovery workflows.
- [x] 5. Smart Clipboard & Text Prediction - Smart OS Lab demonstrates command/text predictions and clipboard guard policy.
- [x] 6. Dynamic Theme & Audio - Smart OS Lab demonstrates ambient-aware theme and presentation audio profiles.
- [x] 19. Visual Intelligence - Smart OS Lab defines the screen/camera OCR, translation, math, and object-label pipeline.
- [x] 20. Smart Noise & Visual Cancellation - Smart OS Lab demonstrates denoise, blur, and fallback call-cleanup policy.
- [x] 21. Real-Time Live Captioning & Translation - Smart OS Lab checks STT/caption readiness and translation handoff.
- [x] 22. Automated Categorization - Smart OS Lab classifies demo file names into reports, media, code, archives, and evidence.
- [x] 23. Smart Summarization & Extraction - Smart OS Lab extracts sample dates, tasks, and contacts from report/email context.
- [x] 40. Desktop UI Notifications - Smart OS Lab queues in-app notification decisions for AI actions.

## Milestone 2 - OS Monitoring & Optimization Demos

- [x] 7. Proactive CPU & RAM Allocation - Smart OS Lab reads live load and recommends allocation policy.
- [x] 8. Intelligent Thermal & Battery Management - Smart OS Lab checks thermal/battery support and recommends charging policy.
- [x] 9. Storage & Readahead Techniques - Smart OS Lab ranks likely files to stage for active workflows.
- [x] 10. Smart Background Throttling - Smart OS Lab identifies heavy processes and recommends throttling without changing priorities.
- [x] 11. Intelligent Disk Layering - Smart OS Lab classifies hot and cold project data for tier placement.
- [x] 12. Memory Compression AI - Smart OS Lab reads memory pressure and recommends compression before swapping.
- [x] 13. Cache Policy AI - Smart OS Lab chooses LRU/FIFO and cache size from workload shape.
- [x] 28. Smart Startup Optimization - Smart OS Lab reviews boot profile and deferred app launch policy.
- [x] 34. Predictive OOM Management Daemon - Smart OS Lab reads psutil memory pressure and arms/readies OOM policy.
- [x] 35. Intelligent Governor Dynamic Switching - Smart OS Lab reads CPU governor files where available and recommends policy.
- [x] 39. ML User Behavior Prediction - Smart OS Lab uses a lightweight CPU/RAM trend prediction for policy recommendation.

## Milestone 3 - Security & Recovery

- [x] 14. On-Device Inference - Smart OS Lab routes sensitive tasks through local-first inference policy.
- [x] 15. Continuous Behavioral Authentication - Smart OS Lab demonstrates behavior confidence scoring.
- [x] 16. Proactive Threat Detection - Smart OS Lab scans a read-only process snapshot for suspicious patterns.
- [x] 17. Zero-Day Exploit Blockers - Smart OS Lab simulates ransomware-like rename/entropy detection.
- [x] 18. Intelligent Update Rollbacks - Smart OS Lab tracks update health and rollback readiness.
- [x] 24. Predictive Driver Isolation - Smart OS Lab checks kernel-log availability and driver restart policy.
- [x] 25. Automated Registry & Config Repair - Smart OS Lab checks config tracking and snapshot repair readiness.
- [x] 26. Dynamic Dependency Resolution - Smart OS Lab maps pyproject/shell.nix dependency ownership.
- [x] 27. Contextual Junk Cleanup - Smart OS Lab scores cleanup candidates without deleting files.
- [x] 29. Proactive Ransomware Recovery - Smart OS Lab simulates delta-backup recovery decisions.

## Milestone 4 - HP/Kali Hardware Modules

- [x] 30. Predictive Thermal Throttling - Smart OS Lab checks thermal zones and recommends proactive throttle policy.
- [x] 31. Battery Cycle Intelligence - Smart OS Lab checks battery devices and plans 80% overnight charging.
- [x] 32. Microkernel-inspired Driver Isolation - Smart OS Lab models user-space driver supervision and restart hooks.
- [x] 33. Smart Peripheral Handshake - Smart OS Lab checks USB visibility and plans peripheral profile preloading.
- [x] 36. HP Fan Predictive Control - Smart OS Lab checks fan sysfs visibility and stays read-only when unsupported.
- [x] 37. Automated Driver Recovery Module - Smart OS Lab checks dmesg availability for WiFi crash recovery signatures.
- [x] 38. Smart Autonomic Cleaner - Smart OS Lab reports cache/apt cleanup candidates without deleting files.

## One-by-One Runner

The `AI/ML OS Lab` app in the SentinelOS taskbar runs these features sequentially with `Run Next Feature`. It starts at feature 1, advances through feature 40, updates progress, and records a per-feature execution log. `Run Remaining Features` completes only the unfinished modules from the current cursor, while `Run All Safe Demos` remains available for exhibition speed runs.

## Implementation Rule

Build one item at a time. Each completed item should have a visible UI surface, a real safe backend operation where possible, a fallback on unsupported hardware, and a focused verification command.
