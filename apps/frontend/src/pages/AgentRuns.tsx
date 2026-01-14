import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import api from '../lib/api'
import type { Agent, AgentRun, RunListResponse } from '../types/api'
import { formatDistanceToNow, format } from 'date-fns'
import { 
  CheckCircle, 
  XCircle, 
  Clock, 
  PlayCircle, 
  ArrowLeft,
  Star,
  Layers
} from 'lucide-react'
import clsx from 'clsx'

const statusConfig = {
  queued: { icon: Clock, color: 'badge-gray', label: 'Queued' },
  running: { icon: PlayCircle, color: 'badge-info', label: 'Running' },
  succeeded: { icon: CheckCircle, color: 'badge-success', label: 'Succeeded' },
  failed: { icon: XCircle, color: 'badge-error', label: 'Failed' },
}

export default function AgentRuns() {
  const { agentId } = useParams<{ agentId: string }>()
  const [agent, setAgent] = useState<Agent | null>(null)
  const [runs, setRuns] = useState<AgentRun[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [page, setPage] = useState(0)
  const limit = 20

  useEffect(() => {
    fetchAgent()
    fetchRuns()
  }, [agentId, page])

  const fetchAgent = async () => {
    try {
      const response = await api.get<Agent>(`/agents/${agentId}`)
      setAgent(response.data)
    } catch (error) {
      console.error('Failed to fetch agent:', error)
    }
  }

  const fetchRuns = async () => {
    try {
      const response = await api.get<RunListResponse>(`/runs/by-agent/${agentId}`, {
        params: { limit, offset: page * limit },
      })
      setRuns(response.data.items)
      setTotal(response.data.total)
    } catch (error) {
      console.error('Failed to fetch runs:', error)
    } finally {
      setLoading(false)
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600"></div>
      </div>
    )
  }

  const StatusIcon = ({ status }: { status: AgentRun['status'] }) => {
    const config = statusConfig[status]
    const Icon = config.icon
    return (
      <span className={clsx('badge', config.color, 'flex items-center gap-1')}>
        <Icon className="h-3 w-3" />
        {config.label}
      </span>
    )
  }

  return (
    <div>
      <div className="mb-6">
        <Link to="/agents" className="flex items-center gap-1 text-gray-600 hover:text-gray-900 mb-2">
          <ArrowLeft className="h-4 w-4" />
          Back to Agents
        </Link>
        <h1 className="text-2xl font-bold text-gray-900">
          {agent?.name} - Runs
        </h1>
        {agent?.description && (
          <p className="text-gray-600 mt-1">{agent.description}</p>
        )}
      </div>

      {runs.length === 0 ? (
        <div className="card p-8 text-center">
          <PlayCircle className="h-12 w-12 text-gray-400 mx-auto mb-4" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">No runs yet</h3>
          <p className="text-gray-500">Run the demo agent to create runs.</p>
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
                          ? format(new Date(run.started_at), 'MMM d, HH:mm:ss')
                          : 'Not started'}
                      </Link>
                      <div className="text-xs text-gray-500">
                        {run.started_at && formatDistanceToNow(new Date(run.started_at))} ago
                      </div>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <StatusIcon status={run.status} />
                    </td>
                    <td className="px-6 py-4">
                      <div className="max-w-xs truncate text-sm text-gray-900">
                        {run.input_preview || '-'}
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
                        : '-'}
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
                Showing {page * limit + 1} - {Math.min((page + 1) * limit, total)} of {total}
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
  )
}
