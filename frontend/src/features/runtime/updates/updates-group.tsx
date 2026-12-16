import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useLocation } from "react-router-dom";

import { AlertMessage } from "@/components/alert-message";
import { Button } from "@/components/ui/button";
import { useAuthStore, usePermission } from "@/features/auth/hooks/use-auth";
import { AdvancedSettingsGroup } from "@/features/settings/components/advanced-settings-group";
import { ApiError } from "@/lib/api-client";
import { getUpdateStatus, runUpdateAction } from "./api";
import { UpdatesPanel } from "./updates-panel";

const labels = {
  title: "updates.title",
  description: "updates.description",
  show: "updates.show",
  hide: "updates.hide",
};

export function UpdatesGroup() {
  const { hash } = useLocation();
  const user = useAuthStore((state) => state.user?.id ?? state.authMode);
  const allowed = usePermission("security:write");
  const open = hash === "#updates";

  if (!allowed) return null;
  return (
    <div id="updates" className="scroll-mt-16">
      <AdvancedSettingsGroup
        key={open ? "linked" : "closed"}
        labels={labels}
        defaultOpen={open}
        scrollToId={open ? "updates" : undefined}
      >
        <UpdatesBody key={user} user={user} />
      </AdvancedSettingsGroup>
    </div>
  );
}

function actionError(error: Error) {
  if (error instanceof ApiError) {
    if (error.status === 409) return "updates.changed";
    if (error.status === 403 || error.status === 401) return "updates.denied";
    if (error.status === 0 || error.status >= 500) return "updates.uncertain";
  }
  return "updates.failed";
}

function UpdatesBody({ user }: { user: string }) {
  const { t } = useTranslation();
  const client = useQueryClient();
  const queryKey = ["runtime", "updates", user];
  const status = useQuery({
    queryKey,
    queryFn: ({ signal }) => getUpdateStatus(signal),
    retry: false,
    gcTime: 0,
    refetchInterval: ({ state }) => {
      if (state.error instanceof ApiError && [401, 403].includes(state.error.status)) return false;
      if (state.error || state.data?.availability === "unavailable") return 5_000;
      if (state.data?.active) return 2_000;
      return state.data?.availability === "ready" ? 30_000 : false;
    },
  });
  const action = useMutation({
    mutationFn: runUpdateAction,
    retry: false,
    // Never queue an installation to replay later when the browser comes online.
    networkMode: "always",
    onMutate: () => client.cancelQueries({ queryKey }),
    onSuccess: async (next) => {
      await client.cancelQueries({ queryKey });
      client.setQueryData(queryKey, next);
    },
    onError: () => client.invalidateQueries({ queryKey }),
  });
  if (status.error instanceof ApiError && [401, 403].includes(status.error.status)) {
    return <AlertMessage variant="error">{t("updates.denied")}</AlertMessage>;
  }
  const current = status.data;
  // The Python package uses PEP 440 for betas, while the frontend uses semver.
  const canonical = (version: string) => version.replace(/^v/, "").replace(/(\d)b(\d+)$/, "$1-beta.$2");
  const replaced = current?.availability === "ready" && !current.active &&
    canonical(current.currentVersion) !== canonical(__APP_VERSION__);
  return (
    <>
      {status.isPending && !status.isPaused ? <p role="status" className="text-sm">{t("common.loading")}</p> : null}
      {status.isError || status.isPaused ? (
        <div role="alert" className="flex flex-wrap items-center gap-3">
          <AlertMessage variant="warning">{t(current ? "updates.reconnecting" : "updates.unreachable")}</AlertMessage>
          <Button size="sm" variant="outline" disabled={status.isFetching} onClick={() => void status.refetch()}>
            {t("common.actions.retry")}
          </Button>
        </div>
      ) : null}
      {action.error ? <div role="alert"><AlertMessage variant="error">{t(actionError(action.error))}</AlertMessage></div> : null}
      {replaced && !status.isError && !status.isPaused ? (
        <div role="status" className="flex flex-wrap items-center gap-3">
          <AlertMessage variant="success">{t("updates.replaced", { version: current.currentVersion })}</AlertMessage>
          <Button size="sm" onClick={() => window.location.reload()}>
            <RefreshCw aria-hidden="true" />{t("updates.reload")}
          </Button>
        </div>
      ) : null}
      {current ? (
        <UpdatesPanel
          key={JSON.stringify(current.policy)}
          status={current}
          busy={action.isPending || status.isError || status.isPaused || !!replaced}
          pending={action.isPending ? action.variables.kind : null}
          execute={action.mutate}
        />
      ) : null}
    </>
  );
}
