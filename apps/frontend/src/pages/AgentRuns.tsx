import { useEffect, useState } from "react";
import { Link, useParams, useNavigate } from "react-router-dom";
import api from "../lib/api";
import type {
  Agent,
  AgentRun,
  RunListResponse,
  AgentCapabilities,
  ExecuteRunResponse,
} from "../types/api";
import { AVAILABLE_MODELS, DEFAULT_MODEL } from "../types/api";
import { formatDistanceToNow, format } from "date-fns";
import {
  CheckCircle,
  XCircle,
  Clock,
  PlayCircle,
  ArrowLeft,
  Star,
  Layers,
  Plus,
  X,
  Loader2,
} from "lucide-react";
import clsx from "clsx";
import { useAuth } from "../contexts/AuthContext";

const statusConfig = {
  queued: { icon: Clock, color: "badge-gray", label: "Queued" },
  running: { icon: PlayCircle, color: "badge-info", label: "Running" },
  succeeded: { icon: CheckCircle, color: "badge-success", label: "Succeeded" },
  failed: { icon: XCircle, color: "badge-error", label: "Failed" },
};

export default function AgentRuns() {
  const { agentId } = useParams<{ agentId: string }>();
  const navigate = useNavigate();
  const { user } = useAuth();
  const [agent, setAgent] = useState<Agent | null>(null);
  const [runs, setRuns] = useState<AgentRun[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(0);
  const limit = 20;

  // New Run Modal state
  const [showNewRunModal, setShowNewRunModal] = useState(false);
  const [capabilities, setCapabilities] = useState<AgentCapabilities | null>(
    null
  );
  const [newRunQuery, setNewRunQuery] = useState("");
  const [selectedModel, setSelectedModel] = useState(DEFAULT_MODEL);
  const [executing, setExecuting] = useState(false);
  const [executeError, setExecuteError] = useState<string | null>(null);

  useEffect(() => {
    fetchAgent();
    fetchRuns();
    fetchCapabilities();
  }, [agentId, page]);

  const fetchAgent = async () => {
    try {
      const response = await api.get<Agent>(`/agents/${agentId}`);
      setAgent(response.data);
    } catch (error) {
      console.error("Failed to fetch agent:", error);
    }
  };

  const fetchRuns = async () => {
    try {
      const response = await api.get<RunListResponse>(
        `/runs/by-agent/${agentId}`,
        {
          params: { limit, offset: page * limit },
        }
      );
      setRuns(response.data.items);
      setTotal(response.data.total);
    } catch (error) {
      console.error("Failed to fetch runs:", error);
    } finally {
      setLoading(false);
    }
  };

  const fetchCapabilities = async () => {
    try {
      const response = await api.get<AgentCapabilities>(
        `/agents/${agentId}/capabilities`
      );
      setCapabilities(response.data);
    } catch (error) {
      console.error("Failed to fetch capabilities:", error);
    }
  };

  const handleExecuteRun = async () => {
    if (!newRunQuery.trim()) return;

    setExecuting(true);
    setExecuteError(null);

    try {
      const response = await api.post<ExecuteRunResponse>(
        `/agents/${agentId}/runs/execute`,
        { query: newRunQuery, model: selectedModel }
      );

      // Close modal and navigate to the run detail page
      setShowNewRunModal(false);
      setNewRunQuery("");
      setSelectedModel(DEFAULT_MODEL);
      navigate(`/runs/${response.data.run_id}`);
    } catch (error: any) {
      setExecuteError(
        error.response?.data?.detail ||
          "Failed to execute run. Make sure OPENROUTER_API_KEY or OPENAI_API_KEY is configured."
      );
    } finally {
      setExecuting(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600"></div>
      </div>
    );
  }

  const StatusIcon = ({ status }: { status: AgentRun["status"] }) => {
    const config = statusConfig[status];
    const Icon = config.icon;
    return (
      <span className={clsx("badge", config.color, "flex items-center gap-1")}>
        <Icon className="h-3 w-3" />
        {config.label}
      </span>
    );
  };

  return (
    <div>
      <div className="mb-6">
        <Link
          to="/agents"
          className="flex items-center gap-1 text-gray-600 hover:text-gray-900 mb-2"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Agents
        </Link>
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">
              {agent?.name} - Runs
            </h1>
            {agent?.description && (
              <p className="text-gray-600 mt-1">{agent.description}</p>
            )}
          </div>
          {user?.role === "admin" && capabilities?.can_execute && (
            <button
              onClick={() => setShowNewRunModal(true)}
              className="btn btn-primary flex items-center gap-2"
            >
              <Plus className="h-4 w-4" />
              New Run
            </button>
          )}
        </div>
      </div>

      {/* New Run Modal */}
      {showNewRunModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg shadow-xl w-full max-w-lg mx-4">
            <div className="flex items-center justify-between p-4 border-b">
              <h2 className="text-lg font-semibold">Start New Research Run</h2>
              <button
                onClick={() => {
                  setShowNewRunModal(false);
                  setNewRunQuery("");
                  setSelectedModel(DEFAULT_MODEL);
                  setExecuteError(null);
                }}
                className="text-gray-400 hover:text-gray-600"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="p-4 space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Research Query
                </label>
                <textarea
                  value={newRunQuery}
                  onChange={(e) => setNewRunQuery(e.target.value)}
                  placeholder="Enter your research question, e.g., 'Compare React and Vue frameworks for enterprise applications'"
                  className="input w-full h-32 resize-none"
                  disabled={executing}
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-2">
                  Model
                </label>
                <select
                  value={selectedModel}
                  onChange={(e) => setSelectedModel(e.target.value)}
                  className="input w-full"
                  disabled={executing}
                >
                  {AVAILABLE_MODELS.map((model) => (
                    <option key={model.id} value={model.id}>
                      {model.name} ({model.provider})
                    </option>
                  ))}
                </select>
                <p className="mt-1 text-xs text-gray-500">
                  Fast, affordable models optimized for research tasks.
                </p>
              </div>
              {executeError && (
                <div className="p-3 bg-red-50 border border-red-200 rounded-md">
                  <p className="text-sm text-red-700">{executeError}</p>
                </div>
              )}
              {capabilities?.requires_openai_key && (
                <p className="text-xs text-gray-500">
                  Note: This agent requires an LLM API key (OPENROUTER_API_KEY
                  or OPENAI_API_KEY) to be configured.
                </p>
              )}
            </div>
            <div className="flex justify-end gap-3 p-4 border-t bg-gray-50 rounded-b-lg">
              <button
                onClick={() => {
                  setShowNewRunModal(false);
                  setNewRunQuery("");
                  setSelectedModel(DEFAULT_MODEL);
                  setExecuteError(null);
                }}
                className="btn btn-secondary"
                disabled={executing}
              >
                Cancel
              </button>
              <button
                onClick={handleExecuteRun}
                disabled={!newRunQuery.trim() || executing}
                className="btn btn-primary flex items-center gap-2"
              >
                {executing ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Starting...
                  </>
                ) : (
                  <>
                    <PlayCircle className="h-4 w-4" />
                    Start Run
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}

      {runs.length === 0 ? (
        <div className="card p-8 text-center">
          <PlayCircle className="h-12 w-12 text-gray-400 mx-auto mb-4" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">
            No runs yet
          </h3>
          <p className="text-gray-500 mb-4">
            {capabilities?.can_execute
              ? "Start a new run to begin research."
              : "Run the demo agent to create runs."}
          </p>
          {user?.role === "admin" && capabilities?.can_execute && (
            <button
              onClick={() => setShowNewRunModal(true)}
              className="btn btn-primary inline-flex items-center gap-2"
            >
              <Plus className="h-4 w-4" />
              New Run
            </button>
          )}
        </div>
      ) : (
        <>
          <div className="card overflow-hidden">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Started
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Status
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Input
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Steps
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Score
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Duration
                  </th>
                </tr>
              </thead>
              <tbody className="bg-white divide-y divide-gray-200">
                {runs.map((run) => (
                  <tr key={run.id} className="hover:bg-gray-50">
                    <td className="px-6 py-4 whitespace-nowrap">
                      <Link
                        to={`/runs/${run.id}`}
                        className="text-primary-600 hover:text-primary-800 font-medium"
                      >
                        {run.started_at
                          ? format(new Date(run.started_at), "MMM d, HH:mm:ss")
                          : "Not started"}
                      </Link>
                      <div className="text-xs text-gray-500">
                        {run.started_at &&
                          formatDistanceToNow(new Date(run.started_at))}{" "}
                        ago
                      </div>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <StatusIcon status={run.status} />
                    </td>
                    <td className="px-6 py-4">
                      <div className="max-w-xs truncate text-sm text-gray-900">
                        {run.input_preview || "-"}
                      </div>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span className="flex items-center gap-1 text-sm text-gray-600">
                        <Layers className="h-4 w-4" />
                        {run.steps_count}
                      </span>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      {run.avg_score ? (
                        <span className="flex items-center gap-1 text-sm">
                          <Star className="h-4 w-4 text-yellow-500 fill-yellow-500" />
                          {run.avg_score.toFixed(1)}
                        </span>
                      ) : (
                        <span className="text-sm text-gray-400">-</span>
                      )}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                      {run.started_at && run.finished_at
                        ? `${((new Date(run.finished_at).getTime() - new Date(run.started_at).getTime()) / 1000).toFixed(1)}s`
                        : "-"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          {total > limit && (
            <div className="flex justify-between items-center mt-4">
              <span className="text-sm text-gray-600">
                Showing {page * limit + 1} -{" "}
                {Math.min((page + 1) * limit, total)} of {total}
              </span>
              <div className="flex gap-2">
                <button
                  onClick={() => setPage(Math.max(0, page - 1))}
                  disabled={page === 0}
                  className="btn btn-secondary text-sm"
                >
                  Previous
                </button>
                <button
                  onClick={() => setPage(page + 1)}
                  disabled={(page + 1) * limit >= total}
                  className="btn btn-secondary text-sm"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
