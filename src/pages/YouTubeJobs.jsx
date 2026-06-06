import React, { useState, useEffect } from 'react'
import { toast } from 'react-hot-toast'
import { Youtube, Plus, Trash2, ToggleLeft, ToggleRight, ExternalLink, RefreshCw, Play, CheckCircle, XCircle, Clock } from 'lucide-react'
import api from '../utils/api'

const PRESET_CHANNELS = [
  { name: "HireMePlz", channel_id: "UCnKJeK_r90jn7XnqL9JRfow", channel_url: "https://www.youtube.com/@HireMePlz" },
  { name: "CareerGrowth360", channel_id: "UC_replace_real_id", channel_url: "https://www.youtube.com/@CareerGrowth360" },
  { name: "Freshers Jobs India", channel_id: "UC_replace_real_id_2", channel_url: "https://www.youtube.com/@FreshersJobsIndia" },
  { name: "Tech Jobs Daily", channel_id: "UC_replace_real_id_3", channel_url: "https://www.youtube.com/@TechJobsDaily" },
]

const STATUS_STYLE = {
  alive:         { bg: "bg-green-500/10 border-green-500/30", text: "text-green-400", icon: CheckCircle, label: "Alive ✅" },
  expired:       { bg: "bg-red-500/10 border-red-500/30",   text: "text-red-400",   icon: XCircle,     label: "Expired ❌" },
  login_required:{ bg: "bg-yellow-500/10 border-yellow-500/30", text: "text-yellow-400", icon: Clock, label: "Login Needed ⚠️" },
  pending:       { bg: "bg-orange-500/10 border-orange-500/30", text: "text-orange-400", icon: Clock, label: "Pending ⏳" },
  applied:       { bg: "bg-neon/10 border-neon/30", text: "text-neon", icon: CheckCircle, label: "Applied ✅" },
}

