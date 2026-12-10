import { createClient } from '@supabase/supabase-js';
import { env, isSupabaseConfigured } from '../config/env';

/**
 * Supabase client initialized only when public env variables are provided.
 * Phase 2 wires full Auth (Sign up / Login / Session) and private Storage uploads.
 */
export const supabase = isSupabaseConfigured
  ? createClient(env.supabaseUrl, env.supabaseAnonKey)
  : null;
