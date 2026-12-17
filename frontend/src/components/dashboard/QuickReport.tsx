import React from "react";
import { ArrowRight, Camera, MapPin, ShieldCheck, Sparkles, Upload } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { Button } from "../shared/Button";

export const QuickReport: React.FC = () => {
  const navigate = useNavigate();

  return (
    <section
      aria-label="Quick civic reporting actions"
      className="relative overflow-hidden rounded-3xl border border-blue-200/80 bg-gradient-to-br from-[#0F172A] via-[#1E293B] to-[#1E3A8A] p-6 sm:p-8 text-white shadow-lg"
    >
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-14 -top-14 h-56 w-56 rounded-full bg-[#2563EB]/30 blur-3xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-16 left-1/3 h-48 w-48 rounded-full bg-[#059669]/20 blur-3xl"
      />

      <div className="relative flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6">
        <div className="max-w-xl space-y-3">
          <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-3 py-1 text-xs font-medium text-blue-100 backdrop-blur-xs">
            <Sparkles className="h-3.5 w-3.5 text-blue-300" aria-hidden="true" />
            <span>One Photo. Right Authority.</span>
          </div>
          <h3 className="text-2xl sm:text-3xl font-bold tracking-tight text-white">
            See a problem around you?
          </h3>
          <p className="text-sm sm:text-base leading-relaxed text-slate-300">
            Take a photo and let CivicX handle the rest. AI identifies the civic issue, attaches GPS location, and drafts a verified report for the responsible authority.
          </p>

          <div className="flex flex-wrap items-center gap-x-5 gap-y-2 pt-1 text-xs text-slate-300">
            <span className="inline-flex items-center gap-1.5">
              <Camera className="h-3.5 w-3.5 text-blue-300" aria-hidden="true" />
              AI photo detection
            </span>
            <span className="inline-flex items-center gap-1.5">
              <MapPin className="h-3.5 w-3.5 text-emerald-300" aria-hidden="true" />
              Automatic GPS lookup
            </span>
            <span className="inline-flex items-center gap-1.5">
              <ShieldCheck className="h-3.5 w-3.5 text-blue-300" aria-hidden="true" />
              Citizen review first
            </span>
          </div>
        </div>

        <div className="flex flex-col sm:flex-row lg:flex-col gap-3 sm:items-center lg:items-stretch shrink-0">
          <Button
            type="button"
            variant="primary"
            size="lg"
            onClick={() => navigate("/report")}
            className="bg-[#2563EB] hover:bg-blue-500 shadow-md shadow-blue-950/30 whitespace-nowrap"
          >
            <Camera className="h-4 w-4" aria-hidden="true" />
            Report an Issue
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Button>
          <Button
            type="button"
            variant="outline"
            size="lg"
            onClick={() => navigate("/report?mode=upload")}
            className="border-white/25 bg-white/10 text-white hover:bg-white/20 hover:border-white/40 whitespace-nowrap"
          >
            <Upload className="h-4 w-4" aria-hidden="true" />
            Upload a Photo
          </Button>
        </div>
      </div>
    </section>
  );
};
