import React from "react";
import { Building2, Camera, Compass, ExternalLink, FileCheck2, ShieldAlert } from "lucide-react";
import { Link } from "react-router-dom";

const GUIDES = [
  {
    icon: Camera,
    title: "1. Capturing a Clear Issue Photo",
    body: "Hold your phone steady in good lighting so the public problem (pothole, garbage dump, open manhole, broken drain) fills the frame. CivicX automatically strips personal EXIF metadata before processing.",
  },
  {
    icon: Compass,
    title: "2. GPS Location & Manual Adjustment",
    body: "Allow location permission when reporting at the scene so authorities know where to dispatch crews. If GPS is denied or you are reporting from another spot, use 'Edit Location Details' to enter or refine coordinates and street name.",
  },
  {
    icon: FileCheck2,
    title: "3. Direct API vs Official Email vs Portal Handoff",
    body: "Direct API integrations register your ticket directly with the government platform when configured. For portals without an open API, CivicX prepares an Official Portal Handoff package or sends an Official Grievance Email where accepted.",
  },
  {
    icon: ShieldAlert,
    title: "4. Important Citizen Independence Notice",
    body: "CivicX is an independent civic-tech tool designed to simplify grievance reporting. It is not an official government department and never bypasses portal authentication, CAPTCHAs, or official verification.",
  },
];

const FAQ_ITEMS = [
  {
    q: "Does sending an Official Email guarantee an official government complaint ID?",
    a: "No. Sending an official grievance email delivers your formatted complaint and evidence link to the authority's inbox, but an official ticket ID is only generated if that government authority issues one.",
  },
  {
    q: "Why does CivicX show 'Awaiting Citizen Action' on some authorities?",
    a: "Municipalities that require citizens to log in directly on their own web portal (such as state portal handoffs) are never bypassed. CivicX gives you the pre-formatted text, category code, and official portal link so you can submit in seconds.",
  },
  {
    q: "Can I edit the AI-generated complaint before submitting?",
    a: "Yes. On Step 3 (Review), you can edit the formal complaint text, refine street/city/landmark fields, or switch among verified eligible authorities before clicking 'Yes — Confirm & Submit'.",
  },
];

export const HelpSupportPage: React.FC = () => {
  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-xl sm:text-2xl font-bold tracking-tight text-[#0F172A]">Help &amp; Citizen Guide</h2>
          <p className="text-xs sm:text-sm text-[#64748B]">
            Practical guidance on photographing issues, GPS accuracy, submission channels, and tracking.
          </p>
        </div>
        <Link
          to="/services"
          className="inline-flex items-center gap-1.5 rounded-xl border border-[#E2E8F0] bg-white px-4 py-2 text-xs sm:text-sm font-semibold text-[#0F172A] hover:border-blue-300 hover:text-[#2563EB]"
        >
          <Building2 className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
          Browse Supported Services
        </Link>
      </div>

      <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {GUIDES.map((item) => {
          const Icon = item.icon;
          return (
            <article key={item.title} className="rounded-3xl border border-[#E2E8F0] bg-white p-5 shadow-xs space-y-2.5">
              <div className="flex items-center gap-2.5">
                <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-50 text-[#2563EB]">
                  <Icon className="h-4 w-4" aria-hidden="true" />
                </span>
                <h3 className="text-sm sm:text-base font-bold text-[#0F172A]">{item.title}</h3>
              </div>
              <p className="text-xs sm:text-sm leading-relaxed text-[#64748B]">{item.body}</p>
            </article>
          );
        })}
      </section>

      <section className="rounded-3xl border border-[#E2E8F0] bg-white p-5 sm:p-6 shadow-xs space-y-4">
        <h3 className="text-base sm:text-lg font-bold text-[#0F172A]">Common Reporting Questions</h3>
        <div className="divide-y divide-slate-100">
          {FAQ_ITEMS.map((item) => (
            <div key={item.q} className="py-3.5 first:pt-0 last:pb-0">
              <h4 className="text-sm font-bold text-[#0F172A]">{item.q}</h4>
              <p className="mt-1 text-xs sm:text-sm leading-relaxed text-[#64748B]">{item.a}</p>
            </div>
          ))}
        </div>
      </section>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#E2E8F0] bg-white px-5 py-4 text-xs sm:text-sm">
        <span className="text-[#64748B]">Ready to file a report for a civic issue nearby?</span>
        <Link
          to="/report"
          className="inline-flex items-center gap-1.5 font-semibold text-[#2563EB] hover:underline"
        >
          Go to Report Civic Issue
          <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
        </Link>
      </div>
    </div>
  );
};

export default HelpSupportPage;
