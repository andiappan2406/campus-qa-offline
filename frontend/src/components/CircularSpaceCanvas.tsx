"use client";

import React, { useEffect, useRef, useState, useCallback } from "react";
import { RoutingPath } from "@/types/chat";
import { Zap, Database, Search, Cpu, Volume2 } from "lucide-react";

interface NodeData {
  id: RoutingPath;
  name: string;
  shortName: string;
  tag: string;
  orbitRadius: number;
  speed: number;
  currentAngle: number;
  size: number;
  color: string;
  glowColor: string;
  secondaryColor: string;
  sampleQuery: string;
}

interface PulseWave {
  radius: number;
  maxRadius: number;
  alpha: number;
  speed: number;
  color: string;
}

interface StarlightParticle {
  x: number;
  y: number;
  radius: number;
  baseAlpha: number;
  twinkleSpeed: number;
  phase: number;
  color: string;
}

interface CircularSpaceCanvasProps {
  activePath?: RoutingPath | null;
  isSpeaking?: boolean;
  onSelectPath?: (path: RoutingPath) => void;
  onRunSampleQuery?: (query: string, path: RoutingPath) => void;
  className?: string;
  compact?: boolean;
}

export function CircularSpaceCanvas({
  activePath = null,
  isSpeaking = false,
  onSelectPath,
  onRunSampleQuery,
  className = "",
  compact = false,
}: CircularSpaceCanvasProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);

  const [hoveredNode, setHoveredNode] = useState<RoutingPath | null>(null);
  const [tooltipPos, setTooltipPos] = useState<{ x: number; y: number } | null>(null);

  // Soundwave animation intensity
  const speechVolumeRef = useRef<number>(0);

  // Nodes definition
  const nodesRef = useRef<NodeData[]>([
    {
      id: "cache",
      name: "L1 Semantic Cache",
      shortName: "Cache",
      tag: "<10ms Instant Hit",
      orbitRadius: compact ? 65 : 85,
      speed: 0.009,
      currentAngle: 0.8,
      size: compact ? 9 : 12,
      color: "#10b981",
      glowColor: "rgba(16, 185, 129, 0.6)",
      secondaryColor: "#34d399",
      sampleQuery: "What are the hostel check-in timings?",
    },
    {
      id: "sql",
      name: "Relational SQL Engine",
      shortName: "SQL DB",
      tag: "Relational Academic DB",
      orbitRadius: compact ? 110 : 145,
      speed: -0.006,
      currentAngle: 2.4,
      size: compact ? 11 : 14,
      color: "#38bdf8",
      glowColor: "rgba(56, 189, 248, 0.6)",
      secondaryColor: "#7dd3fc",
      sampleQuery: "What is my current attendance in CSE301?",
    },
    {
      id: "vector",
      name: "FastEmbed Vector Space",
      shortName: "Vector",
      tag: "FAISS Similarity Search",
      orbitRadius: compact ? 155 : 205,
      speed: 0.0045,
      currentAngle: 4.2,
      size: compact ? 10 : 13,
      color: "#c084fc",
      glowColor: "rgba(192, 132, 252, 0.6)",
      secondaryColor: "#e879f9",
      sampleQuery: "What is the policy for relative grading and exam cutoffs?",
    },
    {
      id: "llm",
      name: "Neural LLM Synthesizer",
      shortName: "Neural LLM",
      tag: "Generative Reasoning",
      orbitRadius: compact ? 200 : 265,
      speed: -0.0035,
      currentAngle: 5.6,
      size: compact ? 12 : 15,
      color: "#f59e0b",
      glowColor: "rgba(245, 158, 11, 0.6)",
      secondaryColor: "#fbbf24",
      sampleQuery: "Suggest novel ideas for a distributed systems capstone project",
    },
  ]);

  const pulsesRef = useRef<PulseWave[]>([]);
  const starsRef = useRef<StarlightParticle[]>([]);
  const mouseRef = useRef<{ x: number; y: number; isHovering: boolean }>({
    x: -9999,
    y: -9999,
    isHovering: false,
  });

  // Trigger pulse wave along orbit when activePath changes
  useEffect(() => {
    if (!activePath) return;
    const node = nodesRef.current.find((n) => n.id === activePath);
    if (!node) return;

    pulsesRef.current.push({
      radius: 10,
      maxRadius: node.orbitRadius * 1.3,
      alpha: 0.9,
      speed: 2.8,
      color: node.color,
    });
  }, [activePath]);

  // Handle canvas click to trigger path or sample query
  const handleCanvasClick = useCallback(
    (e: React.MouseEvent<HTMLCanvasElement>) => {
      const canvas = canvasRef.current;
      if (!canvas) return;
      const rect = canvas.getBoundingClientRect();
      const clickX = e.clientX - rect.left;
      const clickY = e.clientY - rect.top;

      const centerX = canvas.width / 2;
      const centerY = canvas.height / 2;

      // Check distance to center singularity (toggle voice or default)
      const distToCenter = Math.hypot(clickX - centerX, clickY - centerY);
      if (distToCenter < (compact ? 32 : 44)) {
        if (onRunSampleQuery) {
          onRunSampleQuery("Explain institutional system architecture and grading policy", "vector");
        }
        return;
      }

      // Check if clicked any node
      for (const node of nodesRef.current) {
        const nodeX = centerX + Math.cos(node.currentAngle) * node.orbitRadius;
        const nodeY = centerY + Math.sin(node.currentAngle) * node.orbitRadius;
        const dist = Math.hypot(clickX - nodeX, clickY - nodeY);

        if (dist <= node.size + 16) {
          onSelectPath?.(node.id);
          onRunSampleQuery?.(node.sampleQuery, node.id);

          // Add click explosion pulse
          pulsesRef.current.push({
            radius: 12,
            maxRadius: node.orbitRadius + 40,
            alpha: 1,
            speed: 3.5,
            color: node.color,
          });
          return;
        }
      }
    },
    [compact, onRunSampleQuery, onSelectPath]
  );

  const [hoveredNodeData, setHoveredNodeData] = useState<NodeData | null>(null);

  const handleMouseMove = useCallback((e: React.MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    mouseRef.current = { x, y, isHovering: true };

    const centerX = canvas.width / 2;
    const centerY = canvas.height / 2;

    let found: RoutingPath | null = null;
    let foundNodeData: NodeData | null = null;
    let pos: { x: number; y: number } | null = null;

    for (const node of nodesRef.current) {
      const nodeX = centerX + Math.cos(node.currentAngle) * node.orbitRadius;
      const nodeY = centerY + Math.sin(node.currentAngle) * node.orbitRadius;
      const dist = Math.hypot(x - nodeX, y - nodeY);

      if (dist <= node.size + 14) {
        found = node.id;
        foundNodeData = node;
        pos = { x: nodeX, y: nodeY };
        break;
      }
    }

    setHoveredNode(found);
    setHoveredNodeData(foundNodeData);
    setTooltipPos(pos);
  }, []);

  const handleMouseLeave = useCallback(() => {
    mouseRef.current.isHovering = false;
    setHoveredNode(null);
    setHoveredNodeData(null);
    setTooltipPos(null);
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    const container = containerRef.current;
    if (!canvas || !container) return;

    const ctx = canvas.getContext("2d", { alpha: true });
    if (!ctx) return;

    let animationId: number;
    let width = (canvas.width = container.clientWidth || (compact ? 340 : 640));
    let height = (canvas.height = container.clientHeight || (compact ? 340 : 540));

    // Handle high DPI crisp rendering
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    ctx.scale(dpr, dpr);

    // Initialize stars
    const starCount = compact ? 45 : 90;
    starsRef.current = [];
    for (let i = 0; i < starCount; i++) {
      starsRef.current.push({
        x: Math.random() * width,
        y: Math.random() * height,
        radius: Math.random() * 1.5 + 0.5,
        baseAlpha: Math.random() * 0.6 + 0.2,
        twinkleSpeed: Math.random() * 0.03 + 0.01,
        phase: Math.random() * Math.PI * 2,
        color:
          i % 4 === 0
            ? "#38bdf8"
            : i % 4 === 1
            ? "#c084fc"
            : i % 4 === 2
            ? "#f59e0b"
            : "#ffffff",
      });
    }

    const handleResize = () => {
      if (!container || !canvas) return;
      width = container.clientWidth;
      height = container.clientHeight;
      canvas.width = width * dpr;
      canvas.height = height * dpr;
      ctx.scale(dpr, dpr);
    };

    window.addEventListener("resize", handleResize);

    let time = 0;
    let lastTimestamp = performance.now();

    const render = (now: number) => {
      const dt = Math.min((now - lastTimestamp) / 1000, 0.1);
      lastTimestamp = now;
      time += dt;

      ctx.clearRect(0, 0, width, height);

      const centerX = width / 2;
      const centerY = height / 2;

      // Update simulated voice wave frequency
      if (isSpeaking) {
        speechVolumeRef.current += (Math.sin(time * 12) * 0.35 + 0.65 - speechVolumeRef.current) * 0.15;
      } else {
        speechVolumeRef.current += (0 - speechVolumeRef.current) * 0.1;
      }
      const voiceIntensity = speechVolumeRef.current;

      // 1. Draw Starfield Dust
      for (const star of starsRef.current) {
        const twinkle = Math.sin(time * star.twinkleSpeed * 60 + star.phase);
        const alpha = Math.max(0.08, star.baseAlpha + twinkle * 0.25);

        ctx.fillStyle = star.color;
        ctx.globalAlpha = alpha;
        ctx.beginPath();
        ctx.arc(star.x, star.y, star.radius, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalAlpha = 1;

      // 2. Draw Subtle Parallax Cosmic Nebular Core
      const coreGradient = ctx.createRadialGradient(
        centerX,
        centerY,
        0,
        centerX,
        centerY,
        compact ? 170 : 250
      );
      coreGradient.addColorStop(0, "rgba(56, 189, 248, 0.08)");
      coreGradient.addColorStop(0.4, "rgba(192, 132, 252, 0.04)");
      coreGradient.addColorStop(0.8, "rgba(245, 158, 11, 0.02)");
      coreGradient.addColorStop(1, "rgba(7, 10, 20, 0)");
      ctx.fillStyle = coreGradient;
      ctx.beginPath();
      ctx.arc(centerX, centerY, compact ? 170 : 250, 0, Math.PI * 2);
      ctx.fill();

      // 3. Draw Concentric Circular Orbits
      nodesRef.current.forEach((node) => {
        const isCurrentActive = activePath === node.id;
        const isHovered = hoveredNode === node.id;

        // Orbit circle
        ctx.beginPath();
        ctx.arc(centerX, centerY, node.orbitRadius, 0, Math.PI * 2);
        ctx.strokeStyle = isCurrentActive
          ? node.color
          : isHovered
          ? "rgba(255, 255, 255, 0.3)"
          : "rgba(255, 255, 255, 0.08)";
        ctx.lineWidth = isCurrentActive ? 1.8 : 0.9;
        ctx.setLineDash(isCurrentActive ? [6, 4] : [3, 8]);
        ctx.lineDashOffset = -time * (node.speed > 0 ? 15 : -15);
        ctx.stroke();
        ctx.setLineDash([]); // Reset dash

        // Orbit rotation tick marks (subtle clock ticks)
        const tickCount = compact ? 16 : 24;
        for (let i = 0; i < tickCount; i++) {
          const tickAngle = (i / tickCount) * Math.PI * 2 + time * node.speed * 0.5;
          const tickX1 = centerX + Math.cos(tickAngle) * (node.orbitRadius - 2);
          const tickY1 = centerY + Math.sin(tickAngle) * (node.orbitRadius - 2);
          const tickX2 = centerX + Math.cos(tickAngle) * (node.orbitRadius + 2);
          const tickY2 = centerY + Math.sin(tickAngle) * (node.orbitRadius + 2);

          ctx.beginPath();
          ctx.moveTo(tickX1, tickY1);
          ctx.lineTo(tickX2, tickY2);
          ctx.strokeStyle = isCurrentActive
            ? node.glowColor
            : "rgba(255, 255, 255, 0.06)";
          ctx.lineWidth = 0.7;
          ctx.stroke();
        }
      });

      // 4. Draw Reactive Speech Ripple Waves from Core
      if (voiceIntensity > 0.05) {
        const ringCount = 3;
        for (let r = 0; r < ringCount; r++) {
          const wavePhase = (time * 2.2 + r * 0.33) % 1;
          const waveRadius = 32 + wavePhase * (compact ? 120 : 180);
          const waveAlpha = (1 - wavePhase) * 0.6 * voiceIntensity;

          ctx.beginPath();
          ctx.arc(centerX, centerY, waveRadius, 0, Math.PI * 2);
          ctx.strokeStyle = `rgba(56, 189, 248, ${waveAlpha})`;
          ctx.lineWidth = 1.6;
          ctx.stroke();
        }
      }

      // 5. Draw Triggered Pulse Waves
      for (let p = pulsesRef.current.length - 1; p >= 0; p--) {
        const pulse = pulsesRef.current[p];
        pulse.radius += pulse.speed;
        pulse.alpha -= 0.015;

        if (pulse.alpha <= 0 || pulse.radius >= pulse.maxRadius) {
          pulsesRef.current.splice(p, 1);
          continue;
        }

        ctx.beginPath();
        ctx.arc(centerX, centerY, pulse.radius, 0, Math.PI * 2);
        ctx.strokeStyle = pulse.color;
        ctx.globalAlpha = Math.max(0, pulse.alpha);
        ctx.lineWidth = 2;
        ctx.stroke();
        ctx.globalAlpha = 1;
      }

      // 6. Draw Gravitational Singularity Core (Central Star / Neural Nexus)
      const corePulse = Math.sin(time * 2.5) * 2;
      const coreSize = (compact ? 22 : 30) + (isSpeaking ? voiceIntensity * 6 : corePulse);

      // Core outer glow
      const sunGlow = ctx.createRadialGradient(
        centerX,
        centerY,
        coreSize * 0.2,
        centerX,
        centerY,
        coreSize * 2.8
      );
      if (isSpeaking) {
        sunGlow.addColorStop(0, "rgba(56, 189, 248, 0.9)");
        sunGlow.addColorStop(0.35, "rgba(192, 132, 252, 0.5)");
        sunGlow.addColorStop(0.7, "rgba(56, 189, 248, 0.2)");
        sunGlow.addColorStop(1, "rgba(56, 189, 248, 0)");
      } else {
        sunGlow.addColorStop(0, "rgba(245, 158, 11, 0.85)");
        sunGlow.addColorStop(0.35, "rgba(234, 88, 12, 0.45)");
        sunGlow.addColorStop(0.7, "rgba(192, 132, 252, 0.15)");
        sunGlow.addColorStop(1, "rgba(245, 158, 11, 0)");
      }
      ctx.fillStyle = sunGlow;
      ctx.beginPath();
      ctx.arc(centerX, centerY, coreSize * 2.8, 0, Math.PI * 2);
      ctx.fill();

      // Core solid body
      ctx.beginPath();
      ctx.arc(centerX, centerY, coreSize, 0, Math.PI * 2);
      const sunBody = ctx.createRadialGradient(
        centerX - coreSize * 0.3,
        centerY - coreSize * 0.3,
        0,
        centerX,
        centerY,
        coreSize
      );
      if (isSpeaking) {
        sunBody.addColorStop(0, "#ffffff");
        sunBody.addColorStop(0.4, "#38bdf8");
        sunBody.addColorStop(0.9, "#0284c7");
        sunBody.addColorStop(1, "#0369a1");
      } else {
        sunBody.addColorStop(0, "#fffbeb");
        sunBody.addColorStop(0.4, "#f59e0b");
        sunBody.addColorStop(0.85, "#d97706");
        sunBody.addColorStop(1, "#9a3412");
      }
      ctx.fillStyle = sunBody;
      ctx.fill();

      // Accretion Ring around core
      ctx.beginPath();
      ctx.ellipse(
        centerX,
        centerY,
        coreSize * 1.55,
        coreSize * 0.65,
        time * 0.4,
        0,
        Math.PI * 2
      );
      ctx.strokeStyle = isSpeaking
        ? "rgba(56, 189, 248, 0.7)"
        : "rgba(251, 191, 36, 0.6)";
      ctx.lineWidth = 1.4;
      ctx.stroke();

      // 7. Update and Draw Orbiting Planetary Nodes
      nodesRef.current.forEach((node) => {
        // Increment angle for orbit revolution
        node.currentAngle += node.speed * dt * 60;

        const nodeX = centerX + Math.cos(node.currentAngle) * node.orbitRadius;
        const nodeY = centerY + Math.sin(node.currentAngle) * node.orbitRadius;

        const isCurrentActive = activePath === node.id;
        const isHovered = hoveredNode === node.id;

        // Dynamic node radius with hover scale
        const renderRadius = isHovered
          ? node.size * 1.35
          : isCurrentActive
          ? node.size * 1.25
          : node.size;

        // Connecting orbital tether line to center (very subtle)
        ctx.beginPath();
        ctx.moveTo(centerX, centerY);
        ctx.lineTo(nodeX, nodeY);
        ctx.strokeStyle = isCurrentActive
          ? node.glowColor
          : "rgba(255, 255, 255, 0.04)";
        ctx.lineWidth = isCurrentActive ? 1.2 : 0.6;
        ctx.stroke();

        // Node Outer Halo
        const haloGrad = ctx.createRadialGradient(
          nodeX,
          nodeY,
          0,
          nodeX,
          nodeY,
          renderRadius * 2.5
        );
        haloGrad.addColorStop(0, node.glowColor);
        haloGrad.addColorStop(1, "rgba(0, 0, 0, 0)");
        ctx.fillStyle = haloGrad;
        ctx.beginPath();
        ctx.arc(nodeX, nodeY, renderRadius * 2.5, 0, Math.PI * 2);
        ctx.fill();

        // Node Sphere body
        ctx.beginPath();
        ctx.arc(nodeX, nodeY, renderRadius, 0, Math.PI * 2);
        const sphereGrad = ctx.createRadialGradient(
          nodeX - renderRadius * 0.35,
          nodeY - renderRadius * 0.35,
          1,
          nodeX,
          nodeY,
          renderRadius
        );
        sphereGrad.addColorStop(0, "#ffffff");
        sphereGrad.addColorStop(0.3, node.secondaryColor);
        sphereGrad.addColorStop(0.85, node.color);
        sphereGrad.addColorStop(1, "#050814");
        ctx.fillStyle = sphereGrad;
        ctx.fill();

        // Node rim stroke
        ctx.strokeStyle = isCurrentActive
          ? "#ffffff"
          : "rgba(255, 255, 255, 0.5)";
        ctx.lineWidth = isCurrentActive ? 1.8 : 1;
        ctx.stroke();

        // Mini orbiting satellite moon for each planetary node
        const moonRadius = renderRadius * 0.32;
        const moonOrbit = renderRadius + 8;
        const moonAngle = time * (node.speed > 0 ? -4 : 4) + node.currentAngle * 2;
        const moonX = nodeX + Math.cos(moonAngle) * moonOrbit;
        const moonY = nodeY + Math.sin(moonAngle) * moonOrbit;

        ctx.beginPath();
        ctx.arc(moonX, moonY, moonRadius, 0, Math.PI * 2);
        ctx.fillStyle = "#f8fafc";
        ctx.fill();

        // Node Text Badge
        ctx.font = `600 ${compact ? 9 : 11}px sans-serif`;
        ctx.fillStyle = isCurrentActive ? "#ffffff" : "rgba(241, 245, 249, 0.85)";
        ctx.textAlign = "center";
        ctx.fillText(node.shortName, nodeX, nodeY + renderRadius + (compact ? 12 : 15));
      });

      animationId = requestAnimationFrame(render);
    };

    animationId = requestAnimationFrame(render);

    return () => {
      cancelAnimationFrame(animationId);
      window.removeEventListener("resize", handleResize);
    };
  }, [activePath, isSpeaking, compact, hoveredNode]);

  return (
    <div
      ref={containerRef}
      className={`relative flex items-center justify-center select-none overflow-hidden ${className}`}
    >
      <canvas
        ref={canvasRef}
        onClick={handleCanvasClick}
        onMouseMove={handleMouseMove}
        onMouseLeave={handleMouseLeave}
        className="cursor-pointer w-full h-full block"
        title="Interactive Circular Neural Space: Click any node to test or trigger"
      />

      {/* Center Speaking / Neural Nexus Pulse HUD pill */}
      <div className="absolute pointer-events-none flex flex-col items-center justify-center text-center">
        {isSpeaking ? (
          <div className="px-3 py-1 rounded-full bg-sky-500/20 border border-sky-400/80 backdrop-blur-md shadow-lg shadow-sky-500/20 flex items-center gap-2 text-sky-200 text-xs font-mono animate-pulse">
            <Volume2 className="w-3.5 h-3.5 text-sky-300" />
            <span className="font-semibold tracking-wide uppercase text-[10px]">
              Voice Respond Active
            </span>
          </div>
        ) : (
          <div className="opacity-0 hover:opacity-100 transition-opacity duration-300">
            <span className="text-[10px] font-mono tracking-widest uppercase text-slate-400 bg-slate-900/60 px-2 py-0.5 rounded-full border border-slate-700">
              Nexus
            </span>
          </div>
        )}
      </div>

      {/* Floating Interactive Tooltip when hovering over a planetary node */}
      {hoveredNode && hoveredNodeData && tooltipPos && (
        <div
          className="absolute z-20 pointer-events-none -translate-x-1/2 -translate-y-full mb-3 px-3 py-2 rounded-xl bg-[#0d131f]/95 border border-slate-700 text-slate-100 shadow-2xl backdrop-blur-xl transition-all duration-150 animate-in fade-in zoom-in-95 text-left max-w-xs"
          style={{
            left: `${tooltipPos.x}px`,
            top: `${tooltipPos.y - 12}px`,
          }}
        >
          <div className="flex items-center gap-1.5 mb-1">
            <span
              className="w-2 h-2 rounded-full"
              style={{ backgroundColor: hoveredNodeData.color }}
            />
            <span className="text-xs font-bold text-white">
              {hoveredNodeData.name}
            </span>
          </div>
          <p className="text-[10px] text-slate-300 mb-1.5 font-mono">
            {hoveredNodeData.tag}
          </p>
          <div className="text-[10px] text-sky-300 bg-sky-500/10 p-1.5 rounded-lg border border-sky-500/20">
            Click to query: &ldquo;{hoveredNodeData.sampleQuery}&rdquo;
          </div>
        </div>
      )}
    </div>
  );
}
