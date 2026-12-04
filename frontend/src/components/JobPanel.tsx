import { useState } from "react";
import { toast } from "sonner";

import { DownloadPanel } from "@/components/DownloadPanel";
import { ProgressViewer } from "@/components/ProgressViewer";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { deleteJob, retryJob } from "@/services/api";
import { formatWhen } from "@/lib/utils";
import type { JobDetail } from "@/types/job";

interface JobPanelProps {
  job: JobDetail;
  onRemoved: () => void;
}

export function JobPanel({ job, onRemoved }: JobPanelProps) {
  const [busy, setBusy] = useState(false);
  const departments = job.departments ?? [];

  async function remove() {
    setBusy(true);
    try {
      await deleteJob(job.id);
      toast.success("Vídeo removido da fila.");
      onRemoved();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Não foi possível remover.");
    } finally {
      setBusy(false);
    }
  }

  async function retry() {
    setBusy(true);
    try {
      await retryJob(job.id);
      toast.success("Vídeo recolocado na fila.");
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Não foi possível reprocessar.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col gap-6">
      <header className="space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-xs uppercase tracking-[0.16em] text-muted-foreground">Vídeo</p>
            <h1 className="font-serif text-4xl tracking-tight">{job.original_filename}</h1>
          </div>
          <div className="flex gap-2">
            <Badge variant="outline">{job.language.toUpperCase()}</Badge>
            <Badge>{statusLabel(job)}</Badge>
          </div>
        </div>
        <Progress value={job.overall_progress_pct} aria-label="Progresso geral" />
        <p className="text-sm text-muted-foreground">
          {Math.round(job.overall_progress_pct)}%
          {job.current_department_title ? ` · ${job.current_department_title}` : ""} · enviado {formatWhen(job.created_at)}
        </p>
      </header>
      <Separator />
      {job.status === "queued" ? (
        <Card>
          <CardHeader>
            <CardTitle>Na fila</CardTitle>
            <CardDescription>
              Posição {job.queue_position ?? "—"}. O processamento começa quando o vídeo da frente terminar.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <AlertDialog>
              <AlertDialogTrigger asChild>
                <Button variant="destructive" disabled={busy}>
                  Remover da fila
                </Button>
              </AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogHeader>
                  <AlertDialogTitle>Remover da fila?</AlertDialogTitle>
                  <AlertDialogDescription>
                    O vídeo enviado será apagado. Isso só é possível enquanto o processamento não começou.
                  </AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel>Cancelar</AlertDialogCancel>
                  <AlertDialogAction onClick={() => void remove()}>Remover</AlertDialogAction>
                </AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
          </CardContent>
        </Card>
      ) : null}
      {job.status === "failed" ? (
        <Card>
          <CardHeader>
            <CardTitle>O processamento parou</CardTitle>
            <CardDescription>{job.error || "A etapa atual não terminou."}</CardDescription>
          </CardHeader>
          <CardContent className="flex gap-2">
            <Button onClick={() => void retry()} disabled={busy}>
              Tentar de novo
            </Button>
            <Tooltip>
              <TooltipTrigger asChild>
                <Button variant="outline" onClick={() => void remove()} disabled={busy}>
                  Apagar
                </Button>
              </TooltipTrigger>
              <TooltipContent>Remove o vídeo e os arquivos parciais.</TooltipContent>
            </Tooltip>
          </CardContent>
        </Card>
      ) : null}
      {departments.length > 0 && job.status !== "queued" ? (
        <Tabs defaultValue="andamento">
          <TabsList>
            <TabsTrigger value="andamento">Andamento</TabsTrigger>
            <TabsTrigger value="registro">Registro</TabsTrigger>
            {job.status === "completed" ? <TabsTrigger value="materiais">Materiais</TabsTrigger> : null}
          </TabsList>
          <TabsContent value="andamento">
            <ProgressViewer departments={departments} />
          </TabsContent>
          <TabsContent value="registro">
            <ScrollArea className="h-[32rem] rounded-lg border bg-card">
              <pre className="whitespace-pre-wrap p-4 text-xs leading-relaxed">
                {job.progress_markdown || "O registro ainda não foi gravado."}
              </pre>
            </ScrollArea>
          </TabsContent>
          {job.status === "completed" ? (
            <TabsContent value="materiais">
              <DownloadPanel jobId={job.id} />
            </TabsContent>
          ) : null}
        </Tabs>
      ) : null}
    </div>
  );
}

function statusLabel(job: JobDetail): string {
  if (job.status === "queued") return job.queue_position ? `Na fila · ${job.queue_position}º` : "Na fila";
  if (job.status === "processing") return "Em processamento";
  if (job.status === "completed") return "Concluído";
  if (job.status === "failed") return "Com erro";
  return "Cancelado";
}
