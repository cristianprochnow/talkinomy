import type { ReactNode } from "react";
import { useParams } from "react-router-dom";

import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar";
import { STATUS_LABEL } from "@/hooks/useQueue";
import type { JobDetail, JobStatus } from "@/types/job";

const BADGE: Record<JobStatus, "default" | "secondary" | "success" | "destructive" | "outline"> = {
  processing: "default",
  queued: "secondary",
  completed: "success",
  failed: "destructive",
  cancelled: "outline",
};

interface QueueSidebarProps {
  groups: { status: JobStatus; label: string; items: JobDetail[] }[];
  connected: boolean;
  onSelect: (jobId: string) => void;
  upload: ReactNode;
}

export function QueueSidebar({ groups, connected, onSelect, upload }: QueueSidebarProps) {
  const selectedId = useParams().jobId;
  return (
    <Sidebar>
      <SidebarHeader>
        <p className="font-serif text-2xl tracking-tight">Talkinomy</p>
        <p className="mt-1 text-sm text-stone-300">Videoaula em material de estudo</p>
      </SidebarHeader>
      <div className="px-5 pb-2 text-stone-100 [&_button]:border-white/20 [&_button]:bg-white/5 [&_button]:text-stone-100 [&_p]:text-stone-300 [&_span]:text-stone-200">
        {upload}
      </div>
      <SidebarContent>
        <ScrollArea className="h-full">
          {groups.length === 0 ? (
            <p className="px-6 py-4 text-sm text-stone-400">Nenhum vídeo por enquanto.</p>
          ) : (
            groups.map((group) => (
              <SidebarGroup key={group.status}>
                <SidebarGroupLabel>{group.label}</SidebarGroupLabel>
                <SidebarMenu>
                  {group.items.map((job) => (
                    <SidebarMenuItem key={job.id}>
                      <SidebarMenuButton data-active={job.id === selectedId} onClick={() => onSelect(job.id)}>
                        <span className="flex items-start justify-between gap-2">
                          <span className="line-clamp-2 font-medium">{job.original_filename}</span>
                          <Badge variant={BADGE[job.status]} className="shrink-0">
                            {job.status === "queued" && job.queue_position
                              ? `${job.queue_position}º`
                              : `${Math.round(job.overall_progress_pct)}%`}
                          </Badge>
                        </span>
                        <Progress
                          value={job.overall_progress_pct}
                          className="h-1 bg-white/10"
                          indicatorClassName="bg-stone-100"
                          aria-label={`Progresso de ${job.original_filename}`}
                        />
                        <span className="text-[11px] uppercase tracking-wide text-stone-400">
                          {STATUS_LABEL[job.status].replace("Concluídos", "Concluído").replace("Com erro", "Erro")} ·{" "}
                          {job.language}
                        </span>
                      </SidebarMenuButton>
                    </SidebarMenuItem>
                  ))}
                </SidebarMenu>
              </SidebarGroup>
            ))
          )}
        </ScrollArea>
      </SidebarContent>
      <SidebarFooter>{connected ? "Fila ao vivo" : "Reconectando a fila…"}</SidebarFooter>
    </Sidebar>
  );
}
