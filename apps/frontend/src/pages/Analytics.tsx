import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import api from '../lib/api'
import type { AgentAnalytics } from '../types/api'
import { ArrowLeft, TrendingUp, TrendingDown, Activity, Star, Tag, Layers } from 'lucide-react'
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, PieChart, Pie, Cell } from 'recharts'

const COLORS = ['#0ea5e9', '#22c55e', '#eab308', '#f97316', '#ef4444']

export default function Analytics() {
  const { agentId } = useParams<{ agentId: string }>()
  const [analytics, setAnalytics] = useState<AgentAnalytics | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetchAnalytics()
  }, [agentId])

  const fetchAnalytics = async () => {
    try {
      const response = await api.get<AgentAnalytics>(`/agents/${agentId}/analytics`)
      setAnalytics(response.data)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load analytics')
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

  if (error) {
    return (
      <div className="text-center py-12">
        <h2 className="text-xl font-semibold text-red-600">{error}</h2>
        <Link to="/agents" className="text-primary-600 hover:text-primary-800 mt-2 inline-block">
          Back to Agents
        </Link>
      </div>
    )
  }

  if (!analytics) {
    return null
  }

  // Prepare chart data
  const scoreData = Object.entries(analytics.score_distribution).map(([score, count]) => ({
    score: `${score} ★`,
    count,
  }))

  const labelsData = analytics.top_labels.slice(0, 5).map(([label, count]) => ({
    name: label,
    value: count,
  }))

  return (
    <div>
      <div className="mb-6">
        <Link to="/agents" className="flex items-center gap-1 text-gray-600 hover:text-gray-900 mb-2">
          <ArrowLeft className="h-4 w-4" />
          Back to Agents
        </Link>
        <h1 className="text-2xl font-bold text-gray-900">
          {analytics.agent_name} - Analytics
        </h1>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
        <div className="card p-4">
          <div className="flex items-center gap-2 text-gray-500 text-sm">
            <Activity className="h-4 w-4" />
            Total Runs
          </div>
          <p className="text-2xl font-bold text-gray-900 mt-1">{analytics.runs_count}</p>
        </div>

        <div className="card p-4">
          <div className="flex items-center gap-2 text-gray-500 text-sm">
            <TrendingUp className="h-4 w-4 text-green-500" />
            Success Rate
          </div>
          <p className="text-2xl font-bold text-green-600 mt-1">
            {(analytics.success_rate * 100).toFixed(1)}%
          </p>
        </div>

        <div className="card p-4">
          <div className="flex items-center gap-2 text-gray-500 text-sm">
            <TrendingDown className="h-4 w-4 text-red-500" />
            Failure Rate
          </div>
          <p className="text-2xl font-bold text-red-600 mt-1">
            {(analytics.failure_rate * 100).toFixed(1)}%
          </p>
        </div>

        <div className="card p-4">
          <div className="flex items-center gap-2 text-gray-500 text-sm">
            <Layers className="h-4 w-4" />
            Avg Steps/Run
          </div>
          <p className="text-2xl font-bold text-gray-900 mt-1">
            {analytics.average_steps_per_run.toFixed(1)}
          </p>
        </div>
      </div>

      {/* Score Cards */}
      <div className="grid md:grid-cols-2 gap-4 mb-8">
        <div className="card p-4">
          <div className="flex items-center gap-2 text-gray-500 text-sm mb-1">
            <Star className="h-4 w-4 text-yellow-500" />
            Avg Run Score
          </div>
          <p className="text-3xl font-bold text-gray-900">
            {analytics.avg_run_score ? analytics.avg_run_score.toFixed(2) : 'N/A'}
            <span className="text-lg text-gray-500">/5</span>
          </p>
        </div>

        <div className="card p-4">
          <div className="flex items-center gap-2 text-gray-500 text-sm mb-1">
            <Star className="h-4 w-4 text-yellow-500" />
            Avg Step Score
          </div>
          <p className="text-3xl font-bold text-gray-900">
            {analytics.avg_step_score ? analytics.avg_step_score.toFixed(2) : 'N/A'}
            <span className="text-lg text-gray-500">/5</span>
          </p>
        </div>
      </div>

      {/* Charts */}
      <div className="grid md:grid-cols-2 gap-6 mb-8">
        {/* Score Distribution */}
        <div className="card p-4">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Score Distribution</h3>
          <ResponsiveContainer width="100%" height={250}>
            <BarChart data={scoreData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="score" />
              <YAxis />
              <Tooltip />
              <Bar dataKey="count" fill="#0ea5e9" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Top Labels */}
        <div className="card p-4">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Top Feedback Labels</h3>
          {labelsData.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <PieChart>
                <Pie
                  data={labelsData}
                  cx="50%"
                  cy="50%"
                  labelLine={false}
                  label={({ name, percent }) => `${name} (${(percent * 100).toFixed(0)}%)`}
                  outerRadius={80}
                  fill="#8884d8"
                  dataKey="value"
                >
                  {labelsData.map((_, index) => (
                    <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <div className="flex items-center justify-center h-64 text-gray-500">
              No feedback labels yet
            </div>
          )}
        </div>
      </div>

      {/* Failure Analysis */}
      {analytics.common_failure_step_kinds.length > 0 && (
        <div className="card p-4 mb-8">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">
            Common Step Kinds in Failed Runs
          </h3>
          <div className="space-y-2">
            {analytics.common_failure_step_kinds.map(([kind, count]) => (
              <div key={kind} className="flex items-center gap-2">
                <div className="flex-1">
                  <div className="flex justify-between text-sm">
                    <span className="capitalize">{kind.replace('_', ' ')}</span>
                    <span className="text-gray-500">{count}</span>
                  </div>
                  <div className="mt-1 h-2 bg-gray-200 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-red-500 rounded-full"
                      style={{
                        width: `${(count / analytics.common_failure_step_kinds[0][1]) * 100}%`,
                      }}
                    />
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Top Labels Table */}
      {analytics.top_labels.length > 0 && (
        <div className="card p-4">
          <h3 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
            <Tag className="h-5 w-5" />
            All Feedback Labels
          </h3>
          <div className="overflow-hidden">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 uppercase">
                    Label
                  </th>
                  <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 uppercase">
                    Count
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {analytics.top_labels.map(([label, count]) => (
                  <tr key={label}>
                    <td className="px-4 py-2 text-sm text-gray-900">{label}</td>
                    <td className="px-4 py-2 text-sm text-gray-600">{count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
