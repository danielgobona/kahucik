"use client";

import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { useTranslations } from "next-intl";
import { Share2, UserMinus } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card, CardTitle } from "@/components/ui/Card";
import { api, ApiClientError } from "@/lib/api";
import { cn } from "@/lib/cn";
import type { QuizShare } from "@/lib/types";

function shareErrorMessage(
  detail: string,
  t: ReturnType<typeof useTranslations<"share">>,
  fallback: string,
) {
  if (detail === "User not found") return t("userNotFound");
  if (detail === "User already has access") return t("alreadyHasAccess");
  if (detail === "Cannot share a quiz with yourself") return t("cannotShareWithSelf");
  return detail || fallback;
}

function initials(name: string) {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  if (parts.length === 1) return parts[0].slice(0, 1).toUpperCase();
  return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
}

function PersonRow({
  nickname,
  email,
  owner = false,
  action,
}: {
  nickname: string;
  email: string;
  owner?: boolean;
  action?: ReactNode;
}) {
  const t = useTranslations("share");
  return (
    <li className="flex items-center gap-3 px-4 py-3">
      <span
        className={cn(
          "flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-sm font-semibold",
          owner ? "bg-coral-100 text-coral-600" : "bg-slate-100 text-slate-600",
        )}
        aria-hidden
      >
        {initials(nickname)}
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex min-w-0 items-center gap-2">
          <span className="truncate font-medium text-slate-800">{nickname}</span>
          {owner ? (
            <span className="shrink-0 rounded-full bg-coral-50 px-2 py-0.5 text-[11px] font-semibold text-coral-600">
              {t("owner")}
            </span>
          ) : null}
        </div>
        <p className="truncate text-sm text-slate-500">{email}</p>
      </div>
      {action}
    </li>
  );
}

export function ShareQuizPanel({
  quizId,
  variant = "full",
}: {
  quizId: string;
  variant?: "full" | "compact";
}) {
  const t = useTranslations("share");
  const tc = useTranslations("common");
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [removingId, setRemovingId] = useState<string | null>(null);
  const [shares, setShares] = useState<QuizShare[]>([]);
  const [ownerNickname, setOwnerNickname] = useState<string | null>(null);
  const [ownerEmail, setOwnerEmail] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [listError, setListError] = useState<string | null>(null);

  useEffect(() => {
    if (variant !== "full") return;
    let cancelled = false;
    api
      .listQuizShares(quizId)
      .then((data) => {
        if (cancelled) return;
        setShares(data.items);
        setOwnerNickname(data.owner_nickname);
        setOwnerEmail(data.owner_email);
        setListError(null);
        setLoaded(true);
      })
      .catch((err) => {
        if (cancelled) return;
        setListError(err instanceof ApiClientError ? err.detail : tc("error"));
        setLoaded(true);
      });
    return () => {
      cancelled = true;
    };
  }, [variant, quizId, tc]);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const value = email.trim();
    if (!value) return;
    setSubmitting(true);
    setError(null);
    setMessage(null);
    try {
      const share = await api.shareQuiz(quizId, value);
      setShares((prev) =>
        prev.some((item) => item.id === share.id) ? prev : [...prev, share],
      );
      setEmail("");
      setMessage(t("success", { nickname: share.nickname }));
    } catch (err) {
      const detail = err instanceof ApiClientError ? err.detail : "";
      setError(shareErrorMessage(detail, t, tc("error")));
    } finally {
      setSubmitting(false);
    }
  };

  const removeShare = async (share: QuizShare) => {
    setRemovingId(share.id);
    setError(null);
    setMessage(null);
    try {
      await api.unshareQuiz(quizId, share.id);
      setShares((prev) => prev.filter((item) => item.id !== share.id));
      setMessage(t("removed"));
    } catch (err) {
      const detail = err instanceof ApiClientError ? err.detail : "";
      setError(detail || tc("error"));
    } finally {
      setRemovingId(null);
    }
  };

  const form = (
    <form onSubmit={(event) => void submit(event)}>
      <label className="block text-sm font-medium text-slate-700" htmlFor={`share-email-${quizId}`}>
        {t("email")}
      </label>
      <div className="mt-1.5 flex items-center gap-2">
        <input
          id={`share-email-${quizId}`}
          type="email"
          value={email}
          onChange={(e) => {
            setEmail(e.target.value);
            if (error) setError(null);
          }}
          placeholder={t("emailPlaceholder")}
          maxLength={255}
          autoComplete="email"
          required
          className={cn(
            "h-11 min-w-0 flex-1 rounded-xl border bg-white px-3 text-slate-900 shadow-inner outline-none transition placeholder:text-slate-400 focus:border-coral-400 focus:ring-2 focus:ring-coral-200",
            error ? "border-rose-400 focus:border-rose-400 focus:ring-rose-200" : "border-slate-200",
          )}
        />
        <Button type="submit" className="h-11 shrink-0 px-4" loading={submitting}>
          <Share2 className="h-4 w-4" />
          {t("submit")}
        </Button>
      </div>
      {error ? <p className="mt-1.5 text-sm text-rose-600">{error}</p> : null}
      {message ? <p className="mt-1.5 text-sm text-emerald-600">{message}</p> : null}
    </form>
  );

  if (variant === "compact") {
    return form;
  }

  return (
    <Card className="mb-6 max-w-xl p-0">
      <div className="space-y-4 p-5">
        <div>
          <CardTitle>{t("title")}</CardTitle>
          <p className="mt-1 text-sm text-slate-500">{t("hint")}</p>
        </div>
        {form}
      </div>
      <div className="border-t border-slate-100">
        <h3 className="px-5 pt-3 text-xs font-semibold uppercase tracking-wide text-slate-400">
          {t("collaborators")}
        </h3>
        {!loaded ? (
          <p className="px-5 py-4 text-sm text-slate-500">{tc("loading")}</p>
        ) : listError ? (
          <p className="px-5 py-4 text-sm text-rose-600">{listError}</p>
        ) : (
          <ul className="divide-y divide-slate-100 pb-1">
            {ownerNickname && ownerEmail ? (
              <PersonRow nickname={ownerNickname} email={ownerEmail} owner />
            ) : null}
            {shares.map((share) => (
              <PersonRow
                key={share.id}
                nickname={share.nickname}
                email={share.email}
                action={
                  <button
                    type="button"
                    className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-slate-400 transition hover:bg-rose-50 hover:text-rose-600 disabled:opacity-50"
                    aria-label={t("remove")}
                    title={t("remove")}
                    disabled={removingId === share.id}
                    onClick={() => void removeShare(share)}
                  >
                    {removingId === share.id ? (
                      <span className="h-4 w-4 animate-spin rounded-full border-2 border-rose-200 border-t-rose-500" />
                    ) : (
                      <UserMinus className="h-4 w-4" />
                    )}
                  </button>
                }
              />
            ))}
            {shares.length === 0 ? (
              <li className="px-5 py-4 text-sm text-slate-500">{t("empty")}</li>
            ) : null}
          </ul>
        )}
      </div>
    </Card>
  );
}
