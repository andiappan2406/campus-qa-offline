import React from "react";

interface LogoProps {
  className?: string;
  size?: number;
}

export const Logo: React.FC<LogoProps> = ({ className = "", size = 36 }) => {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-label="Amypo Intelligence Crest Logo"
    >
      <defs>
        {/* Background shield gradient */}
        <linearGradient id="shieldGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#0B132B" />
          <stop offset="50%" stopColor="#1C2541" />
          <stop offset="100%" stopColor="#0F172A" />
        </linearGradient>

        {/* Gold radiant metallic gradient */}
        <linearGradient id="goldGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#FDE68A" />
          <stop offset="45%" stopColor="#F59E0B" />
          <stop offset="100%" stopColor="#D97706" />
        </linearGradient>

        {/* Plasma cyan energetic glow */}
        <linearGradient id="plasmaGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#38BDF8" />
          <stop offset="100%" stopColor="#818CF8" />
        </linearGradient>

        {/* Ambient shadow */}
        <filter id="logoGlow" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="2" stdDeviation="3" floodColor="#F59E0B" floodOpacity="0.3" />
        </filter>
      </defs>

      {/* Hexagonal Shield Foundation */}
      <path
        d="M32 4 L56 16 V38 C56 50 32 60 32 60 C32 60 8 50 8 38 V16 Z"
        fill="url(#shieldGrad)"
        stroke="url(#goldGrad)"
        strokeWidth="2.2"
        strokeLinejoin="round"
      />

      {/* Inner geometric crest border */}
      <path
        d="M32 9 L51 19 V36 C51 45.5 32 54 32 54 C32 54 13 45.5 13 36 V19 Z"
        fill="none"
        stroke="rgba(245, 158, 11, 0.22)"
        strokeWidth="1.2"
        strokeLinejoin="round"
      />

      {/* Neural Core Star / Diamond Prism */}
      <g filter="url(#logoGlow)">
        {/* Academic Mortarboard & Compassion Star Hybrid */}
        <path
          d="M32 17 L44 24 L32 31 L20 24 Z"
          fill="url(#goldGrad)"
        />
        <path
          d="M24 27 V33.5 C24 35.8 27.5 37.8 32 37.8 C36.5 37.8 40 35.8 40 33.5 V27"
          fill="none"
          stroke="url(#goldGrad)"
          strokeWidth="1.8"
          strokeLinecap="round"
        />
      </g>

      {/* Plasma Quantum Core Nodes (Intelligence Network) */}
      <circle cx="32" cy="45" r="2.8" fill="url(#plasmaGrad)" />
      <circle cx="23" cy="42" r="1.8" fill="url(#goldGrad)" />
      <circle cx="41" cy="42" r="1.8" fill="url(#goldGrad)" />

      {/* Constellation Link Vectors */}
      <line x1="23" y1="42" x2="32" y2="45" stroke="url(#goldGrad)" strokeWidth="1" strokeOpacity="0.7" />
      <line x1="41" y1="42" x2="32" y2="45" stroke="url(#goldGrad)" strokeWidth="1" strokeOpacity="0.7" />
      <line x1="32" y1="37.8" x2="32" y2="42.2" stroke="url(#plasmaGrad)" strokeWidth="1.2" strokeDasharray="1 1.5" />
    </svg>
  );
};
