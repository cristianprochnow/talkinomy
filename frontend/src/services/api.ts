import type { HealthReport, JobDetail, UploadResult } from "@/types/job";

async function readError(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: string };
    if (typeof body.detail === "string") return body.detail;
  } catch {
    /* a resposta nem sempre é JSON */
  }
  return "A operação não pôde ser concluída.";
}

export async function fetchJobs(): Promise<JobDetail[]> {
  const response = await fetch("/api/v1/jobs");
  if (!response.ok) throw new Error(await readError(response));
  return response.json() as Promise<JobDetail[]>;
}

export async function fetchJob(jobId: string): Promise<JobDetail> {
  const response = await fetch(`/api/v1/jobs/${jobId}`);
  if (!response.ok) throw new Error(await readError(response));
  return response.json() as Promise<JobDetail>;
}

export async function deleteJob(jobId: string): Promise<void> {
  const response = await fetch(`/api/v1/jobs/${jobId}`, { method: "DELETE" });
  if (!response.ok) throw new Error(await readError(response));
}

export async function retryJob(jobId: string): Promise<JobDetail> {
  const response = await fetch(`/api/v1/jobs/${jobId}/retry`, { method: "POST" });
  if (!response.ok) throw new Error(await readError(response));
  return response.json() as Promise<JobDetail>;
}

export async function fetchHealth(): Promise<HealthReport> {
  const response = await fetch("/health");
  if (!response.ok) throw new Error(await readError(response));
  return response.json() as Promise<HealthReport>;
}

export async function fetchMarkdown(jobId: string): Promise<string> {
  const response = await fetch(`/api/v1/jobs/${jobId}/download/markdown?inline=true`);
  if (!response.ok) throw new Error(await readError(response));
  return response.text();
}

export function downloadUrl(jobId: string, kind: "markdown" | "pptx" | "pdf" | "audio"): string {
  return `/api/v1/jobs/${jobId}/download/${kind}`;
}

export type { UploadResult };
