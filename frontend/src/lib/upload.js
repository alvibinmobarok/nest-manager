// File uploads. In Supabase mode the browser uploads straight to Supabase
// Storage, into the user's own folder (<user id>/<uuid>-<name>), which the
// storage policies enforce. In local mode the API stores the file. Either way
// the page then sends only the returned path to FastAPI, which checks it.
import { useCallback } from "react";
import { api } from "./api";
import { supabase } from "./supabase";
import { useAuth } from "./auth";

export const ACCEPTED_TYPES = ["image/jpeg", "image/png", "image/webp", "application/pdf"];
export const MAX_MB = 5;

function safeName(name) {
  const cleaned = (name || "file").replace(/[^A-Za-z0-9._-]+/g, "-").replace(/^[-.]+|[-.]+$/g, "");
  return (cleaned || "file").slice(-100);
}

export function checkFile(file, { images = false } = {}) {
  const types = images ? ACCEPTED_TYPES.filter((t) => t.startsWith("image/")) : ACCEPTED_TYPES;
  if (!types.includes(file.type)) return images ? "Choose a JPG, PNG or WEBP image." : "Choose a JPG, PNG, WEBP or PDF file.";
  if (file.size > MAX_MB * 1024 * 1024) return `Files can be up to ${MAX_MB} MB.`;
  return null;
}

export async function uploadFile(bucket, file, { user, config }) {
  if (config?.storage_backend === "supabase") {
    if (!supabase) throw new Error("This site isn't connected to Supabase Storage. Set VITE_SUPABASE_URL and the publishable key.");
    const path = `${user.id}/${crypto.randomUUID()}-${safeName(file.name)}`;
    const { error } = await supabase.storage.from(bucket).upload(path, file, { contentType: file.type, upsert: false });
    if (error) throw new Error(error.message);
    return { bucket, path, file_name: file.name, content_type: file.type };
  }
  const form = new FormData();
  form.append("file", file);
  return api.upload("/api/files/upload", form, { bucket });
}

export function useUpload() {
  const { user, config } = useAuth();
  return useCallback((bucket, file) => uploadFile(bucket, file, { user, config }), [user, config]);
}
