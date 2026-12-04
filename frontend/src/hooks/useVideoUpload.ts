import { useState } from "react";
import { toast } from "sonner";

import type { Language } from "@/types/job";

export interface UploadState {
  active: boolean;
  percent: number;
  loaded: number;
  total: number;
  speed: number;
}

const idle: UploadState = { active: false, percent: 0, loaded: 0, total: 0, speed: 0 };
const ALLOWED = [".mp4", ".mkv", ".webm", ".mov"];

export function useVideoUpload(onUploaded: (jobId: string) => void) {
  const [state, setState] = useState<UploadState>(idle);

  function upload(file: File, language: Language) {
    const extension = file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
    if (!ALLOWED.includes(extension)) {
      toast.error("Use um vídeo MP4, MKV, WEBM ou MOV.");
      return;
    }
    const form = new FormData();
    form.append("file", file);
    form.append("language", language);
    const xhr = new XMLHttpRequest();
    const started = Date.now();
    xhr.open("POST", "/api/v1/uploads");
    xhr.upload.onprogress = (event) => {
      if (!event.lengthComputable) return;
      const seconds = Math.max((Date.now() - started) / 1000, 0.001);
      setState({
        active: true,
        percent: (event.loaded / event.total) * 100,
        loaded: event.loaded,
        total: event.total,
        speed: event.loaded / seconds,
      });
    };
    xhr.onload = () => {
      setState(idle);
      if (xhr.status >= 200 && xhr.status < 300) {
        const body = JSON.parse(xhr.responseText) as { job_id: string };
        toast.success("Vídeo na fila.");
        onUploaded(body.job_id);
        return;
      }
      let detail = "Não foi possível enviar o vídeo.";
      try {
        const parsed = JSON.parse(xhr.responseText) as { detail?: string };
        if (parsed.detail) detail = parsed.detail;
      } catch {
        /* mantém a mensagem padrão */
      }
      toast.error(detail);
    };
    xhr.onerror = () => {
      setState(idle);
      toast.error("A conexão caiu durante o envio.");
    };
    setState({ active: true, percent: 0, loaded: 0, total: file.size, speed: 0 });
    xhr.send(form);
  }

  return { state, upload };
}
