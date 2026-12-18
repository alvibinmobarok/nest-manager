import { useRef, useState } from "react";
import { FileUp, Paperclip, X } from "lucide-react";
import { checkFile, useUpload } from "../lib/upload";
import { Button, cx } from "./ui";

/**
 * Uploads files as soon as they are picked and reports the stored refs:
 * onChange([{ bucket, path, file_name, content_type, url? }, ...]).
 */
export default function FilePicker({ bucket, value = [], onChange, multiple = false, images = false, label = "Attach a file", max = 4 }) {
  const input = useRef(null);
  const upload = useUpload();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function pick(event) {
    const files = Array.from(event.target.files ?? []);
    event.target.value = "";
    if (!files.length) return;
    setError(null);
    const problem = files.map((f) => checkFile(f, { images })).find(Boolean);
    if (problem) {
      setError(problem);
      return;
    }
    setBusy(true);
    try {
      const refs = [];
      for (const file of files.slice(0, Math.max(1, max - value.length))) refs.push(await upload(bucket, file));
      onChange(multiple ? [...value, ...refs].slice(0, max) : refs.slice(0, 1));
    } catch (e) {
      setError(e.message || "The upload failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <input
        ref={input}
        type="file"
        className="sr-only"
        tabIndex={-1}
        accept={images ? "image/jpeg,image/png,image/webp" : "image/jpeg,image/png,image/webp,application/pdf"}
        multiple={multiple}
        onChange={pick}
        aria-hidden
      />
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="secondary" size="sm" icon={FileUp} busy={busy} onClick={() => input.current?.click()} disabled={multiple && value.length >= max}>
          {busy ? "Uploading" : label}
        </Button>
        {value.map((ref, i) => (
          <span key={ref.path} className={cx("inline-flex items-center gap-1.5 rounded-full bg-line-soft pl-2.5 pr-1 py-0.5 text-sm max-w-64")}>
            <Paperclip className="size-3.5 shrink-0" aria-hidden />
            <span className="truncate">{ref.file_name}</span>
            <button type="button" className="p-0.5 rounded-full hover:bg-line" aria-label={`Remove ${ref.file_name}`} onClick={() => onChange(value.filter((_, j) => j !== i))}>
              <X className="size-3.5" aria-hidden />
            </button>
          </span>
        ))}
      </div>
      <p className={cx("text-xs mt-1", error ? "text-red" : "text-ink-soft")}>{error ?? (images ? "JPG, PNG or WEBP, up to 5 MB." : "JPG, PNG, WEBP or PDF, up to 5 MB.")}</p>
    </div>
  );
}
