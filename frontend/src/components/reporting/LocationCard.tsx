import React, { useState } from "react";
import { AlertTriangle, CheckCircle2, Compass, Edit3, ExternalLink, RefreshCw } from "lucide-react";
import { Button } from "../shared/Button";

export interface GpsStateValue {
  status: "idle" | "acquiring" | "acquired" | "error";
  latitude: string;
  longitude: string;
  accuracy: number | null;
  errorMessage: string | null;
  isManualOverride: boolean;
}

interface LocationCardProps {
  gps: GpsStateValue;
  deviceGps?: { latitude: string; longitude: string; accuracy: number | null } | null;
  onRefreshGps: () => void;
  onChangeCoordinates: (lat: string, lon: string, isManual: boolean) => void;
}

/**
 * Compact location capture card distinguishing automated device GPS from manual issue coordinates
 * and gracefully recovering from permission denials, timeouts, or inaccurate locks.
 */
export const LocationCard: React.FC<LocationCardProps> = ({
  gps,
  deviceGps,
  onRefreshGps,
  onChangeCoordinates,
}) => {
  const [editing, setEditing] = useState(false);

  const showManualForm = editing || gps.status === "error" || gps.isManualOverride;
  const lowAccuracy = gps.accuracy !== null && gps.accuracy > 150;
  const latNum = Number(gps.latitude);
  const lonNum = Number(gps.longitude);
  const hasValidCoords = Boolean(
    gps.latitude.trim() && gps.longitude.trim() && Number.isFinite(latNum) && Number.isFinite(lonNum),
  );
  const osmUrl = hasValidCoords
    ? `https://www.openstreetmap.org/?mlat=${latNum.toFixed(6)}&mlon=${lonNum.toFixed(6)}#map=18/${latNum.toFixed(6)}/${lonNum.toFixed(6)}`
    : null;
  const gmapsUrl = hasValidCoords
    ? `https://www.google.com/maps?q=${latNum.toFixed(6)},${lonNum.toFixed(6)}`
    : null;

  return (
    <section
      aria-label="Issue GPS location"
      className="rounded-3xl border border-[#E2E8F0] bg-white p-5 sm:p-6 shadow-xs space-y-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <span
            className={`mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${
              gps.status === "acquired" && !gps.isManualOverride
                ? "bg-emerald-50 text-[#059669]"
                : gps.status === "error"
                  ? "bg-amber-50 text-[#D97706]"
                  : "bg-blue-50 text-[#2563EB]"
            }`}
          >
            <Compass className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-base font-bold text-[#0F172A]">Issue Location</h2>
            <p className="text-xs text-[#64748B]">
              {gps.isManualOverride
                ? "Using manually entered issue coordinates (may differ from your current GPS)."
                : "Used to identify the responsible municipality and attach exact GPS coordinates."}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onRefreshGps}
            loading={gps.status === "acquiring"}
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            {gps.status === "acquired" ? "Refresh Location" : "Detect My Location"}
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => setEditing((prev) => !prev)}
          >
            <Edit3 className="h-3.5 w-3.5" aria-hidden="true" />
            {showManualForm ? "Hide Editor" : "Edit Location Details"}
          </Button>
        </div>
      </div>

      {gps.status === "acquired" && gps.latitude && gps.longitude ? (
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2 rounded-2xl border border-[#E2E8F0] bg-[#F8FAFC] px-4 py-3 text-xs sm:text-sm">
          <span className="inline-flex items-center gap-1.5 font-semibold text-[#059669]">
            <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
            {gps.isManualOverride ? "Issue Location Set" : "Device GPS Acquired"}
          </span>
          <span className="text-[#0F172A]">
            Lat: <strong className="font-mono">{gps.latitude}</strong>
          </span>
          <span className="text-[#0F172A]">
            Lon: <strong className="font-mono">{gps.longitude}</strong>
          </span>
          {gps.accuracy !== null && !gps.isManualOverride ? (
            <span className="text-[#64748B]">Accuracy: &plusmn;{Math.round(gps.accuracy)}m</span>
          ) : null}
          {osmUrl && gmapsUrl ? (
            <span className="inline-flex items-center gap-2 ml-auto">
              <a
                href={osmUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 font-semibold text-[#2563EB] hover:underline"
              >
                OpenStreetMap
                <ExternalLink className="h-3 w-3" aria-hidden="true" />
              </a>
              <span className="text-slate-300">|</span>
              <a
                href={gmapsUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 font-semibold text-[#475569] hover:text-[#0F172A] hover:underline"
              >
                Google Maps
                <ExternalLink className="h-3 w-3" aria-hidden="true" />
              </a>
            </span>
          ) : null}
        </div>
      ) : null}

      {gps.isManualOverride && deviceGps?.latitude && deviceGps?.longitude ? (
        <div className="rounded-xl border border-blue-200 bg-blue-50/70 px-3.5 py-2 text-xs text-blue-950">
          <strong>Location Distinction:</strong> Your current device GPS (
          <span className="font-mono">{deviceGps.latitude}, {deviceGps.longitude}</span>) differs from the manually specified problem coordinates above.
        </div>
      ) : null}

      {gps.errorMessage ? (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs sm:text-sm text-amber-900"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#D97706]" aria-hidden="true" />
          <span>{gps.errorMessage} You can enter the exact issue coordinates below to continue.</span>
        </div>
      ) : null}

      {lowAccuracy && !gps.isManualOverride ? (
        <div className="flex items-start gap-2 rounded-xl border border-blue-200 bg-blue-50/70 px-3.5 py-2 text-xs text-blue-900">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#2563EB]" aria-hidden="true" />
          <span>
            GPS accuracy is coarse (&plusmn;{Math.round(gps.accuracy!)}m). You can refresh outdoors or adjust the coordinates if needed.
          </span>
        </div>
      ) : null}

      {showManualForm ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 rounded-2xl border border-slate-200 bg-slate-50/80 p-4">
          <div>
            <label htmlFor="report-lat" className="block text-xs font-semibold text-[#0F172A] mb-1">
              Latitude
            </label>
            <input
              id="report-lat"
              type="text"
              inputMode="decimal"
              placeholder="e.g. 16.506200"
              value={gps.latitude}
              onChange={(e) => onChangeCoordinates(e.target.value, gps.longitude, true)}
              className="w-full rounded-xl border border-[#E2E8F0] bg-white px-3.5 py-2.5 text-sm text-[#0F172A] focus:border-[#2563EB] focus:outline-none focus:ring-2 focus:ring-[#2563EB]/20"
            />
          </div>
          <div>
            <label htmlFor="report-lon" className="block text-xs font-semibold text-[#0F172A] mb-1">
              Longitude
            </label>
            <input
              id="report-lon"
              type="text"
              inputMode="decimal"
              placeholder="e.g. 80.648000"
              value={gps.longitude}
              onChange={(e) => onChangeCoordinates(gps.latitude, e.target.value, true)}
              className="w-full rounded-xl border border-[#E2E8F0] bg-white px-3.5 py-2.5 text-sm text-[#0F172A] focus:border-[#2563EB] focus:outline-none focus:ring-2 focus:ring-[#2563EB]/20"
            />
          </div>
          <p className="sm:col-span-2 text-[11px] text-[#64748B]">
            Reporting for an issue somewhere else? Entering manual coordinates separates the issue location from your device location; reverse-geocoded street/city fields can also be refined in the next step.
          </p>
        </div>
      ) : null}
    </section>
  );
};
