import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "../lib/api";
import type { AgentRunDetail, RunStep, FeedbackCreate } from "../types/api";
import { format } from "date-fns";
import clsx from "clsx";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  ArrowLeft,
  CheckCircle,
  XCircle,
  Clock,
  PlayCircle,
  Bot,
  Wrench,
  Database,
  Flag,
  Star,
  MessageSquare,
  ChevronDown,
  ChevronUp,
  X,
  AlertCircle,
  SkipForward,
} from "lucide-react";

const statusConfig = {
  queued: { icon: Clock, color: "badge-gray", label: "Queued" },
  running: { icon: PlayCircle, color: "badge-info", label: "Running" },
  succeeded: { icon: CheckCircle, color: "badge-success", label: "Succeeded" },
  failed: { icon: XCircle, color: "badge-error", label: "Failed" },
};

const kindConfig = {
  llm_call: { icon: Bot, color: "bg-purple-100 text-purple-800", label: "LLM" },
  tool_call: {
    icon: Wrench,
    color: "bg-blue-100 text-blue-800",
    label: "Tool",
  },
  state_update: {
    icon: Database,
    color: "bg-green-100 text-green-800",
    label: "State",
  },
  final: { icon: Flag, color: "bg-orange-100 text-orange-800", label: "Final" },
};

const stepStatusConfig = {
  ok: { icon: CheckCircle, color: "text-green-600", label: "OK" },
  error: { icon: AlertCircle, color: "text-red-600", label: "Error" },
  skipped: { icon: SkipForward, color: "text-gray-400", label: "Skipped" },
};

// Helper to format step name for display
const formatStepName = (name: string): { phase: string; action: string } => {
  const parts = name.split(".");
  if (parts.length >= 2) {
    return {
      phase: parts[0].charAt(0).toUpperCase() + parts[0].slice(1),
      action: parts.slice(1).map(p => p.replace(/_/g, " ")).join(" / "),
    };
  }
  return { phase: "", action: name };
};

const FEEDBACK_LABELS = [
  "hallucination",
  "missing_source",
  "incorrect",
  "incomplete",
  "good_answer",
  "well_reasoned",
];

