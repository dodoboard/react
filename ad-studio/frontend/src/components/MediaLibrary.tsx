import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Camera, Film, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";

/** The business's own photos / clips for photo-mode ads (no ComfyUI needed). */
export default function MediaLibrary({ productId }: { productId: number }) {
  const qc = useQueryClient();
  const ref = useRef<HTMLInputElement>(null);
  const [drag, setDrag] = useState(false);
  const { data } = useQuery({ queryKey: ["media", productId], queryFn: () => api.productMedia(productId) });
  const inv = () => qc.invalidateQueries({ queryKey: ["media", productId] });
  const up = useMutation({ mutationFn: (fs: File[]) => api.uploadProductMedia(productId, fs), onSuccess: (r) => { inv(); toast.success(`${r.length} dosya eklendi`); }, onError: (e: Error) => toast.error(e.message) });
  const del = useMutation({ mutationFn: api.deleteProductMedia, onSuccess: inv });
  const note = useMutation({ mutationFn: ({ id, n }: { id: number; n: string }) => api.patchProductMedia(id, { note: n }), onSuccess: inv });
  const pick = (list: FileList | null) => list && list.length && up.mutate(Array.from(list));

  return (
    <div>
      <button type="button" onClick={() => ref.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files); }}
        className={cn("flex w-full items-center justify-center gap-3 rounded-2xl border-2 border-dashed p-5 text-sm transition",
          drag ? "border-brand bg-brand/10" : "border-line bg-elev/30 text-muted hover:border-brand/50 hover:text-fg")}>
        <Upload className={cn("h-5 w-5", up.isPending && "animate-bounce")} />
        {up.isPending ? "Yükleniyor…" : "İşletmenin fotoğraf ve kısa videolarını sürükle (JPG, PNG, MP4, MOV) — 4-12 adet ideal"}
      </button>
      <input ref={ref} type="file" multiple accept="image/*,video/mp4,video/quicktime,video/webm" hidden onChange={(e) => { pick(e.target.files); e.target.value = ""; }} />
      {!!data?.length && (
        <div className="mt-3 grid grid-cols-3 gap-2 sm:grid-cols-4 lg:grid-cols-6">
          {data.map((m, i) => (
            <div key={m.id} className="group relative overflow-hidden rounded-xl border border-line bg-elev">
              <div className="aspect-[3/4]">
                {m.kind === "video" ? <video src={m.url} muted className="h-full w-full object-cover" /> : <img src={m.url} className="h-full w-full object-cover" />}
              </div>
              <span className="absolute left-1.5 top-1.5 flex items-center gap-1 rounded-md bg-black/60 px-1.5 py-0.5 text-[10px] font-bold text-white">
                {m.kind === "video" ? <Film className="h-3 w-3" /> : <Camera className="h-3 w-3" />}{i + 1}</span>
              <button type="button" onClick={() => del.mutate(m.id)} className="absolute right-1.5 top-1.5 hidden rounded-md bg-black/60 p-1 text-white group-hover:block"><Trash2 className="h-3 w-3" /></button>
              <input defaultValue={m.note} placeholder="not (ör. vitrin)" onBlur={(e) => e.target.value !== m.note && note.mutate({ id: m.id, n: e.target.value })}
                className="w-full border-t border-line bg-panel px-2 py-1 text-[11px] outline-none" />
            </div>
          ))}
        </div>
      )}
      <p className="mt-2 text-[11px] text-muted">Gerçek fotoğraflar en inandırıcı reklamı verir; ComfyUI gerekmez. Notlar, senaryonun hangi kareyi nerede kullanacağını iyileştirir.</p>
    </div>
  );
}
