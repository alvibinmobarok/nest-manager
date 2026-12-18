// Sign-in for both backend modes:
//  - dev:      the API issues a short-lived token for a demo account
//              (refused by the server in production).
//  - supabase: Supabase Auth email + password; the access token is sent to
//              FastAPI, which verifies it and reads the role from its own
//              database (never from user_metadata).
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { api, configureApi } from "./api";
import { supabase } from "./supabase";

const DEV_TOKEN = "nestmanager.devToken";
const AuthContext = createContext(null);
let mode = "dev";

function readDevToken() {
  try {
    return localStorage.getItem(DEV_TOKEN);
  } catch {
    return null;
  }
}

configureApi({
  token: async () => {
    if (mode === "supabase") {
      if (!supabase) return null;
      const { data } = await supabase.auth.getSession();
      return data.session?.access_token ?? null;
    }
    return readDevToken();
  },
});

export function AuthProvider({ children }) {
  const [config, setConfig] = useState(null);
  const [user, setUser] = useState(null);
  const [status, setStatus] = useState("loading"); // loading | ready | offline | misconfigured
  const [bootError, setBootError] = useState(null);

  const loadMe = useCallback(async () => {
    try {
      const me = await api.get("/api/auth/me");
      setUser(me);
      return me;
    } catch (error) {
      setUser(null);
      if (error.status === 401 && mode === "dev") localStorage.removeItem(DEV_TOKEN);
      return null;
    }
  }, []);

  const boot = useCallback(async () => {
    setStatus("loading");
    setBootError(null);
    try {
      const cfg = await api.get("/api/auth/config");
      if (!["dev", "supabase"].includes(cfg?.auth_mode)) {
        throw new Error("The API returned an invalid sign-in configuration. Check the API address.");
      }
      mode = cfg.auth_mode;
      setConfig(cfg);
      if (mode === "supabase") {
        if (!supabase) {
          setStatus("misconfigured");
          return;
        }
        const { data, error } = await supabase.auth.getSession();
        if (error) throw error;
        if (data.session) await loadMe();
      } else if (readDevToken()) {
        await loadMe();
      }
      setStatus("ready");
    } catch (error) {
      setBootError(error);
      setStatus("offline");
    }
  }, [loadMe]);

  useEffect(() => {
    boot();
  }, [boot]);

  useEffect(() => {
    configureApi({
      unauthorized: () => {
        if (mode === "dev") localStorage.removeItem(DEV_TOKEN);
        setUser(null);
      },
    });
  }, []);

  useEffect(() => {
    if (config?.auth_mode !== "supabase" || !supabase) return undefined;
    const { data } = supabase.auth.onAuthStateChange((event, session) => {
      if (event === "SIGNED_OUT" || !session) setUser(null);
      // Calling Supabase from inside this callback can deadlock; defer it.
      else if (event === "SIGNED_IN" || event === "USER_UPDATED") setTimeout(loadMe, 0);
    });
    return () => data.subscription.unsubscribe();
  }, [config, loadMe]);

  const signInAs = useCallback(async (email) => {
    const out = await api.post("/api/auth/dev/login", { email });
    localStorage.setItem(DEV_TOKEN, out.access_token);
    setUser(out.user);
    return out.user;
  }, []);

  const registerDev = useCallback(async (payload) => {
    const out = await api.post("/api/auth/dev/register", payload);
    localStorage.setItem(DEV_TOKEN, out.access_token);
    setUser(out.user);
    return out.user;
  }, []);

  const signInWithPassword = useCallback(
    async (email, password) => {
      const { error } = await supabase.auth.signInWithPassword({ email, password });
      if (error) throw new Error(error.message);
      const me = await loadMe();
      if (!me) throw new Error("You signed in, but the NestManager server did not accept the session. Ask the owner to check the API's Supabase settings.");
      return me;
    },
    [loadMe],
  );

  const signUp = useCallback(
    async ({ email, password, full_name }) => {
      const { data, error } = await supabase.auth.signUp({
        email,
        password,
        options: { data: { full_name }, emailRedirectTo: window.location.origin },
      });
      if (error) throw new Error(error.message);
      if (!data.session) return { needsConfirmation: true };
      const me = await loadMe();
      if (!me) throw new Error("Your account was created, but the server could not load it. Try signing in.");
      return { user: me };
    },
    [loadMe],
  );

  const signOut = useCallback(async () => {
    if (mode === "supabase" && supabase) await supabase.auth.signOut();
    else localStorage.removeItem(DEV_TOKEN);
    // Discard the previous account's in-memory data and return destination.
    window.location.replace("/login");
  }, []);

  const value = useMemo(
    () => ({ config, user, status, bootError, boot, refreshUser: loadMe, setUser, signInAs, registerDev, signInWithPassword, signUp, signOut }),
    [config, user, status, bootError, boot, loadMe, signInAs, registerDev, signInWithPassword, signUp, signOut],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside <AuthProvider>");
  return context;
}

export function useRole(...roles) {
  const { user } = useAuth();
  return Boolean(user && roles.includes(user.role));
}

export const STAFF_ROLES = ["owner", "manager"];

/** Route guard: signs the visitor in first, then checks the role. */
export function RequireAuth({ roles, children, fallback }) {
  const { user, status } = useAuth();
  const location = useLocation();
  if (status !== "ready") return null;
  if (!user) return <Navigate to="/login" replace state={{ from: `${location.pathname}${location.search}` }} />;
  if (roles && !roles.includes(user.role)) return fallback ?? null;
  return children;
}
