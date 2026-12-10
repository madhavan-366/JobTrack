import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Briefcase,
  CheckCircle2,
  ClipboardCheck,
  FileSearch,
  Layers,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Upload,
} from 'lucide-react';
import { PLATFORM_CATALOG } from '../data/platformCatalog';
import { Card } from '../components/ui/Card';
import { StatusBadge } from '../components/ui/StatusBadge';

const FEATURES = [
  {
    icon: FileSearch,
    title: 'Gemini Resume Intelligence',
    description:
      'Parse resumes with Google Gemini to surface verified skills, role alignment, and constructive improvement recommendations.',
  },
  {
    icon: Layers,
    title: 'Cross-Platform Normalization',
    description:
      'Unify job metadata across platforms into one clean schema with deterministic duplicate fingerprinting.',
  },
  {
    icon: ClipboardCheck,
    title: 'Structured Application Pipeline',
    description:
      'Track every role from Saved and Applied through Screening, Interviewing, Offer, or Rejection with clear stage visibility.',
  },
  {
    icon: ShieldCheck,
    title: 'Multi-User Privacy & RLS',
    description:
      'Every user account isolates private resumes, preferences, saved roles, and tracker notes using Supabase Row Level Security.',
  },
];

const HOW_IT_WORKS = [
  {
    step: '01',
    icon: Upload,
    title: 'Upload & Analyze Your Resume',
    description:
      'Bring your PDF or DOCX resume to extract technical skills, domain focus, and experience signals.',
  },
  {
    step: '02',
    icon: SlidersHorizontal,
    title: 'Set Personal Preferences',
    description:
      'Choose preferred roles, locations, remote/hybrid/onsite modes, fresher or experienced tracks, and salary targets.',
  },
  {
    step: '03',
    icon: Sparkles,
    title: 'Inspect Compatibility & Track',
    description:
      'Review skill overlap, spot missing skills early, shortlist strong-fit opportunities, and manage applications end-to-end.',
  },
];

