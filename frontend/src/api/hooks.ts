import { useMutation, useQuery, useQueryClient, type UseQueryOptions } from "@tanstack/react-query";
import { toast } from "sonner";
import { api } from "./client";

export function useApi<T>(key: unknown[], path: string | null, opts: Partial<UseQueryOptions<T>> = {}) {
  return useQuery<T>({
    queryKey: key,
    queryFn: () => api<T>(path!),
    enabled: path !== null && (opts.enabled ?? true),
    ...opts,
  });
}

type Method = "POST" | "PATCH" | "DELETE" | "PUT";

/** Mutation helper: toasts on success/error and invalidates the given query keys. */
export function useAction<TVars = unknown, TRes = unknown>(
  method: Method,
  path: string | ((v: TVars) => string),
  { invalidate = [], success, body }: { invalidate?: string[]; success?: string | ((r: TRes) => string); body?: (v: TVars) => unknown } = {},
) {
  const qc = useQueryClient();
  return useMutation<TRes, Error, TVars>({
    mutationFn: (vars) =>
      api<TRes>(typeof path === "function" ? path(vars) : path, {
        method,
        json: method === "DELETE" ? undefined : body ? body(vars) : vars,
      }),
    onSuccess: (res) => {
      invalidate.forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      if (success) toast.success(typeof success === "function" ? success(res) : success);
    },
    onError: (e) => toast.error(e.message),
  });
}
