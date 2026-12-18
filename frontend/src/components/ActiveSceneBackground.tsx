"use client";

import React, { useEffect, useRef } from "react";
import { useTheme } from "@/lib/themeContext";

interface Star {
  x: number;
  y: number;
  vx: number;
  vy: number;
  radius: number;
  alpha: number;
  twinklePeriod: number;
  phase: number;
  color: string;
}

interface NebulaCloud {
  x: number;
  y: number;
  radius: number;
  vx: number;
  vy: number;
  color: string;
}

export function ActiveSceneBackground() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const { themeMeta } = useTheme();

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext("2d", { alpha: true });
    if (!ctx) return;

    const prefersReducedMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)"
    ).matches;

    let animationFrameId: number;
    let width = (canvas.width = window.innerWidth);
    let height = (canvas.height = window.innerHeight);

    const mouse = {
      x: -1000,
      y: -1000,
      radius: 140,
    };

    const isMobile = width < 768;
    const starCount = isMobile ? 40 : 85;

    const stars: Star[] = [];
    const starColors = themeMeta.starColors;
    for (let i = 0; i < starCount; i++) {
      const radius = Math.random() * 1.6 + 0.6;
      stars.push({
        x: Math.random() * width,
        y: Math.random() * height,
        vx: (Math.random() - 0.5) * 0.25,
        vy: (Math.random() - 0.5) * 0.25,
        radius,
        alpha: Math.random() * 0.6 + 0.2,
        twinklePeriod: Math.random() * 3 + 2,
        phase: Math.random() * Math.PI * 2,
        color: starColors[Math.floor(Math.random() * starColors.length)],
      });
    }

    // Floating subtle luminous nebula clouds
    const clouds: NebulaCloud[] = [
      {
        x: width * 0.2,
        y: height * 0.25,
        radius: isMobile ? 220 : 420,
        vx: 0.08,
        vy: 0.06,
        color: themeMeta.nebulaColors[0],
      },
      {
        x: width * 0.8,
        y: height * 0.65,
        radius: isMobile ? 240 : 460,
        vx: -0.07,
        vy: 0.09,
        color: themeMeta.nebulaColors[1],
      },
      {
        x: width * 0.5,
        y: height * 0.9,
        radius: isMobile ? 200 : 380,
        vx: 0.06,
        vy: -0.08,
        color: themeMeta.nebulaColors[2],
      },
    ];

    const handleResize = () => {
      if (!canvas) return;
      width = canvas.width = window.innerWidth;
      height = canvas.height = window.innerHeight;
    };

    const handleMouseMove = (e: MouseEvent) => {
      mouse.x = e.clientX;
      mouse.y = e.clientY;
    };

    const handleMouseLeave = () => {
      mouse.x = -1000;
      mouse.y = -1000;
    };

    window.addEventListener("resize", handleResize, { passive: true });
    window.addEventListener("mousemove", handleMouseMove, { passive: true });
    document.addEventListener("mouseleave", handleMouseLeave);

    let isVisible = !document.hidden;
    const handleVisibilityChange = () => {
      isVisible = !document.hidden;
      if (isVisible) {
        lastTime = performance.now();
        animationFrameId = requestAnimationFrame(render);
      }
    };
    document.addEventListener("visibilitychange", handleVisibilityChange);

    let lastTime = performance.now();

    const render = (time: number) => {
      if (!isVisible) return;

      const dt = Math.min((time - lastTime) / 1000, 0.1);
      lastTime = time;

      ctx.clearRect(0, 0, width, height);

      // 1. Draw glowing nebula clouds
      for (const cloud of clouds) {
        if (!prefersReducedMotion) {
          cloud.x += cloud.vx * (dt * 60);
          cloud.y += cloud.vy * (dt * 60);

          if (cloud.x < -cloud.radius) cloud.x = width + cloud.radius;
          if (cloud.x > width + cloud.radius) cloud.x = -cloud.radius;
          if (cloud.y < -cloud.radius) cloud.y = height + cloud.radius;
          if (cloud.y > height + cloud.radius) cloud.y = -cloud.radius;
        }

        const grad = ctx.createRadialGradient(
          cloud.x,
          cloud.y,
          0,
          cloud.x,
          cloud.y,
          cloud.radius
        );
        grad.addColorStop(0, cloud.color);
        grad.addColorStop(1, "rgba(6, 9, 19, 0)");

        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.arc(cloud.x, cloud.y, cloud.radius, 0, Math.PI * 2);
        ctx.fill();
      }

      // 2. Draw drifting twinkling stars
      const t = time / 1000;
      for (const star of stars) {
        if (!prefersReducedMotion) {
          star.x += star.vx * (dt * 60);
          star.y += star.vy * (dt * 60);

          if (star.x < 0) star.x = width;
          if (star.x > width) star.x = 0;
          if (star.y < 0) star.y = height;
          if (star.y > height) star.y = 0;

          // Parallax repulsion near mouse
          const dx = mouse.x - star.x;
          const dy = mouse.y - star.y;
          const dist = Math.hypot(dx, dy);
          if (dist < mouse.radius && dist > 0) {
            const force = (mouse.radius - dist) / mouse.radius;
            star.x -= (dx / dist) * force * 1.5;
            star.y -= (dy / dist) * force * 1.5;
          }
        }

        const twinkle = Math.sin((t * Math.PI * 2) / star.twinklePeriod + star.phase);
        const currentAlpha = Math.max(0.1, star.alpha + twinkle * 0.25);

        ctx.fillStyle = star.color;
        ctx.globalAlpha = currentAlpha;
        ctx.beginPath();
        ctx.arc(star.x, star.y, star.radius, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalAlpha = 1;

      if (!prefersReducedMotion) {
        animationFrameId = requestAnimationFrame(render);
      }
    };

    animationFrameId = requestAnimationFrame(render);

    return () => {
      cancelAnimationFrame(animationFrameId);
      window.removeEventListener("resize", handleResize);
      window.removeEventListener("mousemove", handleMouseMove);
      document.removeEventListener("mouseleave", handleMouseLeave);
      document.removeEventListener("visibilitychange", handleVisibilityChange);
    };
  }, [themeMeta]);

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0 h-full w-full select-none overflow-hidden"
    >
      {/* 1. Foundational Campus/Cybernetic Wallpaper Background Image */}
      <div
        className={`absolute inset-0 bg-cover bg-center bg-no-repeat mix-blend-luminosity scale-105 transition-all duration-1000 ease-out ${
          themeMeta.isLight ? "opacity-10" : "opacity-25"
        }`}
        style={{
          backgroundImage: "url('/images/bg-main.jpg')",
          filter: themeMeta.isLight
            ? "contrast(95%) brightness(115%)"
            : "contrast(115%) brightness(65%)",
        }}
      />

      {/* 2. Theme-Adaptive Radial Lighting & Vignette Overlay */}
      <div
        className="absolute inset-0 transition-all duration-500"
        style={{
          background: `radial-gradient(ellipse at top, ${themeMeta.radialTop}, ${themeMeta.radialMid} 55%, ${themeMeta.radialEdge} 92%)`,
        }}
      />

      {/* 3. Theme-Adaptive Matrix Grid */}
      <div
        className="absolute inset-0 bg-[size:48px_48px] opacity-70 transition-all duration-500"
        style={{
          backgroundImage: `linear-gradient(to right, ${themeMeta.gridColor} 1px, transparent 1px), linear-gradient(to bottom, ${themeMeta.gridColor} 1px, transparent 1px)`,
        }}
      />

      {/* 4. Active Living Star & Nebula Particle Canvas */}
      <canvas
        ref={canvasRef}
        className="absolute inset-0 h-full w-full"
        style={{
          transform: "translateZ(0)",
          willChange: "transform",
        }}
      />
    </div>
  );
}