export default function RunDetail() {
  const { runId } = useParams<{ runId: string }>();
  const [run, setRun] = useState<AgentRunDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [expandedStep, setExpandedStep] = useState<string | null>(null);
  const [showFeedbackFor, setShowFeedbackFor] = useState<string | null>(null);
  const [isPolling, setIsPolling] = useState(false);

  useEffect(() => {
    fetchRun();
  }, [runId]);

  // Poll for updates while run is in progress
  useEffect(() => {
    if (!run) return;

    const shouldPoll = run.status === "queued" || run.status === "running";

    if (shouldPoll && !isPolling) {
      setIsPolling(true);
      const pollInterval = setInterval(async () => {
        try {
          const response = await api.get<AgentRunDetail>(`/runs/${runId}`);
          setRun(response.data);

          // Stop polling if run is complete
          if (
            response.data.status !== "queued" &&
            response.data.status !== "running"
          ) {
            clearInterval(pollInterval);
            setIsPolling(false);
          }
        } catch (error) {
          console.error("Polling error:", error);
        }
      }, 2000); // Poll every 2 seconds

      return () => {
        clearInterval(pollInterval);
        setIsPolling(false);
      };
    }
  }, [run?.status, runId, isPolling]);

  const fetchRun = async () => {
    try {
      const response = await api.get<AgentRunDetail>(`/runs/${runId}`);
      setRun(response.data);
    } catch (error) {
      console.error("Failed to fetch run:", error);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600"></div>
      </div>
    );
  }

  if (!run) {
    return (
      <div className="text-center py-12">
        <h2 className="text-xl font-semibold text-gray-900">Run not found</h2>
        <Link
          to="/agents"
          className="text-primary-600 hover:text-primary-800 mt-2 inline-block"
        >
          Back to Agents
        </Link>
      </div>
    );
  }

  const StatusBadge = () => {
    const config = statusConfig[run.status];
    const Icon = config.icon;
    return (
      <span className={clsx("badge", config.color, "flex items-center gap-1")}>
        <Icon className="h-3 w-3" />
        {config.label}
        {isPolling && <span className="ml-1 animate-pulse">•</span>}
      </span>
    );
  };

  const StepCard = ({ step }: { step: RunStep }) => {
    const config = kindConfig[step.kind];
    const Icon = config.icon;
    const isExpanded = expandedStep === step.id;
    const showFeedback = showFeedbackFor === step.id;
    const stepStatus = stepStatusConfig[step.status || "ok"];
    const StatusIcon = stepStatus.icon;
    const formattedName = formatStepName(step.name);

    return (
      <div className="relative pl-8 pb-6">
        {/* Timeline line */}
        <div className="absolute left-3 top-0 bottom-0 w-0.5 bg-gray-200" />

        {/* Timeline dot - show error color if step has error */}
        <div
          className={clsx(
            "absolute left-0 w-6 h-6 rounded-full flex items-center justify-center",
            step.status === "error" ? "bg-red-100 text-red-800" : config.color
          )}
        >
          <Icon className="h-3 w-3" />
        </div>

        <div className={clsx(
          "card p-4 ml-4",
          step.status === "error" && "border-red-200 bg-red-50"
        )}>
          <div className="flex items-start justify-between">
            <div className="flex-1">
              <div className="flex items-center gap-2 flex-wrap">
                <span className={clsx("badge", config.color)}>
                  {config.label}
                </span>
                {/* Display formatted step name */}
                {formattedName.phase && (
                  <span className="text-xs text-gray-500 font-medium">
                    {formattedName.phase} /
                  </span>
                )}
                <span className="font-medium text-gray-900">
                  {formattedName.action || step.name}
                </span>
                <span className="text-xs text-gray-500">#{step.index + 1}</span>
                {/* Status badge */}
                {step.status && step.status !== "ok" && (
                  <span className={clsx("flex items-center gap-1 text-xs", stepStatus.color)}>
                    <StatusIcon className="h-3 w-3" />
                    {stepStatus.label}
                  </span>
                )}
                {/* Duration badge */}
                {step.duration_ms != null && step.duration_ms > 0 && (
                  <span className="text-xs bg-gray-100 px-1.5 py-0.5 rounded text-gray-600">
                    {step.duration_ms < 1000
                      ? `${step.duration_ms}ms`
                      : `${(step.duration_ms / 1000).toFixed(1)}s`}
                  </span>
                )}
              </div>

              {/* Error message */}
              {step.error && (
                <div className="mt-2 p-2 bg-red-100 border border-red-200 rounded text-sm">
                  <span className="font-medium text-red-800">
                    {step.error.type}:
                  </span>{" "}
                  <span className="text-red-700">{step.error.message}</span>
                </div>
              )}

              {step.input_preview && (
                <div className="mt-2">
                  <span className="text-xs font-medium text-gray-500">
                    Input:
                  </span>
                  <p className="text-sm text-gray-700 truncate max-w-xl">
                    {step.input_preview}
                  </p>
                </div>
              )}

              {step.output_preview && (
                <div className="mt-2">
                  <span className="text-xs font-medium text-gray-500">
                    Output:
                  </span>
                  <div className="text-sm text-gray-700 prose prose-sm max-w-xl line-clamp-3">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>
                      {step.output_preview}
                    </ReactMarkdown>
                  </div>
                </div>
              )}

              {step.meta && (
                <div className="mt-2 flex gap-2">
                  {"model" in step.meta && step.meta.model != null && (
                    <span className="text-xs bg-gray-100 px-2 py-0.5 rounded">
                      {`${step.meta.model}`}
                    </span>
                  )}
                  {"tokens" in step.meta && step.meta.tokens != null && (
                    <span className="text-xs bg-gray-100 px-2 py-0.5 rounded">
                      {`${step.meta.tokens} tokens`}
                    </span>
                  )}
                </div>
              )}
            </div>

            <div className="flex items-center gap-2">
              {step.avg_score && (
                <span className="flex items-center gap-1 text-sm">
                  <Star className="h-4 w-4 text-yellow-500 fill-yellow-500" />
                  {step.avg_score.toFixed(1)}
                </span>
              )}
              <button
                onClick={() =>
                  setShowFeedbackFor(showFeedback ? null : step.id)
                }
                className="p-1 text-gray-400 hover:text-primary-600"
                title="Add feedback"
              >
                <MessageSquare className="h-4 w-4" />
              </button>
              <button
                onClick={() => setExpandedStep(isExpanded ? null : step.id)}
                className="p-1 text-gray-400 hover:text-gray-600"
              >
                {isExpanded ? (
                  <ChevronUp className="h-4 w-4" />
                ) : (
                  <ChevronDown className="h-4 w-4" />
                )}
              </button>
            </div>
          </div>

          {/* Expanded details */}
          {isExpanded && (
            <div className="mt-4 pt-4 border-t border-gray-200 space-y-4">
              {/* Full error details if present */}
              {step.error?.details && (
                <div>
                  <span className="text-xs font-medium text-red-600">
                    Error Details:
                  </span>
                  <pre className="mt-1 p-2 bg-red-50 border border-red-200 rounded text-xs overflow-auto max-h-64 text-red-800">
                    {JSON.stringify(step.error.details, null, 2)}
                  </pre>
                </div>
              )}
              {step.state_snapshot && (
                <div>
                  <span className="text-xs font-medium text-gray-500">
                    State Snapshot:
                  </span>
                  <pre className="mt-1 p-2 bg-gray-50 rounded text-xs overflow-auto max-h-64">
                    {JSON.stringify(step.state_snapshot, null, 2)}
                  </pre>
                </div>
              )}
              {step.artifacts && (
                <div>
                  <span className="text-xs font-medium text-gray-500">
                    Artifacts:
                  </span>
                  <pre className="mt-1 p-2 bg-gray-50 rounded text-xs overflow-auto max-h-64">
                    {JSON.stringify(step.artifacts, null, 2)}
                  </pre>
                </div>
              )}
              {step.raw && (
                <div>
                  <span className="text-xs font-medium text-gray-500">
                    Raw Data:
                  </span>
                  <pre className="mt-1 p-2 bg-gray-50 rounded text-xs overflow-auto max-h-64">
                    {JSON.stringify(step.raw, null, 2)}
                  </pre>
                </div>
              )}
            </div>
          )}

          {/* Inline feedback form */}
          {showFeedback && (
            <FeedbackForm
              stepId={step.id}
              onClose={() => setShowFeedbackFor(null)}
              onSubmit={() => {
                setShowFeedbackFor(null);
                fetchRun();
              }}
            />
          )}
        </div>
      </div>
    );
  };

  return (
    <div>
      <div className="mb-6">
        <Link
          to={`/agents/${run.agent_id}/runs`}
          className="flex items-center gap-1 text-gray-600 hover:text-gray-900 mb-2"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Runs
        </Link>
      </div>

      {/* Run header */}
      <div className="card p-6 mb-6">
        <div className="flex justify-between items-start">
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-xl font-bold text-gray-900">Run Details</h1>
              <StatusBadge />
            </div>
            <p className="text-sm text-gray-500 mt-1">ID: {run.id}</p>
          </div>
          <div className="text-right text-sm text-gray-500">
            {run.started_at && (
              <p>Started: {format(new Date(run.started_at), "PPpp")}</p>
            )}
            {run.finished_at && (
              <p>Finished: {format(new Date(run.finished_at), "PPpp")}</p>
            )}
            {run.started_at && run.finished_at && (
              <p className="font-medium text-gray-900">
                Duration:{" "}
                {(
                  (new Date(run.finished_at).getTime() -
                    new Date(run.started_at).getTime()) /
                  1000
                ).toFixed(2)}
                s
              </p>
            )}
          </div>
        </div>

        {/* Running indicator */}
        {(run.status === "queued" || run.status === "running") && (
          <div className="mt-4 p-4 bg-blue-50 border border-blue-200 rounded-lg flex items-center gap-3">
            <div className="animate-spin rounded-full h-5 w-5 border-2 border-blue-600 border-t-transparent" />
            <div>
              <p className="text-sm font-medium text-blue-800">
                {run.status === "queued"
                  ? "Run is queued..."
                  : "Research in progress..."}
              </p>
              <p className="text-xs text-blue-600 mt-0.5">
                This page will automatically update when the run completes.
              </p>
            </div>
          </div>
        )}

        <div className="grid md:grid-cols-2 gap-4 mt-4">
          <div>
            <span className="text-xs font-medium text-gray-500">Input:</span>
            <p className="text-sm text-gray-900 mt-1">
              {run.input_preview || "-"}
            </p>
          </div>
          <div>
            <span className="text-xs font-medium text-gray-500">Output:</span>
            <div className="text-sm text-gray-900 mt-1 prose prose-sm max-w-none">
              {run.output_preview ? (
                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                  {run.output_preview}
                </ReactMarkdown>
              ) : (
                "-"
              )}
            </div>
          </div>
        </div>

        {run.error && (
          <div className="mt-4 p-3 bg-red-50 border border-red-200 rounded-lg">
            <span className="text-xs font-medium text-red-700">Error:</span>
            <p className="text-sm text-red-800 mt-1">{run.error}</p>
          </div>
        )}

        {run.augmented?.summaries.run_summary && (
          <div className="mt-4 p-3 bg-blue-50 border border-blue-200 rounded-lg">
            <span className="text-xs font-medium text-blue-700">Summary:</span>
            <p className="text-sm text-blue-800 mt-1">
              {run.augmented.summaries.run_summary}
            </p>
          </div>
        )}

        {/* Run-level feedback */}
        <div className="mt-4 pt-4 border-t border-gray-200">
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium text-gray-700">
              Run Feedback
            </span>
            <button
              onClick={() => setShowFeedbackFor("run")}
              className="btn btn-secondary text-sm flex items-center gap-1"
            >
              <MessageSquare className="h-4 w-4" />
              Add Feedback
            </button>
          </div>
          {run.feedbacks.length > 0 && (
            <div className="mt-2 space-y-2">
              {run.feedbacks.map((f) => (
                <div
                  key={f.id}
                  className="flex items-start gap-2 p-2 bg-gray-50 rounded"
                >
                  <Star className="h-4 w-4 text-yellow-500 fill-yellow-500 mt-0.5" />
                  <div>
                    <span className="font-medium">{f.score}/5</span>
                    {f.comment && (
                      <p className="text-sm text-gray-600">{f.comment}</p>
                    )}
                    {f.labels && f.labels.length > 0 && (
                      <div className="flex gap-1 mt-1">
                        {f.labels.map((l) => (
                          <span
                            key={l}
                            className="text-xs bg-gray-200 px-1.5 py-0.5 rounded"
                          >
                            {l}
                          </span>
                        ))}
                      </div>
                    )}
                    <span className="text-xs text-gray-400">
                      {f.reviewer_email}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
          {showFeedbackFor === "run" && (
            <FeedbackForm
              runId={run.id}
              onClose={() => setShowFeedbackFor(null)}
              onSubmit={() => {
                setShowFeedbackFor(null);
                fetchRun();
              }}
            />
          )}
        </div>
      </div>

      {/* Ontology groups */}
      {run.augmented?.ontology.groups &&
        run.augmented.ontology.groups.length > 0 && (
          <div className="card p-4 mb-6">
            <h3 className="text-sm font-medium text-gray-700 mb-2">Ontology</h3>
            <div className="flex gap-2 flex-wrap">
              {run.augmented.ontology.groups.map((g) => (
                <span
                  key={g.id}
                  className="badge badge-info"
                  title={g.description}
                >
                  {g.label} ({g.step_ids.length})
                </span>
              ))}
            </div>
          </div>
        )}

      {/* Steps timeline */}
      <div className="mb-6">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">
          Steps Timeline ({run.steps.length})
        </h2>
        <div className="relative">
          {run.steps.map((step) => (
            <StepCard key={step.id} step={step} />
          ))}
        </div>
      </div>
    </div>
  );
}

// Feedback Form Component
function FeedbackForm({
  runId,
  stepId,
  onClose,
  onSubmit,
}: {
  runId?: string;
  stepId?: string;
  onClose: () => void;
  onSubmit: () => void;
}) {
  const [score, setScore] = useState(3);
  const [labels, setLabels] = useState<string[]>([]);
  const [comment, setComment] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const toggleLabel = (label: string) => {
    setLabels((prev) =>
      prev.includes(label) ? prev.filter((l) => l !== label) : [...prev, label]
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const data: FeedbackCreate = {
        score,
        labels: labels.length > 0 ? labels : undefined,
        comment: comment || undefined,
      };
      if (stepId) {
        await api.post(`/feedback/steps/${stepId}`, data);
      } else if (runId) {
        await api.post(`/feedback/runs/${runId}`, data);
      }
      onSubmit();
    } catch (error) {
      console.error("Failed to submit feedback:", error);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mt-4 pt-4 border-t border-gray-200">
      <div className="flex justify-between items-center mb-3">
        <span className="text-sm font-medium text-gray-700">Add Feedback</span>
        <button onClick={onClose} className="text-gray-400 hover:text-gray-600">
          <X className="h-4 w-4" />
        </button>
      </div>
      <form onSubmit={handleSubmit} className="space-y-3">
        <div>
          <label className="text-xs text-gray-500">Score</label>
          <div className="flex gap-1 mt-1">
            {[1, 2, 3, 4, 5].map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => setScore(s)}
                className={clsx(
                  "p-1 rounded",
                  score >= s ? "text-yellow-500" : "text-gray-300"
                )}
              >
                <Star
                  className={clsx("h-6 w-6", score >= s && "fill-yellow-500")}
                />
              </button>
            ))}
          </div>
        </div>
        <div>
          <label className="text-xs text-gray-500">Labels</label>
          <div className="flex flex-wrap gap-1 mt-1">
            {FEEDBACK_LABELS.map((label) => (
              <button
                key={label}
                type="button"
                onClick={() => toggleLabel(label)}
                className={clsx(
                  "text-xs px-2 py-1 rounded border",
                  labels.includes(label)
                    ? "bg-primary-100 border-primary-300 text-primary-700"
                    : "bg-white border-gray-300 text-gray-600 hover:bg-gray-50"
                )}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
        <div>
          <label className="text-xs text-gray-500">Comment</label>
          <textarea
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            className="input mt-1 text-sm"
            rows={2}
            placeholder="Optional comment..."
          />
        </div>
        <div className="flex gap-2">
          <button
            type="submit"
            className="btn btn-primary text-sm"
            disabled={submitting}
          >
            {submitting ? "Submitting..." : "Submit"}
          </button>
          <button
            type="button"
            onClick={onClose}
            className="btn btn-secondary text-sm"
          >
            Cancel
          </button>
        </div>
      </form>
    </div>
  );
}
