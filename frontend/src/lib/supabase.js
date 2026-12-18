import { createClient } from "@supabase/supabase-js";

// Created only when the Supabase URL and publishable key are configured.
// The publishable (anon) key is safe in the browser: Row Level Security and
// the FastAPI backend decide what each signed-in user may see or change.
const url = import.meta.env.VITE_SUPABASE_URL;
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY || import.meta.env.VITE_SUPABASE_ANON_KEY;

export const supabase = url && key ? createClient(url, key, { auth: { persistSession: true, autoRefreshToken: true } }) : null;