export default function YouTubeJobs() {
  const [channels, setChannels] = useState([])
  const [ytJobs, setYtJobs] = useState([])
  const [loading, setLoading] = useState(false)
  const [scanning, setScanning] = useState(false)
  const [showAdd, setShowAdd] = useState(false)
  const [newCh, setNewCh] = useState({ name: "", channel_id: "", channel_url: "" })
  const [activeTab, setActiveTab] = useState("channels")
  const [stats, setStats] = useState(null)

  useEffect(() => {
    loadChannels()
    loadYtJobs()
  }, [])

  async function loadChannels() {
    try {
      const r = await api.get('/yt-channels')
      setChannels(r.data.channels || [])
    } catch { setChannels(PRESET_CHANNELS.map(c => ({...c, enabled: true}))) }
  }

  async function loadYtJobs() {
    try {
      const r = await api.get('/jobs', { params: { source: 'youtube', limit: 30 } })
      setYtJobs(r.data.jobs?.filter(j => j.source === 'youtube') || [])
    } catch {}
  }

  async function addChannel() {
    if (!newCh.name || !newCh.channel_id) {
      toast.error("Name and Channel ID required!")
      return
    }
    try {
      await api.post('/yt-channels', { ...newCh, enabled: true })
      toast.success(`✅ ${newCh.name} added!`)
      setNewCh({ name: "", channel_id: "", channel_url: "" })
      setShowAdd(false)
      loadChannels()
    } catch { toast.error("Failed to add channel") }
  }

  async function toggleChannel(ch) {
    try {
      await api.patch(`/yt-channels/${ch.channel_id}`, { enabled: !ch.enabled })
      loadChannels()
    } catch { toast.error("Failed") }
  }

  async function deleteChannel(channelId) {
    if (!confirm("Delete this channel?")) return
    try {
      await api.delete(`/yt-channels/${channelId}`)
      toast.success("Channel removed")
      loadChannels()
    } catch { toast.error("Failed") }
  }

  async function addPreset(preset) {
    try {
      await api.post('/yt-channels', { ...preset, enabled: true })
      toast.success(`✅ ${preset.name} added!`)
      loadChannels()
    } catch { toast.error("Already added or failed") }
  }

  async function runYtScan() {
    setScanning(true)
    try {
      const r = await api.post('/agent/run-youtube')
      setStats(r.data.stats)
      toast.success(`🎬 Scan done! ${r.data.stats?.applied || 0} jobs applied`)
      loadYtJobs()
    } catch (e) {
      toast.error("Scan failed — check logs")
    }
    setScanning(false)
  }

  // How to get Channel ID helper
  function getChannelIdHelp() {
    toast((t) => (
      <div className="text-sm space-y-2">
        <p className="font-bold">How to get Channel ID:</p>
        <p>1. YouTube channel page open பண்ணுங்க</p>
        <p>2. URL-ல <code>@username</code> இருக்கும்</p>
        <p>3. Page source → "channelId" search பண்ணுங்க</p>
        <p>4. UCxxxxxx format-ல இருக்கும்</p>
        <button onClick={() => toast.dismiss(t.id)} className="text-neon underline">OK</button>
      </div>
    ), { duration: 10000 })
  }

  return (
    <div className="space-y-6 animate-fade-up">
      {/* Header */}
      <div className="flex items-start justify-between flex-wrap gap-4">
        <div>
          <h1 className="text-3xl font-bold text-white flex items-center gap-3" style={{fontFamily:'Syne'}}>
            <Youtube size={32} className="text-red-500" />
            YouTube Job Hunter
          </h1>
          <p className="text-gray-400 text-sm mt-1">
            Daily job update channels-ல இருந்து automatically jobs scrape + apply பண்ணும்
          </p>
        </div>
        <button
          onClick={runYtScan}
          disabled={scanning}
          className="btn-neon px-6 py-3 rounded-xl flex items-center gap-2 text-sm font-bold"
        >
          {scanning ? (
            <><RefreshCw size={16} className="animate-spin" /> Scanning...</>
          ) : (
            <><Play size={16} /> Run YouTube Scan</>
          )}
        </button>
      </div>

      {/* Stats from last scan */}
      {stats && (
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
          {[
            { label: "Videos Checked", value: stats.videos_checked, color: "text-blue-400" },
            { label: "Links Found", value: stats.links_found, color: "text-purple-400" },
            { label: "Alive Jobs", value: stats.alive, color: "text-neon" },
            { label: "Applied", value: stats.applied, color: "text-green-400" },
            { label: "Expired", value: stats.expired, color: "text-red-400" },
          ].map(s => (
            <div key={s.label} className="stat-card text-center py-4">
              <div className={`text-2xl font-bold font-mono ${s.color}`}>{s.value}</div>
              <div className="text-xs text-gray-500 mt-1">{s.label}</div>
            </div>
          ))}
        </div>
      )}

      {/* Tabs */}
      <div className="flex gap-2">
        {["channels", "jobs"].map(tab => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={`px-5 py-2 rounded-xl text-sm font-medium capitalize transition-all ${
              activeTab === tab ? "tab-active" : "glass text-gray-400 hover:text-white"
            }`}
          >
            {tab === "channels" ? `📺 Channels (${channels.length})` : `💼 YT Jobs (${ytJobs.length})`}
          </button>
        ))}
      </div>

      {/* CHANNELS TAB */}
      {activeTab === "channels" && (
        <div className="space-y-4">

          {/* How it works */}
          <div className="glass rounded-xl p-4 border border-neon/20">
            <p className="text-xs text-gray-400 font-mono leading-relaxed">
              <span className="text-neon font-bold">Flow: </span>
              YouTube Channel → Latest videos (last 3 days) → Description-ல job links extract →
              Link alive check (200 OK = apply, 404 = skip) → ATS score → Resume generate → Auto apply
            </p>
          </div>

          {/* Current channels */}
          <div className="space-y-3">
            {channels.map((ch, i) => (
              <div key={ch.channel_id || i} className="stat-card flex items-center gap-4">
                <div className="w-10 h-10 rounded-xl bg-red-500/15 border border-red-500/20 flex items-center justify-center flex-shrink-0">
                  <Youtube size={18} className="text-red-400" />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-white text-sm">{ch.name}</span>
                    <span className={`text-xs px-2 py-0.5 rounded-full font-mono ${
                      ch.enabled ? "bg-neon/10 text-neon border border-neon/20" : "bg-gray-500/10 text-gray-500 border border-gray-500/20"
                    }`}>
                      {ch.enabled ? "ON" : "OFF"}
                    </span>
                  </div>
                  <p className="text-xs text-gray-500 font-mono mt-0.5 truncate">{ch.channel_id}</p>
                  {ch.channel_url && (
                    <a href={ch.channel_url} target="_blank" rel="noopener noreferrer"
                      className="text-xs text-blue-400 hover:underline flex items-center gap-1 mt-0.5">
                      {ch.channel_url} <ExternalLink size={9} />
                    </a>
                  )}
                </div>
                <div className="flex items-center gap-2 flex-shrink-0">
                  <button onClick={() => toggleChannel(ch)} className="p-2 rounded-lg hover:bg-white/5 transition-colors">
                    {ch.enabled
                      ? <ToggleRight size={22} className="text-neon" />
                      : <ToggleLeft size={22} className="text-gray-500" />
                    }
                  </button>
                  <button onClick={() => deleteChannel(ch.channel_id)}
                    className="p-2 rounded-lg hover:bg-red-500/10 text-gray-500 hover:text-red-400 transition-colors">
                    <Trash2 size={16} />
                  </button>
                </div>
              </div>
            ))}
          </div>

          {/* Add new channel */}
          {showAdd ? (
            <div className="stat-card space-y-4 border border-neon/20">
              <h3 className="font-bold text-white text-sm">Add New Channel</h3>
              <div className="grid sm:grid-cols-2 gap-3">
                <div>
                  <label className="text-xs text-gray-400 mb-1 block">Channel Name</label>
                  <input className="input-field text-sm" placeholder="e.g. HireMePlz"
                    value={newCh.name} onChange={e => setNewCh({...newCh, name: e.target.value})} />
                </div>
                <div>
                  <label className="text-xs text-gray-400 mb-1 block flex items-center justify-between">
                    Channel ID
                    <button onClick={getChannelIdHelp} className="text-neon text-xs hover:underline">How to get?</button>
                  </label>
                  <input className="input-field text-sm font-mono" placeholder="UCxxxxxxxxxxxxxxxxxx"
                    value={newCh.channel_id} onChange={e => setNewCh({...newCh, channel_id: e.target.value})} />
                </div>
                <div className="sm:col-span-2">
                  <label className="text-xs text-gray-400 mb-1 block">Channel URL (optional)</label>
                  <input className="input-field text-sm" placeholder="https://youtube.com/@ChannelName"
                    value={newCh.channel_url} onChange={e => setNewCh({...newCh, channel_url: e.target.value})} />
                </div>
              </div>
              <div className="flex gap-2">
                <button onClick={() => setShowAdd(false)} className="flex-1 glass py-2 rounded-xl text-sm text-gray-400">Cancel</button>
                <button onClick={addChannel} className="flex-1 btn-neon py-2 rounded-xl text-sm font-bold">Add Channel</button>
              </div>
            </div>
          ) : (
            <button onClick={() => setShowAdd(true)}
              className="w-full glass py-3 rounded-xl text-sm text-gray-400 hover:text-neon border border-dashed border-border hover:border-neon/40 flex items-center justify-center gap-2 transition-all">
              <Plus size={16} /> Add New YouTube Channel
            </button>
          )}

          {/* Preset channels */}
          <div>
            <p className="text-xs text-gray-500 font-mono mb-3 uppercase tracking-wider">Quick Add — Popular Channels</p>
            <div className="grid sm:grid-cols-2 gap-2">
              {PRESET_CHANNELS.map(preset => (
                <button key={preset.channel_id} onClick={() => addPreset(preset)}
                  className="glass p-3 rounded-xl flex items-center gap-3 hover:border-red-500/30 hover:bg-red-500/5 transition-all text-left border border-border">
                  <Youtube size={16} className="text-red-400 flex-shrink-0" />
                  <span className="text-sm text-gray-300 truncate">{preset.name}</span>
                  <Plus size={14} className="text-gray-500 ml-auto flex-shrink-0" />
                </button>
              ))}
            </div>
            <p className="text-xs text-gray-600 mt-2 font-mono">
              ⚠️ Channel IDs need to be verified — replace "UC_replace_real_id" with actual IDs
            </p>
          </div>
        </div>
      )}

      {/* JOBS TAB */}
      {activeTab === "jobs" && (
        <div className="space-y-3">
          {ytJobs.length === 0 ? (
            <div className="stat-card text-center py-16">
              <Youtube size={40} className="mx-auto mb-3 text-gray-600" />
              <p className="text-gray-400">No YouTube jobs yet</p>
              <p className="text-gray-600 text-sm mt-1">Run a scan to fetch jobs from channels</p>
              <button onClick={runYtScan} disabled={scanning}
                className="btn-neon px-6 py-2 rounded-xl text-sm mt-4 inline-flex items-center gap-2">
                <Play size={14} /> Run Scan Now
              </button>
            </div>
          ) : (
            ytJobs.map((job, i) => {
              const s = STATUS_STYLE[job.status] || STATUS_STYLE.pending
              const Icon = s.icon
              return (
                <div key={i} className="stat-card space-y-3 animate-slide-in" style={{animationDelay:`${i*0.05}s`}}>
                  <div className="flex items-start justify-between gap-3 flex-wrap">
                    <div>
                      <div className="flex items-center gap-2 mb-1">
                        <Youtube size={12} className="text-red-400" />
                        <span className="text-xs text-red-400 font-mono">{job.channel_name || job.platform}</span>
                      </div>
                      <h3 className="font-semibold text-white text-sm">{job.title}</h3>
                      <p className="text-xs text-gray-500 mt-0.5">{job.company} · {job.location}</p>
                    </div>
                    <div className="flex items-center gap-2 flex-shrink-0">
                      {job.ats_score > 0 && (
                        <span className={`text-sm font-bold font-mono ${job.ats_score >= 70 ? 'text-neon' : 'text-gray-400'}`}>
                          {job.ats_score}%
                        </span>
                      )}
                      <span className={`status-badge flex items-center gap-1 ${s.bg} ${s.text} border`}>
                        <Icon size={10} /> {s.label}
                      </span>
                    </div>
                  </div>

                  {/* Source video */}
                  {job.video_title && (
                    <div className="flex items-center gap-2">
                      <a href={job.video_url} target="_blank" rel="noopener noreferrer"
                        className="text-xs text-gray-500 hover:text-red-400 flex items-center gap-1 truncate">
                        🎬 {job.video_title.substring(0, 60)}... <ExternalLink size={9} />
                      </a>
                    </div>
                  )}

                  {/* Skills */}
                  {job.matched_skills?.length > 0 && (
                    <div className="flex flex-wrap gap-1">
                      {job.matched_skills.slice(0,5).map(s => (
                        <span key={s} className="px-2 py-0.5 rounded text-xs bg-neon/10 text-neon border border-neon/20">{s}</span>
                      ))}
                    </div>
                  )}

                  <div className="flex items-center justify-between">
                    <span className="text-xs text-gray-600 font-mono">{job.apply_type?.replace('_', ' ')}</span>
                    <a href={job.apply_url} target="_blank" rel="noopener noreferrer"
                      className="text-xs glass px-3 py-1.5 rounded-lg text-neon hover:bg-neon/10 flex items-center gap-1">
                      View Job <ExternalLink size={10} />
                    </a>
                  </div>
                </div>
              )
            })
          )}
        </div>
      )}
    </div>
  )
}
