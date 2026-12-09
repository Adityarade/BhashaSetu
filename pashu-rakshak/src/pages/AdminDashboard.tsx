import { useState, useEffect, useCallback } from 'react';
import {
  ShieldAlert, Activity, CheckCircle, Navigation,
  AlertOctagon, BellRing, CloudLightning, ShieldCheck,
  UserPlus, Map, Stethoscope, Bug, Brain, Check
} from 'lucide-react';
import { api } from '../services/api';
import type { Incident, SurveillanceStats, SIRSimulationResult, AIStatusReport } from '../services/api';

function SpatialRiskRadar() {
  const [simDay, setSimDay] = useState<number>(0);
  const [quarantineActive, setQuarantineActive] = useState<boolean>(true);
  const [windVector, setWindVector] = useState<boolean>(true);
  const [sirData, setSirData] = useState<SIRSimulationResult>({
    quarantineActive: true,
    windActive: true,
    windSpeedKmh: 14,
    r0: 0.38,
    r0Uncontained: 3.82,
    r0Contained: 0.38,
    horizons: [],
    activeSeries: [7, 8, 5, 2],
    uncontainedSeries: [7, 24, 68, 142],
    containedSeries: [7, 8, 5, 2],
    casesAvertedSeries: [0, 16, 63, 140],
    savingsLakhsSeries: [0, 4.5, 17.6, 39.2],
    modelName: 'SciPy-RK45-Spatial-SIR-v2',
  });

  useEffect(() => {
    let active = true;
    void api.simulateSIR({ quarantineActive, windActive: windVector, windSpeedKmh: 14 }).then((res) => {
      if (active) setSirData(res);
    });
    return () => {
      active = false;
    };
  }, [quarantineActive, windVector]);

  const currentCases = sirData.activeSeries[simDay] ?? 7;
  const casesAverted = sirData.casesAvertedSeries[simDay] ?? 0;
  const estimatedSavingsLakhs = (sirData.savingsLakhsSeries[simDay] ?? 0).toFixed(1);

  return (
    <div className="bg-white rounded-3xl border border-gray-200 p-2 shadow-sm mb-6 space-y-4">
      <div className="p-4 flex flex-wrap justify-between items-center border-b border-gray-100 gap-2">
        <div>
          <h3 className="flex items-center gap-2 font-black text-gray-900 text-base">
            <Map className="text-primary-700" size={20} />
            Spatial Risk Radar & Predictive AI Vector Simulator
          </h3>
          <p className="text-xs text-gray-500 font-medium">
            {sirData.modelName} • Real-time Microclimate & Livestock Transit Forecasting
          </p>
        </div>
        <span className="bg-primary-50 text-primary-800 border border-primary-200 text-xs font-bold px-3 py-1 rounded-full">
          Hubballi South Grid (Zone 4B)
        </span>
      </div>

      {/* ── Predictive Simulation Controls ── */}
      <div className="mx-4 p-4 rounded-2xl bg-slate-900 text-white space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse"></span>
            <span className="text-xs font-bold text-emerald-300 uppercase tracking-wider">
              AI Vector Forecast Horizon: Day {simDay === 0 ? '0 (Present)' : simDay === 1 ? '2 (+48h)' : simDay === 2 ? '5 (+120h)' : '7 (+168h)'}
            </span>
          </div>

          <div className="flex items-center gap-3">
            <label className="flex items-center gap-1.5 text-xs font-bold cursor-pointer">
              <input
                type="checkbox"
                checked={quarantineActive}
                onChange={(e) => setQuarantineActive(e.target.checked)}
                className="rounded border-gray-300 text-emerald-500 focus:ring-emerald-400"
              />
              <span className={quarantineActive ? 'text-emerald-400' : 'text-gray-400'}>
                500m Digital Quarantine Active
              </span>
            </label>

            <label className="flex items-center gap-1.5 text-xs font-bold cursor-pointer">
              <input
                type="checkbox"
                checked={windVector}
                onChange={(e) => setWindVector(e.target.checked)}
                className="rounded border-gray-300 text-amber-400"
              />
              <span className={windVector ? 'text-amber-300' : 'text-gray-400'}>
                Wind: 14km/h East
              </span>
            </label>
          </div>
        </div>

        <div className="space-y-1">
          <div className="flex justify-between text-[11px] font-bold text-gray-300 px-1">
            <span>Day 0 (Now)</span>
            <span>Day 2 (+48h)</span>
            <span>Day 5 (+120h)</span>
            <span>Day 7 (+168h)</span>
          </div>
          <input
            type="range"
            min="0"
            max="3"
            step="1"
            value={simDay}
            onChange={(e) => setSimDay(Number(e.target.value))}
            className="w-full accent-emerald-400 cursor-pointer h-2 bg-slate-700 rounded-lg"
          />
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-2 border-t border-slate-800 text-xs">
          <div>
            <p className="text-[10px] text-gray-400 font-bold uppercase">Predicted Cases</p>
            <p className={`text-xl font-black ${quarantineActive ? 'text-emerald-400' : 'text-red-400'}`}>
              {currentCases} Head
            </p>
          </div>
          <div>
            <p className="text-[10px] text-gray-400 font-bold uppercase">Reproduction (R₀)</p>
            <p className={`text-xl font-black ${quarantineActive ? 'text-emerald-400' : 'text-red-400'}`}>
              {sirData.r0} ({quarantineActive ? 'Contained' : 'Epidemic'})
            </p>
          </div>
          <div>
            <p className="text-[10px] text-gray-400 font-bold uppercase">Infections Prevented</p>
            <p className="text-xl font-black text-emerald-400">+{casesAverted} Animals</p>
          </div>
          <div>
            <p className="text-[10px] text-gray-400 font-bold uppercase">Farmer Wealth Saved</p>
            <p className="text-xl font-black text-amber-300">₹{estimatedSavingsLakhs} Lakhs</p>
          </div>
        </div>
      </div>

      <div className="relative w-full aspect-[4/3] max-w-lg mx-auto flex items-center justify-center p-4">
        <svg viewBox="0 0 400 300" className="w-full h-full relative z-10">
          <circle cx="200" cy="150" r="100" fill="none" stroke="#cbd5e1" strokeDasharray="6 6" strokeWidth="1.5" />
          <circle cx="200" cy="150" r="40" fill="none" stroke="#94a3b8" strokeDasharray="4 4" strokeWidth="1" />
          <line x1="200" y1="30" x2="200" y2="270" stroke="#e2e8f0" strokeWidth="1" />
          <line x1="80" y1="150" x2="320" y2="150" stroke="#e2e8f0" strokeWidth="1" />

          <circle
            cx="160"
            cy="110"
            r={quarantineActive ? 20 + simDay * 6 : 25 + simDay * 28}
            fill={quarantineActive ? 'rgba(16, 185, 129, 0.15)' : 'rgba(225, 29, 72, 0.2)'}
            stroke={quarantineActive ? '#10b981' : '#e11d48'}
            strokeDasharray={quarantineActive ? '4 4' : 'none'}
            strokeWidth="2"
          />

          {windVector && (
            <g transform="translate(170, 95)">
              <line x1="0" y1="0" x2="45" y2="10" stroke="#f59e0b" strokeWidth="2" strokeDasharray="3 3" />
              <polygon points="45,10 38,6 40,14" fill="#f59e0b" />
              <text x="5" y="-5" fill="#f59e0b" fontSize="8" fontWeight="bold">Wind 14km/h E</text>
            </g>
          )}

          <g transform="translate(160, 110)">
            <circle cx="0" cy="0" r="14" fill="#ffe4e6" stroke="#e11d48" strokeWidth="2" />
            <path d="M-5,-5 L5,5 M-5,5 L5,-5" stroke="#e11d48" strokeWidth="2" />
          </g>

          <g transform="translate(260, 130)">
            <circle cx="0" cy="0" r="14" fill="#fef3c7" stroke="#f59e0b" strokeWidth="1.5" />
            <circle cx="-3" cy="-3" r="2" fill="#f59e0b" />
            <circle cx="4" cy="2" r="2.5" fill="#f59e0b" />
            <circle cx="-2" cy="4" r="1.5" fill="#f59e0b" />
          </g>

          <circle cx="240" cy="180" r="7" fill={!quarantineActive && simDay >= 2 ? '#e11d48' : '#10b981'} />
          <circle cx="100" cy="80" r="7" fill={!quarantineActive && simDay === 3 ? '#f59e0b' : '#10b981'} />
        </svg>

        <div className="absolute top-[20%] left-[8%] bg-white border border-gray-200 px-2.5 py-1 rounded-xl shadow-sm flex items-center gap-1.5 text-xs font-bold text-gray-700">
          <span className={`w-2 h-2 rounded-full ${!quarantineActive && simDay === 3 ? 'bg-amber-500' : 'bg-emerald-500'}`}></span>
          Kalghatgi: {!quarantineActive && simDay === 3 ? 'Risk Alert' : 'Nominal'}
        </div>

        <div className="absolute top-[18%] right-[8%] bg-red-50 border border-red-200 px-3 py-1.5 rounded-xl shadow-sm flex items-center gap-1.5 text-xs font-black text-red-700">
          <AlertOctagon size={14} /> Kundgol: FMD Hotspot ({currentCases} Head)
        </div>

        <div className="absolute top-[42%] left-[28%] bg-white/95 backdrop-blur-sm border border-red-200 px-2 py-0.5 rounded-md text-[10px] font-bold text-red-700 shadow-sm">
          Kundgol (FMD 94%)
        </div>

        <div className="absolute top-[46%] right-[22%] bg-white/95 backdrop-blur-sm border border-amber-200 px-2 py-0.5 rounded-md text-[10px] font-bold text-amber-900 shadow-sm">
          Byahatti (LSD 78%)
        </div>

        <div className="absolute bottom-[35%] right-[32%] bg-white/95 backdrop-blur-sm border border-gray-200 px-2 py-0.5 rounded-md text-[10px] font-bold text-gray-700 shadow-sm">
          Navalgund {!quarantineActive && simDay >= 2 ? '(Infected Secondary)' : '(Shield Protected)'}
        </div>

        <div className="absolute bottom-3 left-4 bg-white/90 border border-gray-100 px-2.5 py-1 rounded-lg text-[10px] font-bold text-gray-600 shadow-sm">
          Radius: 25km Cluster Grid • Day {simDay} Mode
        </div>
        <div className="absolute bottom-3 right-4 bg-white/90 border border-gray-100 px-2.5 py-1 rounded-lg text-[10px] font-bold text-primary-800 font-mono shadow-sm">
          R₀: {sirData.r0}
        </div>
      </div>

      <div className="m-4 mt-0 bg-amber-50 border border-amber-200 rounded-2xl p-4 flex gap-4 shadow-sm">
        <div className="w-11 h-11 rounded-xl bg-white flex items-center justify-center text-amber-600 flex-shrink-0 border border-amber-200 shadow-sm">
          <CloudLightning size={24} />
        </div>
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h4 className="font-bold text-gray-900 text-sm">Weather & Vector Risk Correlation</h4>
            <span className="bg-amber-100 text-amber-900 border border-amber-300 px-2 py-0.5 rounded text-[10px] font-black">
              HIGH HS VECTOR SURGE
            </span>
          </div>
          <p className="text-xs text-gray-700 leading-relaxed font-medium">
            Standing rain water detected along Bennihalla stream. High susceptibility for Hemorrhagic Septicemia. Cold-chain vaccination protocol enforced.
          </p>
        </div>
      </div>
    </div>
  );
}

