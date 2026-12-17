import React, { createContext, useContext, useState } from "react";

interface CitizenShellContextValue {
  hideMobileBottomNav: boolean;
  setHideMobileBottomNav: (hidden: boolean) => void;
}

const CitizenShellContext = createContext<CitizenShellContextValue>({
  hideMobileBottomNav: false,
  setHideMobileBottomNav: () => {},
});

/**
 * Allows focused citizen workflows (e.g. live camera capture or confirmation steps)
 * to cleanly suppress the mobile bottom navigation bar.
 */
export function CitizenShellProvider({ children }: { children: React.ReactNode }) {
  const [hideMobileBottomNav, setHideMobileBottomNav] = useState(false);
  return (
    <CitizenShellContext.Provider value={{ hideMobileBottomNav, setHideMobileBottomNav }}>
      {children}
    </CitizenShellContext.Provider>
  );
}

export function useCitizenShell() {
  return useContext(CitizenShellContext);
}
