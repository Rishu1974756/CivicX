import type { ReactNode } from "react";

interface AuthBackgroundProps {
  children: ReactNode;
}

/**
 * Minimal, SaaS-grade atmospheric sky gradient backdrop with soft horizon mist
 * and subtle radial illumination behind centered authentication surfaces.
 */
export function AuthBackground({ children }: AuthBackgroundProps) {
  return (
    <div
      className="relative min-h-screen w-full overflow-x-hidden flex flex-col"
      style={{
        background:
          "linear-gradient(180deg, #BAE6FD 0%, #D4EEFE 26%, #E0F2FE 52%, #F1F8FE 78%, #F8FAFC 100%)",
      }}
    >
      {/* Subtle atmospheric lighting & soft Gaussian cloud mist near horizon */}
      <div aria-hidden="true" className="pointer-events-none fixed inset-0 overflow-hidden select-none">
        {/* Soft upper daylight glow */}
        <div
          className="absolute -top-40 left-1/2 h-[440px] w-[900px] -translate-x-1/2 rounded-full blur-[90px]"
          style={{
            background:
              "radial-gradient(ellipse at center, rgba(255,255,255,0.68) 0%, rgba(224,242,254,0.28) 58%, transparent 100%)",
          }}
        />

        {/* Subtle centered radial ambient glow behind auth card */}
        <div
          className="absolute left-1/2 top-[46%] h-[560px] w-[720px] -translate-x-1/2 -translate-y-1/2 rounded-full blur-[80px]"
          style={{
            background:
              "radial-gradient(circle at center, rgba(255,255,255,0.82) 0%, rgba(37,99,235,0.06) 52%, transparent 78%)",
          }}
        />

        {/* Natural soft cloud-mist layers hugging the lower horizon */}
        <div
          className="absolute -bottom-24 -left-24 h-72 w-[58%] rounded-[100%] blur-[68px]"
          style={{
            background:
              "radial-gradient(ellipse at 50% 60%, rgba(255,255,255,0.92) 0%, rgba(248,250,252,0.6) 55%, transparent 100%)",
          }}
        />
        <div
          className="absolute -bottom-28 -right-24 h-80 w-[60%] rounded-[100%] blur-[72px]"
          style={{
            background:
              "radial-gradient(ellipse at 50% 60%, rgba(255,255,255,0.9) 0%, rgba(224,242,254,0.45) 55%, transparent 100%)",
          }}
        />
        <div
          className="absolute bottom-[-72px] left-1/2 h-56 w-[84%] -translate-x-1/2 rounded-[100%] blur-[56px]"
          style={{
            background:
              "radial-gradient(ellipse at center, rgba(248,250,252,0.96) 0%, rgba(255,255,255,0.72) 55%, transparent 100%)",
          }}
        />

        {/* Smooth atmospheric horizon fade into Ice White */}
        <div
          className="absolute inset-x-0 bottom-0 h-36"
          style={{
            background:
              "linear-gradient(to top, rgba(248,250,252,0.96) 0%, rgba(248,250,252,0.65) 45%, transparent 100%)",
          }}
        />
      </div>

      {/* Foreground interactive content */}
      <div className="relative z-10 flex flex-1 flex-col">{children}</div>
    </div>
  );
}
