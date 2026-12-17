import React, { useState } from "react";
import { ArrowRight, ImageOff } from "lucide-react";
import { Link } from "react-router-dom";
import { formatShortDate } from "../../config/designTokens";
import type { ComplaintRecord } from "../../types/api";
import { IntegrationMethodBadge, SeverityBadge, StatusBadge } from "../StatusBadge";

const TableThumb: React.FC<{ url?: string | null; alt: string }> = ({ url, alt }) => {
  const [broken, setBroken] = useState(false);

  if (!url || broken) {
    return (
      <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-[#E2E8F0] bg-slate-100 text-slate-400">
        <ImageOff className="h-4 w-4" aria-hidden="true" />
      </div>
    );
  }
  return (
    <img
      src={url}
      alt={alt}
      onError={() => setBroken(true)}
      className="h-11 w-11 shrink-0 rounded-xl border border-[#E2E8F0] object-cover bg-slate-100"
    />
  );
};

interface ComplaintTableProps {
  complaints: ComplaintRecord[];
}

export const ComplaintTable: React.FC<ComplaintTableProps> = ({ complaints }) => {
  return (
    <div className="hidden md:block overflow-x-auto rounded-3xl border border-[#E2E8F0] bg-white shadow-xs">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-[#E2E8F0] bg-[#F8FAFC] text-xs font-semibold uppercase tracking-wide text-[#64748B]">
          <tr>
            <th className="px-5 py-3.5">Issue &amp; Authority</th>
            <th className="px-4 py-3.5">Location</th>
            <th className="px-4 py-3.5">Reference IDs</th>
            <th className="px-4 py-3.5">Channel</th>
            <th className="px-4 py-3.5">Status</th>
            <th className="px-5 py-3.5 text-right">Action</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {complaints.map((c) => (
            <tr key={c.internal_complaint_id} className="hover:bg-slate-50/70 transition-colors">
              <td className="px-5 py-4">
                <div className="flex items-center gap-3">
                  <TableThumb url={c.image_url} alt={c.category_name} />
                  <div className="min-w-0">
                    <Link
                      to={`/complaints/${c.internal_complaint_id}`}
                      className="block truncate font-bold text-[#0F172A] hover:text-[#2563EB] max-w-[230px]"
                    >
                      {c.category_name}
                    </Link>
                    <p className="truncate text-xs text-[#64748B] max-w-[230px]">{c.authority_name}</p>
                    <div className="mt-1 flex items-center gap-2">
                      <SeverityBadge severity={c.severity} />
                      <span className="text-[11px] text-[#64748B]">{formatShortDate(c.created_at)}</span>
                    </div>
                  </div>
                </div>
              </td>
              <td className="px-4 py-4">
                <p className="truncate text-xs font-medium text-[#0F172A] max-w-[180px]">
                  {c.city || c.address}
                </p>
                <p className="truncate text-[11px] text-[#64748B] max-w-[180px]">
                  {c.state || `${c.latitude.toFixed(4)}, ${c.longitude.toFixed(4)}`}
                </p>
              </td>
              <td className="px-4 py-4 font-mono text-xs">
                <p className="font-semibold text-[#0F172A]">{c.reference_number || c.internal_complaint_id}</p>
                {c.government_id ? (
                  <p className="mt-0.5 text-[11px] font-semibold text-[#059669]">Gov: {c.government_id}</p>
                ) : (
                  <p className="mt-0.5 text-[11px] text-[#64748B]">No Gov ID yet</p>
                )}
              </td>
              <td className="px-4 py-4 whitespace-nowrap">
                <IntegrationMethodBadge method={c.submission_method} />
              </td>
              <td className="px-4 py-4 whitespace-nowrap">
                <StatusBadge status={c.status} />
              </td>
              <td className="px-5 py-4 text-right whitespace-nowrap">
                <Link
                  to={`/complaints/${c.internal_complaint_id}`}
                  className="inline-flex items-center gap-1 rounded-xl border border-[#E2E8F0] bg-white px-3 py-1.5 text-xs font-semibold text-[#0F172A] hover:border-blue-300 hover:text-[#2563EB]"
                >
                  Open
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
