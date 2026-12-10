import { Link } from 'react-router-dom';
import { Lock } from 'lucide-react';
import { Card } from './Card';

export function AuthRequiredNotice({ featureName = 'your workspace' }) {
  return (
    <Card className="p-8 text-center">
      <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl border border-cream-200 bg-cream-100 text-espresso-800">
        <Lock className="h-5 w-5" />
      </span>
      <h2 className="mt-4 font-serif text-xl font-medium text-espresso-900">
        Sign in to access {featureName}
      </h2>
      <p className="mx-auto mt-2 max-w-md text-sm text-espresso-600">
        JobTrack isolates every user&apos;s resumes, preferences, saved jobs, and application
        history in Supabase PostgreSQL. Sign in or create an account to continue.
      </p>
      <div className="mt-6 flex flex-wrap justify-center gap-3">
        <Link
          to="/auth?mode=login"
          className="rounded-lg bg-espresso-800 px-5 py-2 text-sm font-medium text-cream-50 transition-colors hover:bg-espresso-700"
        >
          Sign in
        </Link>
        <Link
          to="/auth?mode=signup"
          className="rounded-lg border border-cream-300 bg-white px-5 py-2 text-sm font-medium text-espresso-800 transition-colors hover:bg-cream-100"
        >
          Create account
        </Link>
      </div>
    </Card>
  );
}
