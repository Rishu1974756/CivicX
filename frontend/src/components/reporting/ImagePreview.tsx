import React from "react";
import { RefreshCw, Trash2 } from "lucide-react";
import { Button } from "../shared/Button";

interface ImagePreviewProps {
  previewUrl: string;
  fileName: string;
  fileSizeBytes: number;
  onReplace: () => void;
  onRemove: () => void;
}

export const ImagePreview: React.FC<ImagePreviewProps> = ({
  previewUrl,
  fileName,
  fileSizeBytes,
  onReplace,
  onRemove,
}) => {
  const sizeKb = Math.max(1, Math.round(fileSizeBytes / 1024));
  const formattedSize = sizeKb >= 1024 ? `${(sizeKb / 1024).toFixed(2)} MB` : `${sizeKb} KB`;

  return (
    <section
      aria-label="Selected evidence preview"
      className="rounded-3xl border border-[#E2E8F0] bg-white p-5 sm:p-6 shadow-xs space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base sm:text-lg font-bold text-[#0F172A]">Selected Evidence Photo</h2>
          <p className="text-xs text-[#64748B] truncate max-w-[260px] sm:max-w-md">
            {fileName} &bull; {formattedSize}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button type="button" variant="outline" size="sm" onClick={onReplace}>
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Replace
          </Button>
          <Button type="button" variant="danger" size="sm" onClick={onRemove}>
            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            Remove
          </Button>
        </div>
      </div>

      <div className="overflow-hidden rounded-2xl border border-[#E2E8F0] bg-slate-950/5">
        <img
          src={previewUrl}
          alt="Selected civic issue evidence"
          className="mx-auto max-h-[340px] w-full object-contain bg-slate-100"
        />
      </div>
    </section>
  );
};
