import React, { useState } from "react";
import { ArrowRight, ImageOff, MapPin } from "lucide-react";
import { Link } from "react-router-dom";
import { formatShortDate } from "../../config/designTokens";
import type { ComplaintRecord } from "../../types/api";
import { IntegrationMethodBadge, SeverityBadge, StatusBadge } from "../StatusBadge";

interface ComplaintCardProps {
  complaint: ComplaintRecord;
}

export const ComplaintCard: React.FC<ComplaintCardProps> = ({ complaint }) => {
  const [imgBroken, setImgBroken] = useState(false);

  return (
    <Link
      to={`/complaints/${complaint.internal_complaint_id}`}
      className="block rounded-2xl border border-[#E2E8F0] bg-white p-4 shadow-xs transition-all hover:border-blue-300 active:scale-[0.99]"
    >
      <div className="flex items-start gap-3.5">
        {complaint.image_url && !imgBroken ? (
          <img
            src={complaint.image_url}
            alt={complaint.category_name}
            onError={() => setImgBroken(true)}
            className="h-16 w-16 shrink-0 rounded-xl border border-[#E2E8F0] object-cover bg-slate-100"
          />
        ) : (
          <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-xl border border-[#E2E8F0] bg-slate-100 text-slate-400">
            <ImageOff className="h-5 w-5" aria-hidden="true" />
          </div>
        )}

        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="flex items-start justify-between gap-2">
            <h3 className="truncate text-sm font-bold text-[#0F172A]">{complaint.category_name}</h3>
            <span className="shrink-0 text-[11px] font-medium text-[#64748B]">
              {formatShortDate(complaint.created_at)}
            </span>
          </div>

          <p className="truncate text-xs text-[#64748B]">{complaint.authority_name}</p>

          <p className="flex items-center gap-1 text-xs text-[#64748B]">
            <MapPin className="h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden="true" />
            <span className="truncate">
              {complaint.city ? `${complaint.city}${complaint.state ? `, ${complaint.state}` : ""}` : complaint.address}
            </span>
          </p>

          <div className="flex flex-wrap items-center gap-1.5 pt-1">
            <StatusBadge status={complaint.status} />
            <SeverityBadge severity={complaint.severity} />
            <IntegrationMethodBadge method={complaint.submission_method} />
          </div>

          <div className="flex items-center justify-between border-t border-slate-100 pt-2 text-[11px]">
            <span className="font-mono text-[#64748B] truncate">
              {complaint.government_id
                ? `Gov ID: ${complaint.government_id}`
                : complaint.reference_number || complaint.internal_complaint_id}
            </span>
            <span className="inline-flex shrink-0 items-center gap-1 font-semibold text-[#2563EB]">
              Details
              <ArrowRight className="h-3 w-3" aria-hidden="true" />
            </span>
          </div>
        </div>
      </div>
    </Link>
  );
};
