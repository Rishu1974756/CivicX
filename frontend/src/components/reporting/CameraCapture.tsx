import React, { useEffect, useRef, useState } from "react";
import { AlertCircle, Camera, Upload, Video, X } from "lucide-react";
import { ACCEPTED_IMAGE_EXTENSIONS, MAX_EVIDENCE_BYTES } from "../../config/designTokens";
import { Button } from "../shared/Button";

interface CameraCaptureProps {
  initialMode?: "camera" | "upload";
  onFileSelected: (file: File) => void;
  onCameraOpenChange?: (isOpen: boolean) => void;
}

/**
 * Provides rear-camera native capture on mobile, webcam stream capture on desktop,
 * drag-and-drop upload, and direct device file picking with explicit validation hints.
 */
export const CameraCapture: React.FC<CameraCaptureProps> = ({
  initialMode,
  onFileSelected,
  onCameraOpenChange,
}) => {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  const openPicker = (useCamera: boolean) => {
    const input = fileInputRef.current;
    if (!input) return;
    if (useCamera) {
      input.setAttribute("capture", "environment");
    } else {
      input.removeAttribute("capture");
    }
    input.click();
  };

  const [dragActive, setDragActive] = useState(false);
  const [webcamOpen, setWebcamOpen] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);

  const stopWebcam = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    setWebcamOpen(false);
    onCameraOpenChange?.(false);
  };

  useEffect(() => {
    return () => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
      }
    };
  }, []);

  const validateAndEmitFile = (file: File | undefined | null) => {
    setFileError(null);
    if (!file) return;
    const allowedMime = ["image/jpeg", "image/jpg", "image/png", "image/webp"];
    const nameLower = file.name.toLowerCase();
    const hasAllowedExt =
      nameLower.endsWith(".jpg") ||
      nameLower.endsWith(".jpeg") ||
      nameLower.endsWith(".png") ||
      nameLower.endsWith(".webp");

    if (file.type && !allowedMime.includes(file.type.toLowerCase()) && !hasAllowedExt) {
      setFileError(`Unsupported format. Please select ${ACCEPTED_IMAGE_EXTENSIONS.join(", ")}.`);
      return;
    }
    if (file.size <= 0) {
      setFileError("Selected file appears to be empty.");
      return;
    }
    if (file.size > MAX_EVIDENCE_BYTES) {
      setFileError("Image exceeds the 10 MB upload limit. Please select or capture a smaller photo.");
      return;
    }
    stopWebcam();
    onFileSelected(file);
  };

  const handleOpenWebcam = async () => {
    setCameraError(null);
    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraError("Browser camera access is unavailable on this device. Please upload an image instead.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" } },
        audio: false,
      });
      streamRef.current = stream;
      setWebcamOpen(true);
      onCameraOpenChange?.(true);
      requestAnimationFrame(() => {
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
        }
      });
    } catch {
      setCameraError(
        "Could not access device camera (permission denied or no camera available). Please upload a photo from your device.",
      );
    }
  };

  const handleCaptureFrame = () => {
    const video = videoRef.current;
    if (!video || !video.videoWidth || !video.videoHeight) {
      setCameraError("Camera feed is still initializing. Please try capturing again.");
      return;
    }
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (blob) => {
        if (!blob) {
          setCameraError("Unable to capture photo frame. Please try again.");
          return;
        }
        const capturedFile = new File([blob], `civicx-capture-${Date.now()}.jpg`, {
          type: "image/jpeg",
        });
        validateAndEmitFile(capturedFile);
      },
      "image/jpeg",
      0.92,
    );
  };

  return (
    <section
      aria-label="Evidence capture"
      className="rounded-3xl border border-[#E2E8F0] bg-white p-5 sm:p-6 shadow-xs space-y-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-base sm:text-lg font-bold text-[#0F172A]">Capture or Upload Photo Evidence</h2>
          <p className="mt-0.5 text-xs sm:text-sm text-[#64748B]">
            Show the civic problem clearly. Accepted: {ACCEPTED_IMAGE_EXTENSIONS.join(", ")} up to 10 MB.
          </p>
        </div>
        {initialMode === "upload" ? (
          <span className="rounded-full bg-blue-50 px-2.5 py-1 text-[11px] font-semibold text-[#2563EB]">
            Gallery Upload Mode
          </span>
        ) : null}
      </div>

      {/* Adaptive file picker: applies rear-camera capture on 'Take a Photo' or gallery on 'Upload' */}
      <input
        ref={fileInputRef}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        onChange={(e) => validateAndEmitFile(e.target.files?.[0])}
        className="sr-only"
        aria-label="Issue photo input"
      />

      {webcamOpen ? (
        <div className="space-y-3 rounded-2xl border border-slate-200 bg-slate-950 p-3">
          <div className="relative overflow-hidden rounded-xl bg-black">
            <video
              ref={videoRef}
              autoPlay
              playsInline
              muted
              className="w-full max-h-[360px] object-cover"
            />
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Button type="button" variant="outline" size="md" onClick={stopWebcam} className="bg-white">
              <X className="h-4 w-4" aria-hidden="true" />
              Close Camera
            </Button>
            <Button type="button" variant="primary" size="md" onClick={handleCaptureFrame}>
              <Camera className="h-4 w-4" aria-hidden="true" />
              Take Photo
            </Button>
          </div>
        </div>
      ) : (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragActive(false);
            validateAndEmitFile(e.dataTransfer.files?.[0]);
          }}
          className={`flex flex-col items-center justify-center rounded-2xl border-2 border-dashed px-5 py-8 text-center transition-colors ${
            dragActive
              ? "border-[#2563EB] bg-blue-50/60"
              : "border-[#E2E8F0] bg-[#F8FAFC] hover:border-slate-300"
          }`}
        >
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50 text-[#2563EB] border border-blue-100">
            <Camera className="h-7 w-7" aria-hidden="true" />
          </div>
          <p className="mt-3 text-sm font-semibold text-[#0F172A]">
            Tap below to capture or drag and drop a photo
          </p>
          <p className="mt-1 text-xs text-[#64748B]">
            Rear camera is preferred on mobile devices. EXIF tracking tags are stripped automatically on upload.
          </p>

          <div className="mt-5 grid w-full max-w-md grid-cols-1 sm:grid-cols-2 gap-2.5">
            <Button
              type="button"
              variant="primary"
              fullWidth
              onClick={() => openPicker(true)}
              className="sm:hidden"
            >
              <Camera className="h-4 w-4" aria-hidden="true" />
              Take a Photo
            </Button>

            <Button
              type="button"
              variant="outline"
              fullWidth
              onClick={() => void handleOpenWebcam()}
              className="hidden sm:inline-flex"
            >
              <Video className="h-4 w-4" aria-hidden="true" />
              Open Webcam
            </Button>

            <Button
              type="button"
              variant={initialMode === "upload" ? "primary" : "outline"}
              fullWidth
              onClick={() => openPicker(false)}
            >
              <Upload className="h-4 w-4" aria-hidden="true" />
              Upload from Device
            </Button>
          </div>
        </div>
      )}

      {cameraError ? (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs sm:text-sm text-amber-900"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#D97706]" aria-hidden="true" />
          <span>{cameraError}</span>
        </div>
      ) : null}

      {fileError ? (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs sm:text-sm text-rose-800"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#DC2626]" aria-hidden="true" />
          <span>{fileError}</span>
        </div>
      ) : null}
    </section>
  );
};
