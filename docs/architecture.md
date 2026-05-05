# Architecture Overview

The platform uses four layers:

1. Web visualization layer
2. FastAPI orchestration layer
3. Multi-agent simulation engine
4. Structured data and replay outputs

## Agent Runtime

The current agent runtime has been upgraded from a flat state object to a structured internal model:

- perception
- psychology
- memory
- decision
- action

A lightweight scene-level `message_bus` now supports broadcast and direct messages so that each simulation step can expose observable inter-agent communication.
