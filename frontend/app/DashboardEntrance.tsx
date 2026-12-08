"use client";

import {useEffect, useState, type ReactNode} from 'react';

export default function DashboardEntrance({children}: {children: ReactNode}) {
  const [entering, setEntering] = useState(true);
  useEffect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
      setEntering(false);
      return;
    }
    // Limit the stagger to the first visit in this document, including refresh.
    const timer = window.setTimeout(() => setEntering(false), 1150);
    return () => window.clearTimeout(timer);
  }, []);
  return <div className={entering ? 'dashboard-enter' : undefined}>{children}</div>;
}

