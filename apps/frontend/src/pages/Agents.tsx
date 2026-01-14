import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import api from '../lib/api'
import type { Agent } from '../types/api'
import { useAuth } from '../contexts/AuthContext'
import { Bot, Plus, BarChart3, Play, Trash2 } from 'lucide-react'
import { formatDistanceToNow } from 'date-fns'

export default function Agents() {
  const [agents, setAgents] = useState<Agent[]>([])
  const [loading, setLoading] = useState(true)
  const [showCreate, setShowCreate] = useState(false)
  const [newName, setNewName] = useState('')
  const [newDescription, setNewDescription] = useState('')
  const { user } = useAuth()

  useEffect(() => {
    fetchAgents()
  }, [])

  const fetchAgents = async () => {
    try {
      const response = await api.get<Agent[]>('/agents')
      setAgents(response.data)
    } catch (error) {
      console.error('Failed to fetch agents:', error)
    } finally {
      setLoading(false)
    }
  }

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await api.post('/agents', { name: newName, description: newDescription })
      setNewName('')
      setNewDescription('')
      setShowCreate(false)
      fetchAgents()
    } catch (error) {
      console.error('Failed to create agent:', error)
    }
  }

  const handleDelete = async (id: number) => {
    if (!confirm('Are you sure you want to delete this agent?')) return
    try {
      await api.delete(`/agents/${id}`)
      fetchAgents()
    } catch (error) {
      console.error('Failed to delete agent:', error)
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600"></div>
      </div>
    )
  }

  return (
    <div>
      <div className="flex justify-between items-center mb-6">
        <h1 className="text-2xl font-bold text-gray-900">Agents</h1>
        {user?.role === 'admin' && (
          <button onClick={() => setShowCreate(true)} className="btn btn-primary flex items-center gap-2">
            <Plus className="h-4 w-4" />
            New Agent
          </button>
        )}
      </div>

      {showCreate && (
        <div className="card p-4 mb-6">
          <h3 className="text-lg font-medium mb-4">Create New Agent</h3>
          <form onSubmit={handleCreate} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700">Name</label>
              <input
                type="text"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                className="input mt-1"
                required
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700">Description</label>
              <textarea
                value={newDescription}
                onChange={(e) => setNewDescription(e.target.value)}
                className="input mt-1"
                rows={2}
              />
            </div>
            <div className="flex gap-2">
              <button type="submit" className="btn btn-primary">Create</button>
              <button type="button" onClick={() => setShowCreate(false)} className="btn btn-secondary">
                Cancel
              </button>
            </div>
          </form>
        </div>
      )}

      {agents.length === 0 ? (
        <div className="card p-8 text-center">
          <Bot className="h-12 w-12 text-gray-400 mx-auto mb-4" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">No agents yet</h3>
          <p className="text-gray-500">Create an agent or run the demo to get started.</p>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {agents.map((agent) => (
            <div key={agent.id} className="card p-4 hover:shadow-md transition-shadow">
              <div className="flex items-start justify-between">
                <div className="flex items-center gap-3">
                  <div className="p-2 bg-primary-100 rounded-lg">
                    <Bot className="h-6 w-6 text-primary-600" />
                  </div>
                  <div>
                    <h3 className="font-medium text-gray-900">{agent.name}</h3>
                    <p className="text-sm text-gray-500">
                      Created {formatDistanceToNow(new Date(agent.created_at))} ago
                    </p>
                  </div>
                </div>
                {user?.role === 'admin' && (
                  <button
                    onClick={() => handleDelete(agent.id)}
                    className="text-gray-400 hover:text-red-500"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                )}
              </div>
              {agent.description && (
                <p className="mt-3 text-sm text-gray-600 line-clamp-2">{agent.description}</p>
              )}
              <div className="mt-4 flex gap-2">
                <Link
                  to={`/agents/${agent.id}/runs`}
                  className="btn btn-secondary flex-1 flex items-center justify-center gap-1 text-sm"
                >
                  <Play className="h-4 w-4" />
                  Runs
                </Link>
                {user?.role === 'admin' && (
                  <Link
                    to={`/agents/${agent.id}/analytics`}
                    className="btn btn-secondary flex-1 flex items-center justify-center gap-1 text-sm"
                  >
                    <BarChart3 className="h-4 w-4" />
                    Analytics
                  </Link>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
