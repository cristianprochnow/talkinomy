import { useEffect, useRef, useState } from "react";

import { fetchJobs } from "@/services/api";
import type { JobDetail } from "@/types/job";

export function useSSEProgress() {
  const [jobs, setJobs] = useState<JobDetail[]>([]);
  const [connected, setConnected] = useState(false);

  const sawStream = useRef(false);

  useEffect(() => {
    let cancelled = false;
    fetchJobs()
      .then((items) => {
        if (!cancelled && !sawStream.current) setJobs(items);
      })
      .catch(() => {
        /* o SSE reidrata em seguida */
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let source: EventSource | null = null;
    let timer = 0;
    let stopped = false;

    const connect = () => {
      source = new EventSource("/api/v1/events/stream");
      source.onopen = () => setConnected(true);
      source.onmessage = (event) => {
        sawStream.current = true;
        const payload = JSON.parse(event.data) as { jobs: JobDetail[] };
        setJobs(payload.jobs);
      };
      source.onerror = () => {
        setConnected(false);
        source?.close();
        if (!stopped) timer = window.setTimeout(connect, 2000);
      };
    };

    connect();
    return () => {
      stopped = true;
      window.clearTimeout(timer);
      source?.close();
    };
  }, []);

  return { jobs, connected };
}
