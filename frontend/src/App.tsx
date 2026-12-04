import { useEffect, useState } from "react";
import { Navigate, Route, Routes, useNavigate, useParams } from "react-router-dom";

import { JobPanel } from "@/components/JobPanel";
import { QueueSidebar } from "@/components/QueueSidebar";
import { UploadZone } from "@/components/UploadZone";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useQueue } from "@/hooks/useQueue";
import { useSSEProgress } from "@/hooks/useSSEProgress";
import { useVideoUpload } from "@/hooks/useVideoUpload";
import { fetchHealth, fetchJob } from "@/services/api";
import type { HealthReport, JobDetail, Language } from "@/types/job";

export function App() {
  const navigate = useNavigate();
  const { jobs, connected } = useSSEProgress();
  const groups = useQueue(jobs);
  const [language, setLanguage] = useState<Language>("pt-br");
  const [health, setHealth] = useState<HealthReport | null>(null);
  const upload = useVideoUpload((jobId) => navigate(`/jobs/${jobId}`));

  useEffect(() => {
    fetchHealth()
      .then(setHealth)
      .catch(() => setHealth(null));
  }, [connected]);

  return (
    <div className="flex min-h-screen">
      <QueueSidebar
        groups={groups}
        connected={connected}
        upload={
          <UploadZone
            compact
            language={language}
            onLanguageChange={setLanguage}
            state={upload.state}
            onFile={(file) => upload.upload(file, language)}
          />
        }
        onSelect={(jobId) => navigate(`/jobs/${jobId}`)}
      />
      <main className="min-w-0 flex-1 overflow-y-auto px-8 py-8">
        {health && health.status === "degraded" ? (
          <p className="mb-6 rounded-md border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-950">
            {health.worker === "down" ? "O worker ainda não respondeu. " : ""}
            {health.ollama === "down" ? "O Ollama está indisponível. " : ""}
            {health.pipeline_mode === "stub" ? "A fila está em modo de simulação." : ""}
          </p>
        ) : null}
        <Routes>
          <Route path="/" element={<Home onFile={(file) => upload.upload(file, language)} language={language} onLanguageChange={setLanguage} uploading={upload.state} />} />
          <Route path="/jobs/:jobId" element={<SelectedJob jobs={jobs} onRemoved={() => navigate("/")} />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}

function Home({
  onFile,
  language,
  onLanguageChange,
  uploading,
}: {
  onFile: (file: File) => void;
  language: Language;
  onLanguageChange: (language: Language) => void;
  uploading: ReturnType<typeof useVideoUpload>["state"];
}) {
  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-8 pt-8">
      <div>
        <p className="text-xs uppercase tracking-[0.18em] text-muted-foreground">Estudo local</p>
        <h1 className="mt-2 font-serif text-5xl tracking-tight">Da aula para o caderno</h1>
        <p className="mt-4 max-w-2xl text-lg leading-relaxed text-muted-foreground">
          Envie uma gravação longa. O Talkinomy extrai o áudio e os slides, escreve um resumo, monta a apresentação e
          narra o material neste computador.
        </p>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Novo vídeo</CardTitle>
          <CardDescription>Um vídeo por vez. O original é apagado quando os quatro materiais ficam prontos.</CardDescription>
        </CardHeader>
        <CardContent>
          <UploadZone
            language={language}
            onLanguageChange={onLanguageChange}
            state={uploading}
            onFile={onFile}
          />
        </CardContent>
      </Card>
    </div>
  );
}

function SelectedJob({
  jobs,
  onRemoved,
}: {
  jobs: ReturnType<typeof useSSEProgress>["jobs"];
  onRemoved: () => void;
}) {
  const params = useParams();
  const live = jobs.find((item) => item.id === params.jobId);
  const [detail, setDetail] = useState<JobDetail | null>(null);
  const [missing, setMissing] = useState(false);

  useEffect(() => {
    if (!params.jobId || live?.departments) return;
    let cancelled = false;
    setMissing(false);
    fetchJob(params.jobId)
      .then((job) => {
        if (!cancelled) setDetail(job);
      })
      .catch(() => {
        if (!cancelled) setMissing(true);
      });
    return () => {
      cancelled = true;
    };
  }, [params.jobId, live?.departments]);

  const job = live?.departments ? live : detail ?? live;
  if (missing && !live) {
    return <p className="pt-8 text-sm text-muted-foreground">Este vídeo não está na fila.</p>;
  }
  if (!job) {
    return (
      <div className="mx-auto max-w-3xl space-y-3 pt-8">
        <Skeleton className="h-10 w-2/3" />
        <Skeleton className="h-4 w-1/3" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }
  return <JobPanel job={job} onRemoved={onRemoved} />;
}
