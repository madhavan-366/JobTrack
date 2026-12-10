import {
  Bookmark,
  Briefcase,
  ClipboardCheck,
  FileSearch,
  LayoutDashboard,
  Search,
  Settings,
  Sparkles,
} from 'lucide-react';

export const APP_NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/jobs', label: 'Find Jobs', icon: Search },
  { to: '/matches', label: 'AI Job Matches', icon: Sparkles },
  { to: '/resume-analyzer', label: 'Resume Analyzer', icon: FileSearch },
  { to: '/saved', label: 'Saved Jobs', icon: Bookmark },
  { to: '/tracker', label: 'Application Tracker', icon: ClipboardCheck },
  { to: '/settings', label: 'Profile & Settings', icon: Settings },
];

export { Briefcase };