export function LandingPage() {
  return (
    <div className="min-h-screen bg-cream-50 text-espresso-900">
      {/* Header */}
      <header className="sticky top-0 z-30 border-b border-cream-200 bg-cream-50/95 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <Link to="/" className="flex items-center gap-2.5 focus-visible:ring-2 rounded-lg">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-espresso-800 text-cream-50">
              <Briefcase className="h-4 w-4" />
            </span>
            <span className="text-lg font-semibold tracking-tight text-espresso-900">JobTrack</span>
          </Link>

          <nav aria-label="Landing navigation" className="hidden items-center gap-6 md:flex">
            <a href="#features" className="text-sm font-medium text-espresso-700 hover:text-espresso-900">
              Features
            </a>
            <a href="#how-it-works" className="text-sm font-medium text-espresso-700 hover:text-espresso-900">
              How It Works
            </a>
            <a href="#sources" className="text-sm font-medium text-espresso-700 hover:text-espresso-900">
              Job Sources
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            <Link
              to="/dashboard"
              className="hidden rounded-lg px-3 py-2 text-sm font-medium text-espresso-700 transition-colors hover:bg-cream-100 sm:inline-flex"
            >
              Workspace
            </Link>
            <Link
              to="/auth?mode=login"
              className="rounded-lg border border-cream-300 bg-white px-3.5 py-2 text-sm font-medium text-espresso-800 transition-colors hover:bg-cream-100"
            >
              Log in
            </Link>
            <Link
              to="/auth?mode=signup"
              className="rounded-lg bg-espresso-800 px-4 py-2 text-sm font-medium text-cream-50 transition-colors hover:bg-espresso-700"
            >
              Get Started
            </Link>
          </div>
        </div>
      </header>

      <main>
        {/* Hero */}
        <section className="border-b border-cream-200 bg-cream-50">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-24">
            <div className="grid items-center gap-12 lg:grid-cols-12">
              <div className="lg:col-span-7">
                <StatusBadge tone="neutral">
                  <Sparkles className="h-3.5 w-3.5" />
                  Multi-User AI Career &amp; Application Workspace
                </StatusBadge>
                <h1 className="mt-6 font-serif text-4xl font-medium leading-[1.15] tracking-tight text-espresso-900 sm:text-5xl">
                  Thoughtful job discovery, grounded in your actual resume and goals.
                </h1>
                <p className="mt-5 max-w-2xl text-base leading-relaxed text-espresso-600 sm:text-lg">
                  JobTrack helps candidates organize job opportunities across platforms, evaluate
                  resume-to-role skill compatibility with Google Gemini, and manage every
                  application inside one calm, private workspace.
                </p>

                <div className="mt-8 flex flex-wrap items-center gap-3">
                  <Link
                    to="/auth?mode=signup"
                    className="inline-flex items-center gap-2 rounded-lg bg-espresso-800 px-5 py-2.5 text-sm font-medium text-cream-50 transition-colors hover:bg-espresso-700"
                  >
                    Create Free Account
                    <ArrowRight className="h-4 w-4" />
                  </Link>
                  <Link
                    to="/auth?mode=login"
                    className="inline-flex items-center gap-2 rounded-lg border border-cream-300 bg-white px-5 py-2.5 text-sm font-medium text-espresso-800 transition-colors hover:bg-cream-100"
                  >
                    Sign In
                  </Link>
                  <Link
                    to="/dashboard"
                    className="inline-flex items-center gap-1.5 px-3 py-2.5 text-sm font-medium text-espresso-700 underline-offset-4 hover:underline"
                  >
                    Explore Workspace Preview
                  </Link>
                </div>
              </div>

              <div className="lg:col-span-5">
                <Card className="bg-cream-100/70 p-6">
                  <div className="flex items-center justify-between border-b border-cream-200 pb-4">
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wider text-espresso-600">
                        Built For Clarity
                      </p>
                      <p className="mt-0.5 text-base font-semibold text-espresso-900">
                        What JobTrack Centralizes
                      </p>
                    </div>
                    <StatusBadge tone="espresso">v0.1 Foundation</StatusBadge>
                  </div>
                  <ul className="mt-5 space-y-3.5 text-sm text-espresso-700">
                    {[
                      'Individual resume parsing & structured skill extraction',
                      'Personalized role, location, work-mode, and salary filters',
                      'Transparent matched vs. missing skill breakdowns',
                      'Dedicated pipeline from Saved to Offer or Rejected',
                      'Strict per-user data isolation via Supabase RLS',
                    ].map((point) => (
                      <li key={point} className="flex items-start gap-2.5">
                        <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-sage-800" />
                        <span>{point}</span>
                      </li>
                    ))}
                  </ul>
                </Card>
              </div>
            </div>
          </div>
        </section>

        {/* Features */}
        <section id="features" className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-wider text-espresso-600">
              Platform Capabilities
            </p>
            <h2 className="mt-2 font-serif text-3xl font-medium text-espresso-900">
              Designed for disciplined, high-signal job searching.
            </h2>
          </div>

          <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {FEATURES.map(({ icon: Icon, title, description }) => (
              <Card key={title} hover className="p-6">
                <span className="inline-flex h-10 w-10 items-center justify-center rounded-lg border border-cream-200 bg-cream-100 text-espresso-800">
                  <Icon className="h-5 w-5" />
                </span>
                <h3 className="mt-4 text-base font-semibold text-espresso-900">{title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-espresso-600">{description}</p>
              </Card>
            ))}
          </div>
        </section>

        {/* How It Works */}
        <section id="how-it-works" className="border-y border-cream-200 bg-cream-100/60">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
            <div className="max-w-2xl">
              <p className="text-xs font-semibold uppercase tracking-wider text-espresso-600">
                Workflow
              </p>
              <h2 className="mt-2 font-serif text-3xl font-medium text-espresso-900">
                How JobTrack works from resume to offer.
              </h2>
            </div>

            <div className="mt-10 grid gap-6 md:grid-cols-3">
              {HOW_IT_WORKS.map(({ step, icon: Icon, title, description }) => (
                <Card key={step} className="p-6">
                  <div className="flex items-center justify-between">
                    <span className="font-serif text-2xl font-medium text-espresso-500">
                      {step}
                    </span>
                    <span className="inline-flex h-9 w-9 items-center justify-center rounded-lg bg-cream-100 text-espresso-800">
                      <Icon className="h-4 w-4" />
                    </span>
                  </div>
                  <h3 className="mt-4 text-base font-semibold text-espresso-900">{title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-espresso-600">{description}</p>
                </Card>
              ))}
            </div>
          </div>
        </section>

        {/* Supported Job Sources Overview */}
        <section id="sources" className="mx-auto max-w-6xl px-4 py-16 sm:px-6 sm:py-20">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-espresso-600">
                Adapter Architecture
              </p>
              <h2 className="mt-2 font-serif text-3xl font-medium text-espresso-900">
                Target job platforms &amp; integration policy
              </h2>
              <p className="mt-2 max-w-2xl text-sm text-espresso-600">
                Each platform is isolated behind an independent adapter. JobTrack strictly avoids
                unauthorized scraping or fabricated listings—connectors activate only with official
                partner credentials or permitted feeds.
              </p>
            </div>
            <Link
              to="/jobs"
              className="inline-flex shrink-0 items-center gap-1.5 text-sm font-medium text-espresso-800 hover:underline"
            >
              Inspect source registry
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {PLATFORM_CATALOG.map((source) => (
              <Card key={source.slug} className="p-5">
                <div className="flex items-start justify-between gap-2">
                  <h3 className="text-sm font-semibold text-espresso-900">{source.name}</h3>
                  <StatusBadge tone="muted">Partner Required</StatusBadge>
                </div>
                <p className="mt-1 text-xs font-medium text-espresso-500">
                  {source.integration_type}
                </p>
                <p className="mt-3 text-xs leading-relaxed text-espresso-600">{source.notes}</p>
              </Card>
            ))}
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="border-t border-cream-200 bg-cream-100/70">
        <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-8 text-xs text-espresso-600 sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <div className="flex items-center gap-2">
            <Briefcase className="h-4 w-4 text-espresso-800" />
            <span className="font-semibold text-espresso-900">JobTrack</span>
            <span>· Multi-User AI Job Discovery &amp; Resume Matching</span>
          </div>
          <div className="flex items-center gap-4">
            <Link to="/auth?mode=login" className="hover:text-espresso-900">
              Sign In
            </Link>
            <Link to="/auth?mode=signup" className="hover:text-espresso-900">
              Create Account
            </Link>
            <Link to="/dashboard" className="hover:text-espresso-900">
              Workspace
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
