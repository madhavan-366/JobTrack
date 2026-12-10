import { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowLeft,
  Briefcase,
  CheckCircle2,
  Eye,
  EyeOff,
  Lock,
  Mail,
  User,
} from 'lucide-react';
import { isSupabaseConfigured } from '../config/env';
import { supabase } from '../services/supabaseClient';
import { StatusBadge } from '../components/ui/StatusBadge';
import { useWorkspace } from '../context/useWorkspace';

export function AuthPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const { refreshCounts } = useWorkspace();

  const mode = searchParams.get('mode') === 'signup' ? 'signup' : 'login';
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState('');
  const [feedback, setFeedback] = useState('');

  const switchMode = (nextMode) => {
    setFormError('');
    setFeedback('');
    setSearchParams({ mode: nextMode });
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setFormError('');
    setFeedback('');

    const trimmedEmail = email.trim();
    if (!trimmedEmail || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
      setFormError('Please enter a valid email address.');
      return;
    }

    if (password.length < 8) {
      setFormError('Password must be at least 8 characters long.');
      return;
    }

    if (mode === 'signup') {
      if (!fullName.trim()) {
        setFormError('Please enter your full name to create an account.');
        return;
      }
      if (password !== confirmPassword) {
        setFormError('Passwords do not match.');
        return;
      }
    }

    if (!isSupabaseConfigured || !supabase) {
      setFormError(
        'Supabase environment variables are not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY in frontend/.env.'
      );
      return;
    }

    setSubmitting(true);
    try {
      if (mode === 'signup') {
        const { data, error } = await supabase.auth.signUp({
          email: trimmedEmail,
          password,
          options: {
            data: { full_name: fullName.trim() },
          },
        });
        if (error) {
          setFormError(error.message);
          return;
        }
        if (data.session) {
          await refreshCounts(data.session);
          setFeedback('Account created and signed in. Redirecting to Dashboard...');
          setTimeout(() => navigate('/dashboard'), 600);
        } else {
          setFeedback(
            'Account created. Please check your inbox for the Supabase confirmation link before signing in.'
          );
        }
      } else {
        const { data, error } = await supabase.auth.signInWithPassword({
          email: trimmedEmail,
          password,
        });
        if (error) {
          setFormError(error.message);
          return;
        }
        await refreshCounts(data.session);
        setFeedback('Signed in successfully. Redirecting to Dashboard...');
        setTimeout(() => navigate('/dashboard'), 500);
      }
    } catch (err) {
      setFormError(err.message || 'Authentication request failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col justify-center bg-cream-50 px-4 py-12">
      <div className="mx-auto w-full max-w-md">
        <Link
          to="/"
          className="mb-6 inline-flex items-center gap-1.5 text-sm font-medium text-espresso-600 transition-colors hover:text-espresso-900"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to JobTrack
        </Link>

        <div className="rounded-2xl border border-cream-200 bg-white p-7 shadow-[0_2px_10px_rgba(36,22,14,0.05)] sm:p-8">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-espresso-800 text-cream-50">
                <Briefcase className="h-4 w-4" />
              </span>
              <span className="text-lg font-semibold text-espresso-900">JobTrack</span>
            </div>
            <StatusBadge tone={isSupabaseConfigured ? 'success' : 'warning'}>
              {isSupabaseConfigured ? 'Supabase Connected' : 'Auth Unconfigured'}
            </StatusBadge>
          </div>

          <h1 className="mt-6 font-serif text-2xl font-medium text-espresso-900">
            {mode === 'login' ? 'Welcome back' : 'Create your JobTrack account'}
          </h1>
          <p className="mt-1.5 text-sm text-espresso-600">
            Each user account isolates private resumes, preferences, saved roles, and application
            tracking.
          </p>

          <div
            className="mt-5 grid grid-cols-2 rounded-lg border border-cream-200 bg-cream-100 p-1"
            role="tablist"
            aria-label="Authentication mode"
          >
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'login'}
              onClick={() => switchMode('login')}
              className={`rounded-md py-1.5 text-sm font-medium transition-colors ${
                mode === 'login'
                  ? 'bg-white text-espresso-900 shadow-xs'
                  : 'text-espresso-600 hover:text-espresso-900'
              }`}
            >
              Log in
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'signup'}
              onClick={() => switchMode('signup')}
              className={`rounded-md py-1.5 text-sm font-medium transition-colors ${
                mode === 'signup'
                  ? 'bg-white text-espresso-900 shadow-xs'
                  : 'text-espresso-600 hover:text-espresso-900'
              }`}
            >
              Sign up
            </button>
          </div>

          {formError && (
            <div
              role="alert"
              className="mt-4 flex items-start gap-2 rounded-lg border border-terracotta-200 bg-terracotta-50 p-3 text-xs text-terracotta-800"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{formError}</span>
            </div>
          )}

          {feedback && (
            <div
              role="status"
              className="mt-4 flex items-start gap-2 rounded-lg border border-sage-200 bg-sage-50 p-3 text-xs text-sage-800"
            >
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{feedback}</span>
            </div>
          )}

          <form className="mt-5 space-y-4" onSubmit={handleSubmit} noValidate>
            {mode === 'signup' && (
              <div>
                <label htmlFor="fullName" className="mb-1.5 block text-xs font-medium text-espresso-700">
                  Full name
                </label>
                <div className="relative">
                  <User className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-espresso-500" />
                  <input
                    id="fullName"
                    type="text"
                    autoComplete="name"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Aarav Mehta"
                    className="w-full rounded-lg border border-cream-300 bg-cream-50/40 py-2 pl-9 pr-3 text-sm text-espresso-900 placeholder:text-espresso-500/70 focus:border-espresso-600 focus:bg-white focus:outline-none"
                  />
                </div>
              </div>
            )}

            <div>
              <label htmlFor="email" className="mb-1.5 block text-xs font-medium text-espresso-700">
                Email address
              </label>
              <div className="relative">
                <Mail className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-espresso-500" />
                <input
                  id="email"
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full rounded-lg border border-cream-300 bg-cream-50/40 py-2 pl-9 pr-3 text-sm text-espresso-900 placeholder:text-espresso-500/70 focus:border-espresso-600 focus:bg-white focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label htmlFor="password" className="mb-1.5 block text-xs font-medium text-espresso-700">
                Password
              </label>
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-espresso-500" />
                <input
                  id="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Minimum 8 characters"
                  className="w-full rounded-lg border border-cream-300 bg-cream-50/40 py-2 pl-9 pr-10 text-sm text-espresso-900 placeholder:text-espresso-500/70 focus:border-espresso-600 focus:bg-white focus:outline-none"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute right-2.5 top-2 rounded p-1 text-espresso-500 hover:bg-cream-100 hover:text-espresso-800"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            {mode === 'signup' && (
              <div>
                <label
                  htmlFor="confirmPassword"
                  className="mb-1.5 block text-xs font-medium text-espresso-700"
                >
                  Confirm password
                </label>
                <div className="relative">
                  <Lock className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-espresso-500" />
                  <input
                    id="confirmPassword"
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="new-password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="Re-enter password"
                    className="w-full rounded-lg border border-cream-300 bg-cream-50/40 py-2 pl-9 pr-3 text-sm text-espresso-900 placeholder:text-espresso-500/70 focus:border-espresso-600 focus:bg-white focus:outline-none"
                  />
                </div>
              </div>
            )}

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-lg bg-espresso-800 py-2.5 text-sm font-medium text-cream-50 transition-colors hover:bg-espresso-700 disabled:cursor-not-allowed disabled:opacity-60 focus-visible:ring-2"
            >
              {submitting
                ? 'Please wait...'
                : mode === 'login'
                  ? 'Sign in to Workspace'
                  : 'Create Account'}
            </button>
          </form>

          <p className="mt-5 border-t border-cream-200 pt-4 text-xs leading-relaxed text-espresso-600">
            Authenticated via Supabase Auth. Or jump back to{' '}
            <Link to="/dashboard" className="font-medium text-espresso-800 underline">
              Dashboard
            </Link>
            .
          </p>
        </div>
      </div>
    </div>
  );
}
