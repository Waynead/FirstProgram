# Campus MAS Platform

`Campus MAS Platform` is a graduation project scaffold for a visual multi-agent campus simulation platform focused on psychological-state evolution, event injection, experiment replay, and pixel-style animated visualization.

## Tech Stack

- Web: React + Vite + TypeScript + Ant Design + ECharts
- API: FastAPI
- Simulation: Python modular engine
- Data: JSON outputs + structured config files

## Layout

- `apps/web`: visualization website
- `apps/api`: backend API
- `apps/worker`: async worker placeholder
- `packages/simulation-core`: simulation engine
- `configs`: scenes, events, experiments, prompts
- `data/outputs`: run outputs

## Quick Start

### API

```bash
cd apps/api
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Web

```bash
cd apps/web
npm install
npm run dev
```

### Local Demo

```bash
python scripts/run_local.py
```

## LLM Dialogue Setup

Real dialogue now supports an OpenAI-compatible API. If no key is configured, the project falls back to local rule-based replies.

Set these environment variables before starting the API:

```bash
set CAMPUS_LLM_API_KEY=your_key
set CAMPUS_LLM_BASE_URL=https://api.openai.com/v1
set CAMPUS_LLM_MODEL=gpt-4o-mini
```

For Alibaba Bailian / DashScope, the project now supports these by default:

```bash
set DASHSCOPE_API_KEY=your_key
set DASHSCOPE_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
set DASHSCOPE_MODEL=qwen3-max
```

If `DASHSCOPE_API_KEY` is present, the dialogue service can use `qwen3-max` through the compatible API.

## Current Demo Features

- Experiment configuration and run creation
- FastAPI result endpoints
- Scene, event, and experiment YAML configuration
- Structured behavior, dialogue, mental-state, and relation outputs
- Pixel-style replay page for campus simulation playback
- Real-time pixel interaction mode with dialogue input, intervention controls, and causal trace
