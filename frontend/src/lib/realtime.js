// Live updates. With Supabase configured (AUTH_MODE=supabase) pages get
// pushed changes: Postgres Changes for chat messages and notifications (RLS
// limits each user to their own rows) and Broadcast topics such as
// "availability". Without Supabase the same hook falls back to polling, so
// every page works offline in development.
import { useEffect, useRef } from "react";
import { supabase } from "./supabase";
import { useAuth } from "./auth";

export function useRealtimeAvailable() {
  const { config } = useAuth();
  return Boolean(supabase && config?.realtime && config?.auth_mode === "supabase");
}

// One shared channel per broadcast topic, however many components listen.
const topics = new Map();

function listenTopic(topic, event, handler) {
  let entry = topics.get(topic);
  if (!entry) {
    const listeners = new Set();
    const channel = supabase.channel(topic).on("broadcast", { event: "*" }, (message) => {
      listeners.forEach((l) => (l.event === "*" || l.event === message.event) && l.handler(message));
    });
    channel.subscribe();
    entry = { channel, listeners };
    topics.set(topic, entry);
  }
  const listener = { event, handler };
  entry.listeners.add(listener);
  return () => {
    entry.listeners.delete(listener);
    if (!entry.listeners.size) {
      supabase.removeChannel(entry.channel);
      topics.delete(topic);
    }
  };
}

/**
 * Calls onChange when the source changes.
 *   source = { table, filter, event }   Postgres Changes (e.g. filter "user_id=eq.<id>")
 *   source = { topic, event }           Broadcast topic
 *   source = null                       polling only
 * Without realtime, onChange(null) runs every `pollMs` while the tab is visible.
 */
export function useLive(source, onChange, { pollMs = 15000, enabled = true } = {}) {
  const live = useRealtimeAvailable();
  const callback = useRef(onChange);
  callback.current = onChange;
  const key = source ? JSON.stringify(source) : "";

  useEffect(() => {
    if (!enabled) return undefined;
    if (live && source) {
      if (source.topic) return listenTopic(source.topic, source.event || "*", (m) => callback.current(m));
      const channel = supabase
        .channel(`db:${source.table}:${Math.random().toString(36).slice(2, 10)}`)
        .on(
          "postgres_changes",
          { event: source.event || "*", schema: "public", table: source.table, ...(source.filter ? { filter: source.filter } : {}) },
          (payload) => callback.current(payload),
        )
        .subscribe();
      return () => {
        supabase.removeChannel(channel);
      };
    }
    if (!pollMs) return undefined;
    const timer = setInterval(() => {
      if (document.visibilityState === "visible") callback.current(null);
    }, pollMs);
    return () => clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, live, enabled, pollMs]);
}