export default function AdminDashboard() {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [stats, setStats] = useState<SurveillanceStats | null>(null);
  const [aiStatus, setAiStatus] = useState<AIStatusReport | null>(null);
  const [assignedBanner, setAssignedBanner] = useState<string | null>(null);

  const loadDashboard = useCallback(async () => {
    try {
      const [inc, st, ai] = await Promise.all([
        api.getIncidents(),
        api.getSurveillanceStats(),
        api.getAIStatus()
      ]);
      setIncidents(inc);
      setStats(st);
      setAiStatus(ai);
    } catch (err) {
      console.error(err);
    }
  }, []);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const handleAssignVet = async (incidentId: string) => {
    await api.updateIncidentStatus(incidentId, {
      status: 'Vet Dispatched',
      assignedVet: 'Para-Vet Unit #4 (Dr. Kulkarni)',
      actionStatus: 'Para-Vet Unit #4 Dispatched • Quarantine Enforced'
    });
    setAssignedBanner(incidentId);
    await loadDashboard();
    setTimeout(() => setAssignedBanner(null), 4000);
  };

  const handleResolveIncident = async (incidentId: string) => {
    await api.updateIncidentStatus(incidentId, {
      status: 'Resolved',
      actionStatus: 'Containment Cleared • Lab Verified Safe'
    });
    await loadDashboard();
  };

  return (
    <div className="w-full px-4 sm:px-6 pb-24 space-y-6">
      {/* Bio-Defense Vector Banner */}
      <div className="bg-red-50 rounded-3xl p-6 border border-red-200 shadow-sm mb-6">
        <div className="flex justify-between items-start mb-3">
          <div className="flex items-center gap-2.5">
            <ShieldAlert className="text-red-600" size={24} />
            <span className="text-red-700 font-black text-xs uppercase tracking-wider">
              Bio-Defense Vector Tier 1 Containment Active
            </span>
          </div>
          <span className="bg-red-600 text-white px-3 py-1 rounded-full text-xs font-black shadow-sm">
            FMD Type-A / LSD Ring
          </span>
        </div>

        <h2 className="text-2xl font-black text-gray-900 mb-1">Kundgol & Byahatti Containment Grid</h2>
        <p className="text-gray-600 text-sm mb-4 font-medium">
          3km Zero-Livestock Movement Restriction Zone • {stats?.quarantinedFarms ?? 18} Quarantined Farms • {stats?.monitoredClusters ?? 42} Telemetry Clusters Monitored
        </p>

        <div className="flex flex-wrap items-center gap-6 pt-4 border-t border-red-200/60">
          <div className="flex items-center gap-2 text-sm font-bold text-gray-800">
            <Activity className="text-red-600" size={18} />
            Active Critical Cases: {stats?.activeCritical ?? 2}
          </div>
          <div className="hidden sm:block w-1 h-1 rounded-full bg-red-300"></div>
          <div className="flex items-center gap-2 text-sm font-bold text-gray-800">
            <Navigation className="text-red-600" size={18} />
            Hubballi South Grid ({stats?.monitoredClusters ?? 42} Clusters)
          </div>
          <div className="hidden sm:block w-1 h-1 rounded-full bg-red-300"></div>
          <div className="flex items-center gap-2 text-sm font-bold text-emerald-700">
            <CheckCircle size={18} />
            {stats?.telemetryOnline ?? 100}% Telemetry Online
          </div>
        </div>
      </div>

      {/* Live Trained AI Models Telemetry Strip */}
      {aiStatus && (
        <div className="bg-slate-900 text-white rounded-3xl p-5 shadow-md border border-slate-800">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <div className="flex items-center gap-2">
              <Brain size={18} className="text-emerald-400" />
              <span className="text-xs font-black uppercase tracking-wider text-emerald-300">
                Trained PyTorch & ML Models Online
              </span>
            </div>
            <span className="text-[11px] font-mono text-slate-400">{aiStatus.framework}</span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {Object.entries(aiStatus.models).map(([key, m]) => (
              <div key={key} className="bg-slate-800/80 border border-slate-700 rounded-2xl p-3">
                <p className="text-[11px] font-bold text-slate-300 truncate">{m.model}</p>
                <div className="flex items-baseline justify-between mt-1">
                  <span className="text-lg font-black text-emerald-400">{m.val_accuracy}%</span>
                  <span className="text-[10px] text-slate-400 font-mono">{m.samples} samples</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_480px] xl:grid-cols-[minmax(0,1fr)_540px] gap-8 items-start">
        <div>
          <SpatialRiskRadar />
        </div>

        <div>
          <div className="flex justify-between items-center mb-4">
            <h3 className="font-bold text-gray-900 flex items-center gap-2 text-lg">
              <BellRing className="text-red-600" size={22} />
              Urgent Field Incident Feed
            </h3>
            <span className="bg-red-100 border border-red-200 text-red-800 font-black text-xs px-3 py-1 rounded-full">
              {incidents.length} Cases
            </span>
          </div>

          {assignedBanner && (
            <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 p-3.5 rounded-2xl mb-4 text-xs font-bold flex items-center gap-2 animate-fade-in-up">
              <CheckCircle size={18} className="text-emerald-600" />
              Para-Vet Unit #4 dispatched & persisted to SQLite for incident {assignedBanner}!
            </div>
          )}

          <div className="space-y-4">
            {incidents.map((inc) => {
              const isCrit = inc.severity === 'critical';
              const isResolved = inc.status.toLowerCase() === 'resolved';
              return (
                <div key={inc.id} className="bg-white rounded-3xl shadow-sm border border-gray-200 overflow-hidden hover:shadow-md transition-shadow">
                  <div className={`h-1.5 w-full ${isResolved ? 'bg-emerald-500' : isCrit ? 'bg-red-600' : 'bg-amber-500'}`} />

                  <div className="p-5 sm:p-6">
                    <div className="flex justify-between items-start mb-3">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span
                          className={`px-2.5 py-0.5 rounded text-[10px] font-black uppercase tracking-wider ${
                            isResolved
                              ? 'bg-emerald-100 text-emerald-800 border border-emerald-200'
                              : isCrit
                                ? 'bg-red-100 text-red-800 border border-red-200'
                                : 'bg-amber-100 text-amber-900 border border-amber-200'
                          }`}
                        >
                          {isResolved ? 'RESOLVED' : inc.type}
                        </span>
                        <span className="text-xs text-gray-400 font-medium">{inc.timeAgo}</span>
                      </div>
                      <div
                        className={`w-10 h-10 rounded-2xl flex items-center justify-center flex-shrink-0 ${
                          isCrit ? 'bg-red-50 text-red-600 border border-red-100' : 'bg-amber-50 text-amber-600 border border-amber-100'
                        }`}
                      >
                        {isCrit ? <Stethoscope size={20} /> : <Bug size={20} />}
                      </div>
                    </div>

                    <h2 className="text-lg font-bold text-gray-900 mb-1">{inc.location}</h2>
                    <p className="text-xs text-gray-500 mb-4 font-medium">
                      Farmer: {inc.farmer} • RFID: <span className="font-mono font-bold text-gray-800">{inc.rfid}</span>
                    </p>

                    <div
                      className={`rounded-2xl p-4 mb-4 border ${
                        isCrit ? 'bg-red-50/50 border-red-100' : 'bg-amber-50/50 border-amber-100'
                      }`}
                    >
                      <div className="flex justify-between items-center mb-1.5">
                        <h4 className="font-bold text-gray-900 text-sm">
                          {inc.animalCount} {inc.species} Symptomatic
                        </h4>
                        <span
                          className={`px-2.5 py-0.5 rounded text-xs font-black shadow-sm ${
                            isCrit ? 'bg-red-200 text-red-900' : 'bg-amber-200 text-amber-900'
                          }`}
                        >
                          {inc.confidence}% {inc.disease}
                        </span>
                      </div>
                      <p className="text-xs sm:text-sm text-gray-700 leading-relaxed font-medium">{inc.description}</p>
                    </div>

                    <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 pt-2">
                      <div className="flex items-center gap-2 text-emerald-700 font-bold text-xs">
                        <ShieldCheck size={18} />
                        {inc.actionStatus}
                      </div>

                      <div className="flex items-center gap-2 w-full sm:w-auto">
                        {!isResolved && (
                          <button
                            onClick={() => void handleAssignVet(inc.id)}
                            className="bg-primary-800 hover:bg-primary-900 text-white rounded-xl py-2 px-3.5 flex items-center justify-center gap-1.5 font-bold text-xs shadow-sm transition-colors flex-1 sm:flex-initial"
                          >
                            <UserPlus size={14} /> {inc.assignedVet ? 'Re-Dispatch Vet' : 'Assign Para-Vet'}
                          </button>
                        )}
                        {!isResolved && (
                          <button
                            onClick={() => void handleResolveIncident(inc.id)}
                            className="bg-emerald-50 hover:bg-emerald-100 text-emerald-800 border border-emerald-200 rounded-xl py-2 px-3 flex items-center justify-center gap-1 font-bold text-xs transition-colors"
                          >
                            <Check size={14} /> Clear
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
