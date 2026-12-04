import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { formatDuration, formatWhen } from "@/lib/utils";
import type { DepartmentState } from "@/types/job";

const LABEL = {
  pending: "Pendente",
  running: "Em andamento",
  completed: "Concluído",
  error: "Erro",
} as const;

const VARIANT = {
  pending: "outline",
  running: "default",
  completed: "success",
  error: "destructive",
} as const;

export function ProgressViewer({ departments }: { departments: DepartmentState[] }) {
  return (
    <ol className="space-y-3">
      {departments.map((department, index) => (
        <li key={department.id}>
          <Card>
            <CardHeader className="pb-3">
              <div className="flex items-start justify-between gap-3">
                <CardTitle className="text-lg">
                  {index + 1}. {department.title}
                </CardTitle>
                <Badge variant={VARIANT[department.status]}>{LABEL[department.status]}</Badge>
              </div>
              <p className="text-sm text-muted-foreground">{department.description}</p>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <p className="text-muted-foreground">
                Início {formatWhen(department.started_at)} · Fim {formatWhen(department.finished_at)} ·{" "}
                {formatDuration(department.duration_sec)}
                {department.status === "running" ? ` · ${Math.round(department.progress_pct)}%` : ""}
              </p>
              {department.summary ? <p>{department.summary}</p> : null}
              {department.steps.length > 0 ? (
                <ScrollArea className="h-28 rounded-md border bg-muted/40">
                  <ul className="space-y-1 p-3 text-xs text-muted-foreground">
                    {department.steps.map((step, stepIndex) => (
                      <li key={`${department.id}-${stepIndex}`}>{step}</li>
                    ))}
                  </ul>
                </ScrollArea>
              ) : null}
            </CardContent>
          </Card>
        </li>
      ))}
    </ol>
  );
}
