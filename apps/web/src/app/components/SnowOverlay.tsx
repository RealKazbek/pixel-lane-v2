"use client";

import React, { useEffect, useRef } from "react";

export type SnowIntensity = "off" | "light" | "medium" | "heavy";

interface Props {
  intensity: SnowIntensity;
}

const PARTICLE_COUNTS: Record<SnowIntensity, number> = {
  off: 0,
  light: 45,
  medium: 110,
  heavy: 200,
};

export default function SnowOverlay({ intensity }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const count = PARTICLE_COUNTS[intensity];
    if (count === 0) return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let animId = 0;
    const resize = () => {
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
    };
    resize();
    window.addEventListener("resize", resize);

    const flakes = Array.from({ length: count }, (_, i) => ({
      x: ((i * 97) % 1000) / 1000 * canvas.width,
      y: ((i * 53) % 1000) / 1000 * canvas.height,
      r: 1.2 + (i % 4) * 0.6,
      vy: 0.8 + (i % 5) * 0.35,
      vx: ((i % 3) - 1) * 0.3,
    }));

    const render = () => {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.fillStyle = "rgba(241, 245, 249, 0.75)";
      ctx.beginPath();
      for (const f of flakes) {
        f.y += f.vy;
        f.x += f.vx;
        if (f.y > canvas.height) {
          f.y = -4;
          f.x = (f.x + canvas.width) % canvas.width;
        }
        ctx.moveTo(f.x, f.y);
        ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
      }
      ctx.fill();
      animId = requestAnimationFrame(render);
    };
    animId = requestAnimationFrame(render);

    return () => {
      cancelAnimationFrame(animId);
      window.removeEventListener("resize", resize);
    };
  }, [intensity]);

  if (intensity === "off") return null;

  return (
    <canvas
      ref={canvasRef}
      className="pointer-events-none fixed inset-x-0 bottom-0 top-14 z-40"
      aria-hidden="true"
    />
  );
}
