"use client";

import {useEffect, useRef, useState, type MouseEvent} from 'react';
import {flushSync} from 'react-dom';
import {MoonStar, SunMedium} from 'lucide-react';
import {WaterRippleButton} from '../components/ui/waterripplebutton';

export default function ThemeToggle() {
  const [dark, setDark] = useState(false);
  const active = useRef<ViewTransition | null>(null);
  const desiredDark = useRef(false);

  useEffect(() => {
    const system = matchMedia('(prefers-color-scheme: dark)');
    function sync() {
      active.current?.skipTransition();
      let stored: string | null = null;
      try { stored = localStorage.getItem('repolens-theme'); } catch {}
      const next = stored === 'dark' || (stored !== 'light' && system.matches);
      desiredDark.current = next;
      document.documentElement.dataset.theme = next ? 'dark' : 'light';
      setDark(next);
    }
    sync();
    system.addEventListener('change', sync);
    window.addEventListener('storage', sync);
    return () => {
      system.removeEventListener('change', sync);
      window.removeEventListener('storage', sync);
      active.current?.skipTransition();
    };
  }, []);

  function toggle(event: MouseEvent<HTMLButtonElement>) {
    const root = document.documentElement;
    const next = !desiredDark.current;
    desiredDark.current = next;
    const theme = next ? 'dark' : 'light';
    try { localStorage.setItem('repolens-theme', theme); } catch {}

    function apply() {
      // A skipped transition can still call its update after another click.
      if (desiredDark.current !== next) return;
      root.dataset.theme = theme;
      flushSync(() => setDark(next));
    }

    active.current?.skipTransition();
    if (!document.startViewTransition || matchMedia('(prefers-reduced-motion: reduce)').matches) {
      apply();
      return;
    }
    const rect = event.currentTarget.getBoundingClientRect();
    const x = rect.left + rect.width / 2;
    const y = rect.top + rect.height / 2;
    const radius = Math.ceil(Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y)));
    root.style.setProperty('--reveal-x', x + 'px');
    root.style.setProperty('--reveal-y', y + 'px');
    root.style.setProperty('--reveal-radius', radius + 'px');
    root.classList.add('theme-reveal');
    const transition = document.startViewTransition(apply);
    active.current = transition;
    // A rapid second click can skip the snapshot before it is ready.
    void transition.ready.catch(() => {});
    function cleanup() {
      if (active.current !== transition) return;
      active.current = null;
      root.classList.remove('theme-reveal');
      for (const name of ['--reveal-x', '--reveal-y', '--reveal-radius']) root.style.removeProperty(name);
    }
    transition.finished.then(cleanup, cleanup);
  }

  return <WaterRippleButton shape="circle" className="water-icon" aria-label="Dark mode"
    aria-pressed={dark} onClick={toggle} title={dark ? 'Switch to light mode' : 'Switch to dark mode'}>
    {dark ? <SunMedium size={16}/> : <MoonStar size={16}/>}
  </WaterRippleButton>;
}
