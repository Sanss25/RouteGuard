import { useEffect, useRef, useState } from "react";
import { geocode } from "../api";
import type { Place } from "../types";

type Props = { label: string; value: Place | null; onChange: (p: Place | null) => void };

export default function PlaceInput({ label, value, onChange }: Props) {
  const [text, setText] = useState(value?.label ?? "");
  const [options, setOptions] = useState<Place[]>([]);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const skip = useRef(false);

  useEffect(() => {
    if (skip.current) { skip.current = false; return; }
    if (text.trim().length < 3) { setOptions([]); return; }
    const ctl = new AbortController();
    const t = setTimeout(async () => {          // 300ms debounce
      setBusy(true);
      try { setOptions(await geocode(text, ctl.signal)); setOpen(true); }
      catch { /* aborted or upstream error: keep previous options */ }
      finally { setBusy(false); }
    }, 300);
    return () => { clearTimeout(t); ctl.abort(); };
  }, [text]);

  return (
    <label className="field">
      <span>{label}</span>
      <div className="combo">
        <input
          value={text} placeholder="City or address" autoComplete="off"
          onChange={(e) => { setText(e.target.value); onChange(null); }}
          onFocus={() => options.length && setOpen(true)}
          onBlur={() => setTimeout(() => setOpen(false), 150)}
        />
        {busy && <i className="spin" />}
        {open && options.length > 0 && (
          <ul className="options">
            {options.map((o) => (
              <li key={o.label + o.lat} onMouseDown={() => {
                skip.current = true; setText(o.label); onChange(o); setOpen(false);
              }}>{o.label}</li>
            ))}
          </ul>
        )}
      </div>
      {!value && text.length >= 3 && !busy && <small className="hint">Pick a suggestion</small>}
    </label>
  );
}
