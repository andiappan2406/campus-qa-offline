"use client";

import { useState, useEffect, useRef, useCallback } from "react";

/**
 * Cleans markdown formatting to produce natural spoken speech.
 */
export function cleanTextForSpeech(markdown: string): string {
  if (!markdown) return "";

  return (
    markdown
      // Remove code blocks
      .replace(/```[\s\S]*?```/g, "Code block omitted.")
      // Remove inline code
      .replace(/`([^`]+)`/g, "$1")
      // Remove markdown images and links: [text](url) -> text
      .replace(/!\[([^\]]*)\]\([^)]*\)/g, "$1")
      .replace(/\[([^\]]+)\]\([^)]*\)/g, "$1")
      // Remove headers #, ##, etc.
      .replace(/^#{1,6}\s+/gm, "")
      // Remove blockquotes >
      .replace(/^>\s+/gm, "")
      // Remove bold and italic markers
      .replace(/\*\*([^*]+)\*\*/g, "$1")
      .replace(/\*([^*]+)\*/g, "$1")
      .replace(/__([^_]+)__/g, "$1")
      .replace(/_([^_]+)_/g, "$1")
      // Clean up bullet lists: - item or * item
      .replace(/^[\*\-]\s+/gm, "")
      // Clean up numbered lists: 1. item
      .replace(/^\d+\.\s+/gm, "")
      // Remove horizontal rules
      .replace(/^[-*_]{3,}\s*$/gm, "")
      // Remove html tags if any
      .replace(/<[^>]+>/g, "")
      // Normalize multiple spaces/newlines
      .replace(/\s+/g, " ")
      .trim()
  );
}

export interface VoiceResponseController {
  isSpeaking: boolean;
  currentSpeakingId: string | null;
  isSupported: boolean;
  autoSpeak: boolean;
  setAutoSpeak: (val: boolean | ((prev: boolean) => boolean)) => void;
  speak: (text: string, messageId?: string) => void;
  stop: () => void;
  toggle: (text: string, messageId?: string) => void;
}

export function useVoiceResponse(): VoiceResponseController {
  const [isSpeaking, setIsSpeaking] = useState<boolean>(false);
  const [currentSpeakingId, setCurrentSpeakingId] = useState<string | null>(null);
  const [isSupported, setIsSupported] = useState<boolean>(true);
  const [autoSpeak, setAutoSpeakState] = useState<boolean>(() => {
    if (typeof window === "undefined") return false;
    try {
      const stored = localStorage.getItem("amypo_auto_voice");
      return stored !== null ? stored === "true" : false;
    } catch {
      return false;
    }
  });

  const bestVoiceRef = useRef<SpeechSynthesisVoice | null>(null);
  const currentUtteranceRef = useRef<SpeechSynthesisUtterance | null>(null);

  useEffect(() => {
    if (typeof window === "undefined") return;

    if (!("speechSynthesis" in window)) {
      const timer = setTimeout(() => setIsSupported(false), 0);
      return () => clearTimeout(timer);
    }

    const updateVoices = () => {
      const voices = window.speechSynthesis.getVoices().filter((voice) => voice.localService);
      if (voices.length === 0) return;

      // Prioritize natural English voices
      const preferred =
        voices.find(
          (v) =>
            v.lang.startsWith("en") &&
            (v.name.includes("Natural") ||
              v.name.includes("Google") ||
              v.name.includes("Samantha") ||
              v.name.includes("Daniel") ||
              v.name.includes("Karen") ||
              v.name.includes("Alex"))
        ) ||
        voices.find((v) => v.lang.startsWith("en")) ||
        voices[0];

      bestVoiceRef.current = preferred || null;
    };

    updateVoices();
    if (window.speechSynthesis.onvoiceschanged !== undefined) {
      window.speechSynthesis.onvoiceschanged = updateVoices;
    }

    return () => {
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  const setAutoSpeak = useCallback((val: boolean | ((prev: boolean) => boolean)) => {
    setAutoSpeakState((prev) => {
      const next = typeof val === "function" ? val(prev) : val;
      try {
        localStorage.setItem("amypo_auto_voice", String(next));
      } catch {
        // Ignore localStorage error
      }
      return next;
    });
  }, []);

  const stop = useCallback(() => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    try {
      window.speechSynthesis.cancel();
    } catch {
      // Ignore
    }
    setIsSpeaking(false);
    setCurrentSpeakingId(null);
    currentUtteranceRef.current = null;
  }, []);

  const speak = useCallback(
    (text: string, messageId?: string) => {
      if (typeof window === "undefined" || !("speechSynthesis" in window)) return;

      // Always cancel active speech before starting new
      window.speechSynthesis.cancel();

      const spokenText = cleanTextForSpeech(text);
      if (!spokenText) {
        setIsSpeaking(false);
        setCurrentSpeakingId(null);
        return;
      }

      const voice = bestVoiceRef.current;
      if (!voice) return;
      const utterance = new SpeechSynthesisUtterance(spokenText);
      utterance.voice = voice;
      utterance.rate = 1.05;
      utterance.pitch = 1.0;

      utterance.onstart = () => {
        setIsSpeaking(true);
        setCurrentSpeakingId(messageId || "active");
      };

      utterance.onend = () => {
        setIsSpeaking(false);
        setCurrentSpeakingId(null);
        currentUtteranceRef.current = null;
      };

      utterance.onerror = (e) => {
        // "interrupted" or "canceled" are standard when stop() is called
        if (e.error !== "interrupted" && e.error !== "canceled") {
          console.warn("Speech synthesis notice:", e.error);
        }
        setIsSpeaking(false);
        setCurrentSpeakingId(null);
        currentUtteranceRef.current = null;
      };

      currentUtteranceRef.current = utterance;
      window.speechSynthesis.speak(utterance);
    },
    []
  );

  const toggle = useCallback(
    (text: string, messageId?: string) => {
      const targetId = messageId || "active";
      if (isSpeaking && currentSpeakingId === targetId) {
        stop();
      } else {
        speak(text, targetId);
      }
    },
    [isSpeaking, currentSpeakingId, speak, stop]
  );

  return {
    isSpeaking,
    currentSpeakingId,
    isSupported,
    autoSpeak,
    setAutoSpeak,
    speak,
    stop,
    toggle,
  };
}
