import { useEffect, useRef } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, Card, Spinner } from "../../components/ui";
import { formatDateTime } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { adminJobSources } from "../../services/endpoints";

const ACCOUNT_KEY = ["admin", "job-sources", "telegram-account"] as const;

export function TelegramAccountCard({
  onSynced,
  className = "mb-6",
  showJobSourcesLink = false,
}: {
  onSynced?: () => void;
  className?: string;
  showJobSourcesLink?: boolean;
}) {
  const toast = useToast();
  const queryClient = useQueryClient();
  const autoQrStarted = useRef(false);

  const account = useQuery({
    queryKey: ACCOUNT_KEY,
    queryFn: adminJobSources.telegramAccount,
    refetchInterval: (q) => {
      const status = q.state.data?.status;
      if (status === "qr") return 2500;
      if (status === "connected") return 15_000;
      return 5_000;
    },
  });

  const startQr = useMutation({
    mutationFn: () => adminJobSources.telegramQrStart(),
    onSuccess: (status) => {
      queryClient.setQueryData(ACCOUNT_KEY, status);
    },
    onError: (e) => {
      autoQrStarted.current = false;
      toast.error(errorMessage(e));
    },
  });

  const disconnect = useMutation({
    mutationFn: () => adminJobSources.telegramDisconnect(),
    onSuccess: (status) => {
      autoQrStarted.current = false;
      queryClient.setQueryData(ACCOUNT_KEY, status);
      toast.success("Telegram account disconnected.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const sync = useMutation({
    mutationFn: () => adminJobSources.telegramSyncDialogs(),
    onSuccess: (s) => {
      void account.refetch();
      onSynced?.();
      const enabledBit = s.enabled ? ` · ${s.enabled} enabled` : "";
      toast.success(
        `Saved ${s.dialogs} Telegram chats to Job sources · ${s.created} new · ${s.updated} updated${enabledBit}.`,
      );
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const data = account.data;
  const connected = data?.status === "connected";
  const showQr = Boolean(data?.qr_data_url) && !connected;

  useEffect(() => {
    if (account.isLoading || connected || showQr) return;
    if (startQr.isPending || autoQrStarted.current) return;
    if (data?.status === "error" && data.error) return;
    autoQrStarted.current = true;
    startQr.mutate();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [account.isLoading, connected, showQr, data?.status, data?.error]);

  return (
    <Card title="Connect Telegram account" className={className}>
      <p className="mb-3 text-sm text-slate-600">
        Scan the QR with Telegram on your phone to link this admin account.
        {showJobSourcesLink ? (
          <>
            {" "}
            After connecting, sync imports joined channels on{" "}
            <Link className="font-medium text-brand-700 underline" to="/admin/job-sources">
              Job sources
            </Link>
            .
          </>
        ) : null}
      </p>

      {account.isLoading ? <Spinner /> : null}
      {data?.error ? <Alert kind="error">{data.error}</Alert> : null}

      {!account.isLoading && !connected ? (
        <div className="mt-4 flex flex-col items-center gap-4 text-center">
          <Badge tone={showQr ? "amber" : "slate"}>{showQr ? "Scan QR code" : "Preparing scanner…"}</Badge>

          {showQr ? (
            <>
              <img
                src={data!.qr_data_url}
                alt="Telegram login QR"
                className="h-72 w-72 rounded-xl border border-slate-200 bg-white p-3 shadow-sm"
              />
              <p className="max-w-md text-sm text-slate-600">
                Open Telegram → Settings → Devices → Link desktop device, then scan this code.
              </p>
              <Button
                variant="secondary"
                loading={startQr.isPending}
                onClick={() => {
                  autoQrStarted.current = true;
                  startQr.mutate();
                }}
              >
                Refresh QR
              </Button>
            </>
          ) : (
            <div className="flex flex-col items-center gap-3 py-10">
              <Spinner label="Loading Telegram scanner…" />
              <Button
                loading={startQr.isPending}
                onClick={() => {
                  autoQrStarted.current = true;
                  startQr.mutate();
                }}
              >
                Show scanner
              </Button>
            </div>
          )}
        </div>
      ) : null}

      {connected ? (
        <div className="mt-3 space-y-3 text-sm">
          <p>
            Status: <Badge tone="green">Connected</Badge>
          </p>
          {data?.user ? (
            <p className="text-slate-700">
              Connected as{" "}
              <strong>
                {data.user.first_name || ""} {data.user.username ? `@${data.user.username}` : ""}
              </strong>
              {data.user.phone ? ` · ${data.user.phone}` : ""}
            </p>
          ) : null}
          {data?.last_sync ? (
            <p className="text-xs text-slate-500">
              Last sync: {data.last_sync.dialogs ?? 0} dialogs · {data.last_sync.created ?? 0} created
              {data.last_sync_at ? ` · ${formatDateTime(data.last_sync_at)}` : ""}
            </p>
          ) : null}
          <div className="flex flex-wrap gap-2 pt-1">
            <Button loading={sync.isPending} onClick={() => sync.mutate()}>
              Sync channels &amp; groups
            </Button>
            <Button variant="secondary" loading={disconnect.isPending} onClick={() => disconnect.mutate()}>
              Disconnect
            </Button>
            <Link
              className="inline-flex items-center rounded-lg px-3 py-2 text-sm font-medium text-brand-700 underline"
              to="/admin/job-sources?kind=telegram_channel"
            >
              Open Telegram job sources
            </Link>
          </div>
          <p className="text-xs text-slate-500">
            Sync saves every joined channel and group as an approved, enabled Job source.
          </p>
        </div>
      ) : null}
    </Card>
  );
}
