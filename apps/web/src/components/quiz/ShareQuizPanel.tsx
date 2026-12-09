"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useTranslations } from "next-intl";
import { Share2, UserMinus } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Card, CardTitle } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { api, ApiClientError } from "@/lib/api";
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

export function ShareQuizPanel({
  quizId,
  variant = "full",
}: {
  quizId: string;
  variant?: "full" | "compact";
}) {
  const t = useTranslations("share");
  const tc = useTranslations("common");
  const [nickname, setNickname] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [removingId, setRemovingId] = useState<string | null>(null);
  const [shares, setShares] = useState<QuizShare[]>([]);
  const [ownerNickname, setOwnerNickname] = useState<string | null>(null);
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
    const value = nickname.trim();
    if (!value) return;
    setSubmitting(true);
    setError(null);
    setMessage(null);
    try {
      const share = await api.shareQuiz(quizId, value);
      setShares((prev) =>
        prev.some((item) => item.id === share.id) ? prev : [...prev, share],
      );
      setNickname("");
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
    <form className="flex flex-col gap-2" onSubmit={(event) => void submit(event)}>
      <div className="flex flex-wrap items-end gap-2">
        <div className="min-w-[12rem] flex-1">
          <Input
            label={t("nickname")}
            value={nickname}
            onChange={(e) => {
              setNickname(e.target.value);
              if (error) setError(null);
            }}
            placeholder={t("nicknamePlaceholder")}
            maxLength={40}
            autoComplete="off"
            required
            error={error ?? undefined}
          />
        </div>
        <Button type="submit" size="sm" loading={submitting}>
          <Share2 className="h-4 w-4" />
          {t("submit")}
        </Button>
      </div>
      {message ? <p className="text-sm text-emerald-600">{message}</p> : null}
    </form>
  );

  if (variant === "compact") {
    return form;
  }

  return (
    <Card className="mb-6 space-y-4">
      <CardTitle>{t("title")}</CardTitle>
      {form}
      <div>
        <h3 className="mb-2 text-sm font-medium text-slate-700">{t("collaborators")}</h3>
        {!loaded ? (
          <p className="text-sm text-slate-500">{tc("loading")}</p>
        ) : listError ? (
          <p className="text-sm text-rose-600">{listError}</p>
        ) : (
          <ul className="space-y-2">
            {ownerNickname ? (
              <li className="flex items-center justify-between rounded-xl bg-slate-50 px-3 py-2 text-sm">
                <span className="font-medium text-slate-800">{ownerNickname}</span>
                <span className="text-xs uppercase tracking-wide text-slate-500">
                  {t("owner")}
                </span>
              </li>
            ) : null}
            {shares.map((share) => (
              <li
                key={share.id}
                className="flex items-center justify-between rounded-xl border border-slate-200 px-3 py-2 text-sm"
              >
                <span className="font-medium text-slate-800">{share.nickname}</span>
                <Button
                  variant="ghost"
                  size="sm"
                  type="button"
                  loading={removingId === share.id}
                  onClick={() => void removeShare(share)}
                >
                  <UserMinus className="h-4 w-4" />
                  {t("remove")}
                </Button>
              </li>
            ))}
            {shares.length === 0 ? (
              <li className="text-sm text-slate-500">{t("empty")}</li>
            ) : null}
          </ul>
        )}
      </div>
    </Card>
  );
}
