import { BookOpen, Settings, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { toast } from "sonner";
import { api } from "@/api/client";
import { useApi, useAction } from "@/api/hooks";
import type { User } from "@/api/types";
import { Badge, Card, Loading, PageHeader } from "@/components/ui";
import { fmt, roleLabel } from "@/lib/format";
import { useQueryClient } from "@tanstack/react-query";

function UserRow({ u }: { u: User }) {
  const update = useAction<Partial<User>>("PATCH", `/users/${u.id}`, { invalidate: ["users"], success: "User updated" });
  return (
    <tr className="hover:bg-elevated/40">
      <td className="table-cell"><p className="font-medium">{u.full_name}</p><p className="text-xs text-muted">{u.email}</p></td>
      <td className="table-cell">
        <select className="input w-44 py-1.5" value={u.role} onChange={(e) => update.mutate({ role: e.target.value as User["role"] })}>
          {Object.entries(roleLabel).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </td>
      <td className="table-cell text-muted">{fmt.relative(u.last_login)}</td>
      <td className="table-cell">
        <button onClick={() => update.mutate({ is_active: !u.is_active })}><Badge tone={u.is_active ? "ok" : "muted"} dot>{u.is_active ? "Active" : "Disabled"}</Badge></button>
      </td>
    </tr>
  );
}

export default function Admin() {
  const qc = useQueryClient();
  const { data: users } = useApi<User[]>(["users"], "/users");
  const { data: docs } = useApi<{ name: string; title: string; chunks: number; characters: number; uploaded: boolean }[]>(["knowledge"], "/ai/knowledge");
  const { data: status } = useApi<{ provider: string; model: string; llm_enabled: boolean }>(["ai-status"], "/ai/status");
  const file = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);
  const upload = async (f: File) => {
    setUploading(true);
    try {
      const body = new FormData();
      body.append("file", f);
      const r = await api<{ chunks: number }>("/ai/knowledge/upload", { method: "POST", body });
      toast.success(`Indexed ${f.name} (${r.chunks} sections)`);
      qc.invalidateQueries({ queryKey: ["knowledge"] });
    } catch (e) { toast.error((e as Error).message); } finally { setUploading(false); }
  };
  return (
    <>
      <PageHeader title="Administration" icon={<Settings className="h-5 w-5" />} subtitle="Users, roles and the AI knowledge base." />
      <div className="grid gap-4 xl:grid-cols-[1.4fr_1fr]">
        <Card title="Users & roles" subtitle="Role-based access control: each role can only change what it owns">
          {!users ? <Loading /> : (
            <div className="-mx-5 overflow-x-auto">
              <table className="w-full min-w-[560px]">
                <thead className="border-b border-line"><tr>{["User", "Role", "Last login", "Status"].map((h) => <th key={h} className="table-head">{h}</th>)}</tr></thead>
                <tbody className="divide-y divide-line/60">{users.map((u) => <UserRow key={u.id} u={u} />)}</tbody>
              </table>
            </div>
          )}
        </Card>
        <div className="space-y-4">
          <Card title="AI provider">
            <p className="text-sm">{status?.llm_enabled ? <>Connected to <b>{status.provider}</b> · <code className="font-mono text-xs">{status.model}</code></> : "Running the built-in offline intelligence engine."}</p>
            <p className="mt-2 text-xs text-muted">Set <code className="font-mono">GROQ_API_KEY</code>, <code className="font-mono">OPENAI_API_KEY</code> or <code className="font-mono">LLM_PROVIDER=ollama</code> to enable LLM function calling.</p>
          </Card>
          <Card title={<span className="flex items-center gap-2"><BookOpen className="h-4 w-4 text-accent" /> Knowledge base</span>}
            action={<>
              <input ref={file} type="file" accept=".md,.txt,.pdf" hidden onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />
              <button className="btn-ghost py-1 text-xs" disabled={uploading} onClick={() => file.current?.click()}><Upload className="h-3.5 w-3.5" /> Upload</button>
            </>}>
            <ul className="space-y-2">
              {docs?.map((d) => (
                <li key={d.name} className="flex items-center justify-between rounded-xl border border-line bg-elevated/40 px-3 py-2">
                  <div className="min-w-0"><p className="truncate text-sm font-medium">{d.title}</p><p className="text-xs text-faint">{d.name} · {d.chunks} sections</p></div>
                  {d.uploaded && <Badge tone="accent">Uploaded</Badge>}
                </li>
              ))}
            </ul>
          </Card>
        </div>
      </div>
    </>
  );
}
