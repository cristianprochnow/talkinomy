import { Upload } from "lucide-react";
import { useRef, useState } from "react";

import { Progress } from "@/components/ui/progress";
import { Switch } from "@/components/ui/switch";
import type { UploadState } from "@/hooks/useVideoUpload";
import { formatBytes } from "@/lib/utils";
import type { Language } from "@/types/job";

interface UploadZoneProps {
  language: Language;
  onLanguageChange: (language: Language) => void;
  state: UploadState;
  onFile: (file: File) => void;
  compact?: boolean;
}

export function UploadZone({ language, onLanguageChange, state, onFile, compact = false }: UploadZoneProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);

  function take(file: File | undefined) {
    if (file && !state.active) onFile(file);
  }

  return (
    <div className={compact ? "space-y-3" : "space-y-4"}>
      <button
        type="button"
        disabled={state.active}
        onClick={() => inputRef.current?.click()}
        onDragOver={(event) => {
          event.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(event) => {
          event.preventDefault();
          setOver(false);
          take(event.dataTransfer.files[0]);
        }}
        className={`flex w-full flex-col items-center justify-center rounded-lg border border-dashed text-center transition-colors ${
          compact ? "px-3 py-4" : "px-6 py-10"
        } ${over ? "border-primary bg-primary/5" : "border-border bg-card hover:bg-accent/60"}`}
      >
        <Upload className={compact ? "mb-2 h-4 w-4" : "mb-3 h-5 w-5"} />
        <span className="text-sm font-medium">Solte o vídeo aqui</span>
        <span className="mt-1 text-xs text-muted-foreground">MP4, MKV, WEBM ou MOV · até 10 GB</span>
      </button>
      <input
        ref={inputRef}
        type="file"
        accept=".mp4,.mkv,.webm,.mov,video/mp4,video/webm,video/quicktime,video/x-matroska"
        className="hidden"
        onChange={(event) => {
          take(event.target.files?.[0]);
          event.target.value = "";
        }}
      />
      <div className="space-y-2">
        <p className="text-xs font-medium text-muted-foreground">Idioma do vídeo e dos materiais</p>
        <div className="flex items-center justify-between gap-3">
          <span className={language === "pt-br" ? "text-sm font-semibold" : "text-sm text-muted-foreground"}>PT-BR</span>
          <Switch
            checked={language === "en-us"}
            onCheckedChange={(checked) => onLanguageChange(checked ? "en-us" : "pt-br")}
            aria-label="Idioma do vídeo e dos materiais"
            disabled={state.active}
          />
          <span className={language === "en-us" ? "text-sm font-semibold" : "text-sm text-muted-foreground"}>EN-US</span>
        </div>
      </div>
      {state.active ? (
        <div className="space-y-2">
          <Progress value={state.percent} aria-label="Progresso do envio" />
          <p className="text-xs text-muted-foreground">
            {state.percent.toFixed(0)}% · {formatBytes(state.loaded)} / {formatBytes(state.total)} · {formatBytes(state.speed)}/s
          </p>
        </div>
      ) : null}
    </div>
  );
}
