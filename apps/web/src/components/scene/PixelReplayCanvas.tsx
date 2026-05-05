import { useEffect, useRef, useState } from "react";
import type { ReplayFrame } from "../../types/replay";

const TILE = 20;

interface PixelReplayCanvasProps {
  frame?: ReplayFrame;
  playing: boolean;
}

export function PixelReplayCanvas({ frame, playing }: PixelReplayCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [phase, setPhase] = useState(0);

  useEffect(() => {
    if (!playing) {
      return;
    }
    const timer = window.setInterval(() => {
      setPhase((value) => value + 1);
    }, 140);
    return () => window.clearInterval(timer);
  }, [playing]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !frame) {
      return;
    }

    const context = canvas.getContext("2d");
    if (!context) {
      return;
    }

    const dpr = window.devicePixelRatio || 1;
    canvas.width = frame.scene.grid_width * TILE * dpr;
    canvas.height = frame.scene.grid_height * TILE * dpr;
    context.setTransform(dpr, 0, 0, dpr, 0, 0);

    const { palette } = frame.scene;
    context.imageSmoothingEnabled = true;
    context.clearRect(0, 0, canvas.width, canvas.height);

    const bg = context.createLinearGradient(0, 0, 0, frame.scene.grid_height * TILE);
    bg.addColorStop(0, "#dff3ff");
    bg.addColorStop(1, "#f7f2e8");
    context.fillStyle = bg;
    context.fillRect(0, 0, frame.scene.grid_width * TILE, frame.scene.grid_height * TILE);

    for (let y = 0; y < frame.scene.grid_height; y += 1) {
      for (let x = 0; x < frame.scene.grid_width; x += 1) {
        context.fillStyle = (x + y) % 2 === 0 ? palette.ground : shade(palette.ground, -8);
        roundRect(context, x * TILE + 1, y * TILE + 1, TILE - 2, TILE - 2, 6);
        context.fill();
      }
    }

    frame.scene.zones.forEach((zone, index) => {
      context.fillStyle = index % 2 === 0 ? palette.decor : palette.accent;
      roundRect(context, zone.x * TILE, zone.y * TILE, TILE * 2, TILE, 7);
      context.fill();
      context.fillStyle = "#ffffff";
      context.font = "600 10px 'Segoe UI', 'PingFang SC', sans-serif";
      context.fillText(zone.label, zone.x * TILE + 4, zone.y * TILE - 3);
    });

    frame.agents.forEach((agent, index) => {
      const px = agent.x * TILE;
      const py = agent.y * TILE + ((index + phase) % 2);
      drawReplayActor(context, px, py, agent.color, agent.id.replace("student-", "S"));
    });

    frame.highlights?.slice(0, 2).forEach((item, index) => {
      context.fillStyle = index === 0 ? "rgba(255,255,255,0.92)" : "rgba(219,234,254,0.92)";
      roundRect(context, 10, frame.scene.grid_height * TILE - 42 - index * 22, Math.min(frame.scene.grid_width * TILE - 20, 240), 18, 9);
      context.fill();
      context.fillStyle = "#0f172a";
      context.font = "600 11px 'Segoe UI', 'PingFang SC', sans-serif";
      context.fillText(`${item.source}->${item.target}:${item.mode}`, 16, frame.scene.grid_height * TILE - 30 - index * 22);
    });

    context.fillStyle = "rgba(15, 23, 42, 0.72)";
    roundRect(context, 8, 8, 152, 26, 12);
    context.fill();
    context.fillStyle = "#f8fafc";
    context.font = "600 13px 'Segoe UI', 'PingFang SC', sans-serif";
    context.fillText(`${frame.scene.name} | ${frame.time_label}`, 16, 25);

    if (frame.event) {
      context.fillStyle = "#ef4444";
      roundRect(context, frame.scene.grid_width * TILE - 124, 8, 116, 24, 12);
      context.fill();
      context.fillStyle = "#fff7ed";
      context.font = "600 12px 'Segoe UI', 'PingFang SC', sans-serif";
      context.fillText(`EVENT ${frame.event}`, frame.scene.grid_width * TILE - 116, 24);
    }

    if (frame.messages?.length) {
      context.fillStyle = "rgba(15, 23, 42, 0.76)";
      roundRect(context, 8, frame.scene.grid_height * TILE - 32, frame.scene.grid_width * TILE - 16, 22, 11);
      context.fill();
      context.fillStyle = "#e2e8f0";
      context.font = "500 11px 'Segoe UI', 'PingFang SC', sans-serif";
      context.fillText(frame.messages[phase % frame.messages.length].content.slice(0, 60), 14, frame.scene.grid_height * TILE - 17);
    }
  }, [frame, phase]);

  return (
    <div className="pixel-stage">
      <canvas ref={canvasRef} className="pixel-canvas" />
    </div>
  );
}

function shade(hex: string, amount: number) {
  const normalized = hex.replace("#", "");
  const value = Number.parseInt(normalized, 16);
  const r = clamp((value >> 16) + amount);
  const g = clamp(((value >> 8) & 0xff) + amount);
  const b = clamp((value & 0xff) + amount);
  return `rgb(${r}, ${g}, ${b})`;
}

function drawReplayActor(
  context: CanvasRenderingContext2D,
  px: number,
  py: number,
  color: string,
  label: string
) {
  context.fillStyle = "rgba(15,23,42,0.18)";
  context.beginPath();
  context.ellipse(px + 10, py + 18, 7, 3, 0, 0, Math.PI * 2);
  context.fill();

  context.fillStyle = shade(color, -50);
  context.fillRect(px + 7, py + 10, 2, 6);
  context.fillRect(px + 11, py + 10, 2, 6);
  context.fillStyle = color;
  roundRect(context, px + 5, py + 7, 10, 9, 4);
  context.fill();
  context.fillStyle = "#f1c8a8";
  context.beginPath();
  context.arc(px + 10, py + 5, 4, 0, Math.PI * 2);
  context.fill();
  context.fillStyle = shade(color, -75);
  context.beginPath();
  context.arc(px + 10, py + 4, 4.6, Math.PI, Math.PI * 2);
  context.fill();
  context.fillStyle = "#ffffff";
  context.font = "600 10px 'Segoe UI', sans-serif";
  context.textAlign = "center";
  context.fillText(label, px + 10, py + 30);
  context.textAlign = "left";
}

function roundRect(context: CanvasRenderingContext2D, x: number, y: number, width: number, height: number, radius: number) {
  context.beginPath();
  context.moveTo(x + radius, y);
  context.lineTo(x + width - radius, y);
  context.quadraticCurveTo(x + width, y, x + width, y + radius);
  context.lineTo(x + width, y + height - radius);
  context.quadraticCurveTo(x + width, y + height, x + width - radius, y + height);
  context.lineTo(x + radius, y + height);
  context.quadraticCurveTo(x, y + height, x, y + height - radius);
  context.lineTo(x, y + radius);
  context.quadraticCurveTo(x, y, x + radius, y);
  context.closePath();
}

function clamp(value: number) {
  return Math.max(0, Math.min(255, value));
}
