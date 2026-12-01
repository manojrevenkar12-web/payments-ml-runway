import { useEffect, useState } from "react";
import type { Load, Snapshot } from "./types";

export function isSnapshot(x: unknown): x is Snapshot {
  const s = x as Snapshot;
  return !!s && Array.isArray(s.designs) && Array.isArray(s.events) && Array.isArray(s.onboarding) && typeof s.gpu === "object";
}

export function useSnapshot(url = "./snapshot.json"): Load<Snapshot> {
  const [state, setState] = useState<Load<Snapshot>>({ status: "loading" });
  useEffect(() => {
    let live = true;
    fetch(url)
      .then((r) => {
        if (!r.ok) throw new Error(`${url} returned ${r.status}. Run \`runway snapshot\` to write it.`);
        return r.json();
      })
      .then((j) => {
        if (!isSnapshot(j)) throw new Error(`${url} is not a runway snapshot. Run \`runway snapshot\` again.`);
        if (live) setState({ status: "ready", data: j });
      })
      .catch((e: Error) => live && setState({ status: "error", message: e.message }));
    return () => {
      live = false;
    };
  }, [url]);
  return state;
}
