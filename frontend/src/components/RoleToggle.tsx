"use client";

import React from "react";
import { GraduationCap, ShieldCheck } from "lucide-react";
import { UserRole } from "@/types/chat";
import { cn } from "@/lib/utils";
import { StudentIDPicker } from "./StudentIDPicker";

interface RoleToggleProps {
  currentRole: UserRole;
  onRoleChange: (role: UserRole) => void;
  userId: string;
  onStudentIdChange?: (id: string) => void;
  availableStudentIds?: string[];
  showIdPicker?: boolean;
}

export function RoleToggle({
  currentRole,
  onRoleChange,
  userId,
  onStudentIdChange,
  availableStudentIds,
  showIdPicker = true,
}: RoleToggleProps) {
  const isStudent = currentRole === "student";

  return (
    <div className="flex items-center gap-2">
      {/* Role Switcher Pill */}
      <div className="bg-slate-900/90 p-1 rounded-xl border border-slate-800 flex items-center shadow-xs backdrop-blur-xl">
        <button
          type="button"
          onClick={() => onRoleChange("student")}
          aria-label="Switch to Student role"
          className={cn(
            "flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-all duration-150 cursor-pointer select-none",
            isStudent
              ? "bg-sky-500/20 text-sky-200 border border-sky-500/40 shadow-xs font-semibold"
              : "text-slate-400 hover:text-white hover:bg-white/[0.05]"
          )}
        >
          <GraduationCap className="w-3.5 h-3.5 shrink-0 text-sky-400" />
          <span>Student</span>
        </button>

        <button
          type="button"
          onClick={() => onRoleChange("staff")}
          aria-label="Switch to Staff role"
          className={cn(
            "flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-all duration-150 cursor-pointer select-none",
            !isStudent
              ? "bg-indigo-500/20 text-indigo-200 border border-indigo-500/40 shadow-xs font-semibold"
              : "text-slate-400 hover:text-white hover:bg-white/[0.05]"
          )}
        >
          <ShieldCheck className="w-3.5 h-3.5 shrink-0 text-indigo-400" />
          <span className="hidden sm:inline">Faculty & Staff</span>
          <span className="sm:hidden">Staff</span>
        </button>
      </div>

      {/* User ID Section: Searchable Combobox for Student, Static Chip for Staff */}
      {showIdPicker && (
        <div className="hidden md:flex items-center">
          {isStudent ? (
            <StudentIDPicker
              value={userId}
              onChange={(newId) => onStudentIdChange?.(newId)}
              availableIds={availableStudentIds}
            />
          ) : (
            <div className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl bg-slate-900/90 border border-slate-800 text-xs font-mono text-slate-300 shadow-xs">
              <ShieldCheck className="w-3.5 h-3.5 text-indigo-400 shrink-0" />
              <span className="text-slate-500">ID:</span>
              <span className="text-white font-semibold">{userId}</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
