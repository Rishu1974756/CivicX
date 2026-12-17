import React, { useState } from "react";
import { ArrowRight, Camera, FileText, ImageOff, MapPin } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { formatShortDate } from "../../config/designTokens";
import { useIsDesktop } from "../../hooks/useMediaQuery";
import type { ComplaintRecord } from "../../types/api";
import { StatusBadge } from "../StatusBadge";
import { Button } from "../shared/Button";
import { EmptyState } from "../shared/EmptyState";
import { ComplaintListSkeleton } from "../shared/Skeleton";

interface RecentComplaintsProps {
  complaints: ComplaintRecord[];
  loading: boolean;
}

const ThumbnailCell: React.FC<{ url?: string | null; alt: string }> = ({ url, alt }) => {
  const [broken, setBroken] = useState(false);

  if (!url || broken) {
    return (
      <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl border border-[#E2E8F0] bg-slate-100 text-slate-400">
        <ImageOff className="h-4 w-4" aria-hidden="true" />
      </div>
    );
  }

  return (
    <img
      src={url}
      alt={alt}
      onError={() => setBroken(true)}
      className="h-12 w-12 shrink-0 rounded-xl border border-[#E2E8F0] object-cover bg-slate-100"
    />
  );
};

export const RecentComplaints: React.FC<RecentComplaintsProps> = ({ complaints, loading }) => {
  const navigate = useNavigate();
  const isDesktop = useIsDesktop();

  if (loading) {
    return (
      <section aria-label="Recent complaints loading" className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-base font-bold text-[#0F172A]">Recent Complaints</h3>
        </div>
        <ComplaintListSkeleton rows={3} />
      </section>
    );
  }

  const recent = complaints.slice(0, 5);

  if (recent.length === 0) {
    return (
      <section aria-label="Recent complaints">
        <EmptyState
          icon={FileText}
          title="You haven't reported any issues yet."
          description="Capture a photo of a civic issue such as potholes, overflowing garbage, or open drains to generate and route an official report."
          action={
            <Button type="button" onClick={() => navigate("/report")}>
              <Camera className="h-4 w-4" aria-hidden="true" />
              Report Your First Issue
            </Button>
          }
        />
      </section>
    );
  }

  return (
    <section aria-label="Recent complaints" className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h3 className="text-base sm:text-lg font-bold text-[#0F172A]">Recent Complaints</h3>
          <p className="text-xs text-[#64748B]">Your latest civic reports and current tracking statuses.</p>
        </div>
        <Link
          to="/complaints"
          className="inline-flex items-center gap-1 text-xs sm:text-sm font-semibold text-[#2563EB] hover:text-[#1D4ED8]"
        >
          View All
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Link>
      </div>

      {isDesktop ? (
        <div className="overflow-hidden rounded-2xl border border-[#E2E8F0] bg-white shadow-xs">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-[#E2E8F0] bg-[#F8FAFC] text-xs font-semibold uppercase tracking-wide text-[#64748B]">
              <tr>
                <th className="px-4 py-3">Issue</th>
                <th className="px-4 py-3">Location</th>
                <th className="px-4 py-3">Date</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {recent.map((c) => (
                <tr key={c.internal_complaint_id} className="hover:bg-slate-50/70 transition-colors">
                  <td className="px-4 py-3.5">
                    <div className="flex items-center gap-3">
                      <ThumbnailCell url={c.image_url} alt={c.category_name} />
                      <div className="min-w-0">
                        <p className="truncate font-semibold text-[#0F172A] max-w-[240px]">
                          {c.category_name}
                        </p>
                        <p className="truncate text-xs text-[#64748B] max-w-[240px]">
                          {c.authority_name}
                        </p>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-3.5">
                    <p className="truncate text-xs text-[#0F172A] max-w-[210px]">
                      {c.city || c.address || "GPS Captured"}
                    </p>
                    {c.state ? <p className="truncate text-[11px] text-[#64748B]">{c.state}</p> : null}
                  </td>
                  <td className="px-4 py-3.5 whitespace-nowrap text-xs text-[#64748B]">
                    {formatShortDate(c.created_at)}
                  </td>
                  <td className="px-4 py-3.5 whitespace-nowrap">
                    <StatusBadge status={c.status} />
                  </td>
                  <td className="px-4 py-3.5 text-right whitespace-nowrap">
                    <Link
                      to={`/complaints/${c.internal_complaint_id}`}
                      className="inline-flex items-center gap-1 rounded-lg border border-[#E2E8F0] bg-white px-3 py-1.5 text-xs font-semibold text-[#0F172A] hover:border-blue-300 hover:text-[#2563EB] transition-colors"
                    >
                      View Details
                      <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="space-y-3">
          {recent.map((c) => (
            <Link
              key={c.internal_complaint_id}
              to={`/complaints/${c.internal_complaint_id}`}
              className="block rounded-2xl border border-[#E2E8F0] bg-white p-4 shadow-xs active:scale-[0.99] transition-transform"
            >
              <div className="flex items-start gap-3">
                <ThumbnailCell url={c.image_url} alt={c.category_name} />
                <div className="min-w-0 flex-1">
                  <div className="flex items-start justify-between gap-2">
                    <p className="truncate text-sm font-bold text-[#0F172A]">{c.category_name}</p>
                    <span className="shrink-0 text-[11px] text-[#64748B]">
                      {formatShortDate(c.created_at)}
                    </span>
                  </div>
                  <p className="mt-0.5 truncate text-xs text-[#64748B]">{c.authority_name}</p>
                  <div className="mt-2 flex items-center gap-1 text-xs text-[#64748B]">
                    <MapPin className="h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden="true" />
                    <span className="truncate">{c.city ? `${c.city}${c.state ? `, ${c.state}` : ""}` : c.address}</span>
                  </div>
                  <div className="mt-2.5 flex items-center justify-between gap-2">
                    <StatusBadge status={c.status} />
                    <span className="inline-flex items-center gap-1 text-xs font-semibold text-[#2563EB]">
                      View Details
                      <ArrowRight className="h-3 w-3" aria-hidden="true" />
                    </span>
                  </div>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </section>
  );
};
