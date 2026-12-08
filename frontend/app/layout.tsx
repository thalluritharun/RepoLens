import type { Metadata } from 'next';
import './globals.css';
import './workspace.css';
import './reader-theme.css';
import './dashboard.css';
import './motion.css';
import DashboardEntrance from './DashboardEntrance';
export const metadata: Metadata = { title: 'RepoLens - Reproducibility, with evidence', description: 'Inspect reproducibility readiness in public repositories of any language.' };
export default function RootLayout({children}: Readonly<{children: React.ReactNode}>) {
  return <html lang="en" suppressHydrationWarning><head><script dangerouslySetInnerHTML={{__html:`try{var theme=localStorage.getItem('repolens-theme');document.documentElement.dataset.theme=(theme==='dark'||(theme!=='light'&&matchMedia('(prefers-color-scheme: dark)').matches))?'dark':'light'}catch{}`}}/></head><body><DashboardEntrance>{children}</DashboardEntrance></body></html>;
}
