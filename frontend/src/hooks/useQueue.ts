import { useMemo } from "react";

import type { JobDetail, JobStatus } from "@/types/job";

const ORDER: JobStatus[] = ["processing", "queued", "completed", "failed"];

export const STATUS_LABEL: Record<JobStatus, string> = {
  processing: "Em processamento",
  queued: "Na fila",
  completed: "Concluídos",
  failed: "Com erro",
  cancelled: "Cancelados",
};

export function useQueue(jobs: JobDetail[]) {
  return useMemo(() => {
    return ORDER.map((status) => {
      const items = jobs.filter((job) => job.status === status);
      if (status === "queued") items.sort((a, b) => a.created_at.localeCompare(b.created_at));
      if (status === "completed" || status === "failed") {
        items.sort((a, b) => (b.finished_at ?? "").localeCompare(a.finished_at ?? ""));
      }
      return { status, label: STATUS_LABEL[status], items };
    }).filter((group) => group.items.length > 0);
  }, [jobs]);
}
