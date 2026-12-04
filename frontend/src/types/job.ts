export type Language = "pt-br" | "en-us";
export type JobStatus = "queued" | "processing" | "completed" | "failed" | "cancelled";
export type DepartmentStatus = "pending" | "running" | "completed" | "error";

export interface DepartmentState {
  id: string;
  title: string;
  description: string;
  status: DepartmentStatus;
  started_at: string | null;
  finished_at: string | null;
  duration_sec: number | null;
  progress_pct: number;
  summary: string | null;
  steps: string[];
}

export interface JobDetail {
  id: string;
  original_filename: string;
  language: Language;
  status: JobStatus;
  overall_progress_pct: number;
  current_department: string | null;
  current_department_title: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  raw_video_deleted: boolean;
  error: string | null;
  queue_position: number | null;
  departments?: DepartmentState[];
  progress_markdown?: string;
}

export interface HealthReport {
  status: "ok" | "degraded";
  api: "ok";
  ollama: "ok" | "down";
  workspace_writable: boolean;
  worker: "ok" | "down";
  pipeline_mode: string | null;
}

export interface UploadResult {
  job_id: string;
  status: JobStatus;
  original_filename: string;
  language: Language;
}
