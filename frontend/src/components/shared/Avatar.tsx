import React, { useState } from "react";
import { getUserInitials } from "../../config/designTokens";

interface AvatarProps {
  src?: string | null;
  fullName?: string | null;
  email?: string | null;
  size?: "sm" | "md" | "lg";
  className?: string;
}

const SIZE_CLASSES: Record<NonNullable<AvatarProps["size"]>, string> = {
  sm: "h-8 w-8 text-xs",
  md: "h-10 w-10 text-sm",
  lg: "h-16 w-16 text-lg",
};

/**
 * Displays the user's verified profile picture (e.g. Google profile image)
 * with an automatic clean initials monogram fallback on load failure or absence.
 */
export const Avatar: React.FC<AvatarProps> = ({ src, fullName, email, size = "md", className = "" }) => {
  const [broken, setBroken] = useState(false);
  const initials = getUserInitials(fullName, email);

  if (src && !broken) {
    return (
      <img
        src={src}
        alt={fullName || email || "Citizen profile"}
        onError={() => setBroken(true)}
        referrerPolicy="no-referrer"
        className={`${SIZE_CLASSES[size]} shrink-0 rounded-full border border-[#E2E8F0] object-cover ${className}`}
      />
    );
  }

  return (
    <span
      aria-label={fullName || email || "Citizen initials"}
      className={`${SIZE_CLASSES[size]} inline-flex shrink-0 items-center justify-center rounded-full border border-blue-200 bg-blue-50 font-semibold text-[#2563EB] select-none ${className}`}
    >
      {initials}
    </span>
  );
};
