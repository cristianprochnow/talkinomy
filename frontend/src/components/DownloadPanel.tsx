import { FileAudio, FileText, Presentation } from "lucide-react";
import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { downloadUrl, fetchMarkdown } from "@/services/api";

const FILES = [
  { kind: "markdown", label: "Markdown", icon: FileText },
  { kind: "pptx", label: "PowerPoint", icon: Presentation },
  { kind: "pdf", label: "PDF", icon: Presentation },
  { kind: "audio", label: "Áudio", icon: FileAudio },
] as const;

export function DownloadPanel({ jobId }: { jobId: string }) {
  const [markdown, setMarkdown] = useState("");

  useEffect(() => {
    let cancelled = false;
    fetchMarkdown(jobId)
      .then((text) => {
        if (!cancelled) setMarkdown(text);
      })
      .catch(() => {
        if (!cancelled) setMarkdown("");
      });
    return () => {
      cancelled = true;
    };
  }, [jobId]);

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle className="text-xl">Materiais</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {FILES.map((file) => {
              const Icon = file.icon;
              return (
                <Button key={file.kind} variant="outline" asChild>
                  <a href={downloadUrl(jobId, file.kind)} download>
                    <Icon className="h-4 w-4" />
                    {file.label}
                  </a>
                </Button>
              );
            })}
          </div>
          <audio controls preload="none" src={`${downloadUrl(jobId, "audio")}?inline=true`} className="w-full">
            O navegador não reproduziu o áudio.
          </audio>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle className="text-xl">Resumo</CardTitle>
        </CardHeader>
        <CardContent>
          {markdown ? (
            <article className="prose prose-stone max-w-none prose-headings:font-serif">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{markdown}</ReactMarkdown>
            </article>
          ) : (
            <p className="text-sm text-muted-foreground">O resumo aparece aqui quando o arquivo estiver pronto.</p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
