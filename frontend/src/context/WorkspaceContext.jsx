import { useCallback, useEffect, useMemo, useState } from 'react';
import { apiClient } from '../services/apiClient';
import { supabase } from '../services/supabaseClient';
import { WorkspaceContext } from './useWorkspace';

export function WorkspaceProvider({ children }) {
  const [session, setSession] = useState(null);
  const [authLoading, setAuthLoading] = useState(Boolean(supabase));
  const [counts, setCounts] = useState({ saved: 0, applications: 0 });
  const [profileSummary, setProfileSummary] = useState(null);

  const refreshCounts = useCallback(async (activeSession) => {
    const current = activeSession ?? session;
    if (!current) {
      setCounts({ saved: 0, applications: 0 });
      setProfileSummary(null);
      return;
    }
    try {
      const [saved, apps, profile] = await Promise.all([
        apiClient.listSavedJobs(),
        apiClient.listApplications(),
        apiClient.getProfile(),
      ]);
      setCounts({
        saved: Array.isArray(saved) ? saved.length : 0,
        applications: Array.isArray(apps) ? apps.length : 0,
      });
      setProfileSummary(profile);
    } catch {
      // Page-level views surface backend connection errors cleanly
    }
  }, [session]);

  useEffect(() => {
    if (!supabase) return undefined;
    let active = true;

    supabase.auth.getSession().then(({ data }) => {
      if (!active) return;
      const initialSession = data?.session || null;
      setSession(initialSession);
      setAuthLoading(false);
      if (initialSession) {
        refreshCounts(initialSession);
      }
    });

    const { data: listener } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      setSession(nextSession || null);
      setAuthLoading(false);
      if (nextSession) {
        refreshCounts(nextSession);
      } else {
        setCounts({ saved: 0, applications: 0 });
        setProfileSummary(null);
      }
    });

    return () => {
      active = false;
      listener?.subscription?.unsubscribe();
    };
  }, [refreshCounts]);

  const signOut = useCallback(async () => {
    if (supabase) {
      await supabase.auth.signOut();
    }
    setSession(null);
    setCounts({ saved: 0, applications: 0 });
    setProfileSummary(null);
  }, []);

  const value = useMemo(
    () => ({
      session,
      user: session?.user || null,
      authLoading,
      isAuthenticated: Boolean(session?.access_token),
      counts,
      profileSummary,
      refreshCounts,
      signOut,
    }),
    [session, authLoading, counts, profileSummary, refreshCounts, signOut]
  );

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}
