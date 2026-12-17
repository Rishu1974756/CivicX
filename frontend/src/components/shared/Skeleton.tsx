import React from "react";

interface SkeletonProps {
  className?: string;
}

export const SkeletonBlock: React.FC<SkeletonProps> = ({ className = "h-4 w-full" }) => (
  <div className={`animate-pulse rounded-lg bg-slate-200/75 ${className}`} aria-hidden="true" />
);

export const ComplaintListSkeleton: React.FC<{ rows?: number }> = ({ rows = 4 }) => (
  <div className="space-y-3" aria-label="Loading complaints">
    {Array.from({ length: rows }).map((_, idx) => (
      <div
        key={idx}
        className="flex items-center gap-4 rounded-2xl border border-[#E2E8F0] bg-white p-4 shadow-xs"
      >
        <SkeletonBlock className="h-16 w-16 shrink-0 rounded-xl" />
        <div className="min-w-0 flex-1 space-y-2">
          <SkeletonBlock className="h-4 w-48 max-w-[70%]" />
          <SkeletonBlock className="h-3.5 w-72 max-w-[90%]" />
          <div className="flex gap-2 pt-1">
            <SkeletonBlock className="h-5 w-20 rounded-full" />
            <SkeletonBlock className="h-5 w-24 rounded-full" />
          </div>
        </div>
        <SkeletonBlock className="hidden sm:block h-9 w-24 rounded-xl" />
      </div>
    ))}
  </div>
);

export const DashboardStatsSkeleton: React.FC = () => (
  <div className="grid grid-cols-2 gap-3 lg:grid-cols-4" aria-hidden="true">
    {Array.from({ length: 4 }).map((_, idx) => (
      <div key={idx} className="rounded-2xl border border-[#E2E8F0] bg-white p-4">
        <SkeletonBlock className="h-3.5 w-24" />
        <SkeletonBlock className="mt-3 h-7 w-14" />
      </div>
    ))}
  </div>
);
